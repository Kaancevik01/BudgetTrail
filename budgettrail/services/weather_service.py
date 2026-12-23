"""Open-Meteo üzerinden günlük hava verisi alma + şehir bazında hava analizi.

Tarih mantığı (Open-Meteo Forecast API en fazla 16 gün ileriyi verir):
    * bugün-6 ... bugün+15  -> Forecast API (gerçek tahmin, yağış olasılığı dahil)
    * bugün-7 ve öncesi     -> Archive API (gerçekleşmiş hava, yağış olasılığı yok)
    * bugün+16 ve sonrası   -> "İklim tahmini": aynı takvim günlerinin son 3 yıllık
                               ortalaması (Archive API). Bu bir tahmin DEĞİLDİR,
                               data_quality_notes ile kullanıcıya açıkça söylenir.

Diğer modüllerin kullanacağı ana fonksiyon: analyze_city_weather(...)

Hızlı deneme (proje kök klasöründen, internet gerekir):
    python -m budgettrail.services.weather_service Prague 2026-12-10 2026-12-14
"""

from __future__ import annotations

import itertools
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta, timezone
from typing import Any

import pandas as pd
import requests

from budgettrail.services.location_service import (
    LocationNotFoundError,
    LocationService,
    LocationServiceError,
)
from budgettrail.services.weather_scoring import WeatherPreferences, calculate_weather_score

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"

FORECAST_HORIZON_DAYS = 16      # bugün dahil 16 gün
FORECAST_PAST_DAYS = 6          # yakın geçmiş forecast API'den alınır
CLIMATE_YEARS = 3               # uzak tarihler için kaç yılın ortalaması
MAX_TRIP_DAYS = 31
RAINY_DAY_MM = 1.0              # iklim tahmininde "yağışlı gün" eşiği

FORECAST_DAILY = [
    "weather_code", "temperature_2m_max", "temperature_2m_min",
    "precipitation_sum", "precipitation_probability_max", "wind_speed_10m_max",
]
ARCHIVE_DAILY = [
    "weather_code", "temperature_2m_max", "temperature_2m_min",
    "precipitation_sum", "wind_speed_10m_max",
]
# Open-Meteo adı -> projedeki ad (repositories/result_repository.py ile aynı)
COLUMN_MAP = {
    "temperature_2m_max": "temperature_max_c",
    "temperature_2m_min": "temperature_min_c",
    "precipitation_probability_max": "precipitation_probability_max_percent",
    "precipitation_sum": "precipitation_sum_mm",
    "wind_speed_10m_max": "wind_speed_max_kmh",
    "weather_code": "weather_code",
}
DAY_FIELDS = list(dict.fromkeys(COLUMN_MAP.values()))

SOURCE_FORECAST = "open-meteo-forecast"
SOURCE_ARCHIVE = "open-meteo-archive"
SOURCE_CLIMATE = "open-meteo-climate-estimate"


class WeatherServiceError(RuntimeError):
    """API'ye ulaşılamadı veya yanıt kullanılamaz."""


class WeatherInputError(ValueError):
    """Kullanıcı girdisi hatalı (ör. bitiş tarihi başlangıçtan önce)."""


# ------------------------------------------------------------------ tarih yardımcıları
def parse_date(value: date | str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError as error:
        raise WeatherInputError(f"Geçersiz tarih: {value!r} (YYYY-AA-GG olmalı).") from error


def trip_dates(start_date: date | str, end_date: date | str) -> list[date]:
    """Başlangıç ve bitiş DAHİL tüm günler (20–24 Kasım = 5 gün)."""
    start, end = parse_date(start_date), parse_date(end_date)
    if end < start:
        raise WeatherInputError("Bitiş tarihi başlangıç tarihinden önce olamaz.")
    count = (end - start).days + 1
    if count > MAX_TRIP_DAYS:
        raise WeatherInputError(f"Seyahat en fazla {MAX_TRIP_DAYS} gün olabilir.")
    return [start + timedelta(days=i) for i in range(count)]


def shift_years(day: date, years: int) -> date:
    """Tarihi yıl kaydırır; 29 Şubat artık yıl olmayan yılda 28 Şubat olur."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


def _clean(value: Any) -> Any:
    """NaN -> None, numpy sayıları -> Python sayıları."""
    if value is None:
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        return value
    return float(value)


# ------------------------------------------------------------------ servis
class WeatherService:
    def __init__(
        self,
        session: requests.Session | None = None,
        timeout: float = 10.0,
        max_retries: int = 2,
        backoff_seconds: float = 1.0,
        climate_years: int = CLIMATE_YEARS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self.session = session or requests.Session()
        self.timeout = timeout
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds
        self.climate_years = climate_years
        self._sleep = sleep
        self._cache: dict[tuple, pd.DataFrame] = {}

    def get_daily_weather(
        self,
        latitude: float,
        longitude: float,
        start_date: date | str,
        end_date: date | str,
        *,
        today: date | None = None,
    ) -> dict[str, Any]:
        """Seyahatin her günü için hava verisi döndürür.

        Dönüş:
            {"days": [ {date, temperature_min_c, temperature_max_c,
                        precipitation_probability_max_percent, precipitation_sum_mm,
                        wind_speed_max_kmh, weather_code, source, fetched_at}, ... ],
             "sources": [...], "notes": [...]}
        Veri alınamayan günler de listede yer alır (değerleri None) ki kapsam görülebilsin.
        Bir kaynak tamamen çökerse exception fırlatmaz; o günler None kalır, notes'a yazılır.
        """
        dates = trip_dates(start_date, end_date)
        today = today or date.today()
        forecast_first = today - timedelta(days=FORECAST_PAST_DAYS)
        forecast_last = today + timedelta(days=FORECAST_HORIZON_DAYS - 1)

        def source_for(day: date) -> str:
            if day > forecast_last:
                return SOURCE_CLIMATE
            if day < forecast_first:
                return SOURCE_ARCHIVE
            return SOURCE_FORECAST

        fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        rows: dict[str, dict[str, Any]] = {}
        sources: list[str] = []
        notes: list[str] = []

        for source, group in itertools.groupby(dates, key=source_for):
            group_dates = list(group)
            try:
                if source == SOURCE_FORECAST:
                    frame = self._fetch_daily(FORECAST_URL, latitude, longitude,
                                              group_dates[0], group_dates[-1], FORECAST_DAILY)
                elif source == SOURCE_ARCHIVE:
                    frame = self._fetch_daily(ARCHIVE_URL, latitude, longitude,
                                              group_dates[0], group_dates[-1], ARCHIVE_DAILY)
                else:
                    frame = self._fetch_climate(latitude, longitude, group_dates, today)
            except WeatherServiceError as error:
                notes.append(f"{group_dates[0]} – {group_dates[-1]} arası hava verisi alınamadı: {error}")
                continue

            frame = frame.reindex([d.isoformat() for d in group_dates])
            for iso, values in frame.iterrows():
                day = {"date": iso}
                for field in DAY_FIELDS:
                    day[field] = _clean(values.get(field))
                if day["weather_code"] is not None:
                    day["weather_code"] = int(day["weather_code"])
                has_data = any(day[f] is not None for f in DAY_FIELDS)
                day["source"] = source if has_data else None
                day["fetched_at"] = fetched_at if has_data else None
                rows[iso] = day
            if source not in sources:
                sources.append(source)

        if SOURCE_CLIMATE in sources:
            notes.append(
                "Seçilen tarihlerin bir kısmı 16 günlük tahmin penceresinin dışında; bu günler için "
                f"son {self.climate_years} yılın aynı tarihlerindeki ortalama hava kullanıldı "
                "(gerçek tahmin değildir). Yağış olasılığı, bu yıllardaki yağışlı gün oranıdır."
            )
        if SOURCE_ARCHIVE in sources:
            notes.append("Geçmiş tarihler için gerçekleşmiş (arşiv) hava verisi kullanıldı.")

        days = []
        for d in dates:
            iso = d.isoformat()
            days.append(rows.get(iso) or {"date": iso, **{f: None for f in DAY_FIELDS},
                                          "source": None, "fetched_at": None})
        return {"days": days, "sources": sources, "notes": notes}

    # -------------------------------------------------------------- HTTP
    def _fetch_daily(
        self,
        url: str,
        latitude: float,
        longitude: float,
        start: date,
        end: date,
        variables: list[str],
    ) -> pd.DataFrame:
        key = (url, round(float(latitude), 4), round(float(longitude), 4),
               start.isoformat(), end.isoformat(), tuple(variables))
        if key in self._cache:
            return self._cache[key].copy()

        params = {
            "latitude": latitude,
            "longitude": longitude,
            "daily": ",".join(variables),
            "timezone": "auto",              # günler şehrin yerel saatine göre
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "precipitation_unit": "mm",
        }
        data = self._get_json(url, params)
        daily = data.get("daily")
        if not isinstance(daily, dict) or not isinstance(daily.get("time"), list):
            raise WeatherServiceError("Yanıtta günlük (daily) veri yok.")
        try:
            frame = pd.DataFrame(daily)
        except ValueError as error:  # dizilerin uzunlukları farklı
            raise WeatherServiceError("Günlük veri dizileri tutarsız.") from error
        frame = frame.rename(columns=COLUMN_MAP).set_index("time")
        frame = frame[~frame.index.duplicated(keep="first")]
        for column in DAY_FIELDS:
            if column not in frame.columns:
                frame[column] = None
            frame[column] = pd.to_numeric(frame[column], errors="coerce")
        self._cache[key] = frame
        return frame.copy()

    def _get_json(self, url: str, params: dict[str, Any]) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.session.get(url, params=params, timeout=self.timeout)
            except (requests.ConnectionError, requests.Timeout) as error:
                last_error = error
            else:
                if response.status_code == 429 or response.status_code >= 500:
                    last_error = WeatherServiceError(f"HTTP {response.status_code}")
                elif response.status_code >= 400:
                    reason = ""
                    try:
                        reason = response.json().get("reason", "")
                    except ValueError:
                        pass
                    raise WeatherServiceError(f"HTTP {response.status_code} {reason}".strip())
                else:
                    try:
                        data = response.json()
                    except ValueError as error:
                        raise WeatherServiceError("Hava servisi geçersiz JSON döndürdü.") from error
                    if not isinstance(data, dict):
                        raise WeatherServiceError("Hava servisi beklenmeyen formatta yanıt döndürdü.")
                    if data.get("error"):
                        raise WeatherServiceError(str(data.get("reason") or "Bilinmeyen API hatası"))
                    return data
            if attempt < self.max_retries:
                self._sleep(self.backoff_seconds * (2 ** attempt))
        raise WeatherServiceError(f"Hava servisine ulaşılamadı ({last_error}).")

    # -------------------------------------------------------------- iklim tahmini
    def _fetch_climate(self, latitude: float, longitude: float, dates: list[date], today: date) -> pd.DataFrame:
        """Aynı takvim günlerinin geçmiş yıllardaki ortalaması."""
        latest_allowed = today - timedelta(days=FORECAST_PAST_DAYS + 1)
        trip_index = [d.isoformat() for d in dates]
        frames: list[pd.DataFrame] = []
        years_back = 1
        while len(frames) < self.climate_years and years_back <= self.climate_years + 10:
            shifted = [shift_years(d, -years_back) for d in dates]
            years_back += 1
            if max(shifted) > latest_allowed:
                continue  # bu yıl henüz arşivde yok (ör. gelecek yılın tarihleri)
            try:
                frame = self._fetch_daily(ARCHIVE_URL, latitude, longitude,
                                          min(shifted), max(shifted), ARCHIVE_DAILY)
            except WeatherServiceError:
                continue  # bir yıl alınamazsa diğer yıllarla devam
            rows = frame.reindex([s.isoformat() for s in shifted])
            rows.index = trip_index
            frames.append(rows)
        if not frames:
            raise WeatherServiceError("Geçmiş yıllara ait hava verisi alınamadı.")

        combined = pd.concat(frames)
        grouped = combined.groupby(level=0)
        result = grouped[["temperature_max_c", "temperature_min_c",
                          "precipitation_sum_mm", "wind_speed_max_kmh"]].mean()
        precipitation = combined["precipitation_sum_mm"]
        rainy = (precipitation >= RAINY_DAY_MM).astype(float).where(precipitation.notna())
        result["precipitation_probability_max_percent"] = rainy.groupby(level=0).mean() * 100
        result["weather_code"] = float("nan")   # ortalama hava kodu anlamsız
        return result.reindex(trip_index).round(1)


# ------------------------------------------------------------------ modülün ana fonksiyonu
def analyze_city_weather(
    city: str,
    start_date: date | str,
    end_date: date | str,
    preferences: WeatherPreferences | None = None,
    *,
    country_code: str | None = None,
    location_service: LocationService | None = None,
    weather_service: WeatherService | None = None,
    today: date | None = None,
) -> dict[str, Any]:
    """Bir şehir için konum + hava verisi + hava puanı.

    Hatalı tarih girdisinde WeatherInputError fırlatır (arayüz kullanıcıya göstermeli).
    API/konum hatalarında exception FIRLATMAZ: weather_score=None döner ve sebep
    data_quality_notes'a yazılır; böylece bir şehir bozuk diye karşılaştırma çökmez.
    """
    dates = trip_dates(start_date, end_date)
    prefs = preferences or WeatherPreferences()
    location_service = location_service or LocationService()
    weather_service = weather_service or WeatherService()

    result: dict[str, Any] = {
        "destination_key": city.strip(),
        "city": city.strip(),
        "name": city.strip(),
        "country": None,
        "country_code": None,
        "latitude": None,
        "longitude": None,
        "timezone": None,
        "weather_score": None,
        "temperature_score": None,
        "rain_score": None,
        "wind_score": None,
        "weather_coverage_percent": 0.0,
        "weather_summary": None,
        "weather_highlights": [],
        "weather_days": [],
        "weather_sources": [],
        "data_quality_notes": [],
    }
    notes: list[str] = result["data_quality_notes"]

    try:
        location = location_service.get_location(city, country_code)
    except LocationNotFoundError:
        notes.append(f"'{city}' için konum bulunamadı; hava puanı hesaplanamadı.")
        return result
    except LocationServiceError:
        notes.append("Konum servisine ulaşılamadı; hava puanı hesaplanamadı.")
        return result
    result.update(location.as_dict())
    result["destination_key"] = city.strip()   # ortak anahtar her zaman CSV'deki ad

    weather = weather_service.get_daily_weather(
        location.latitude, location.longitude, dates[0], dates[-1], today=today
    )
    notes.extend(weather["notes"])
    result["weather_days"] = weather["days"]
    result["weather_sources"] = weather["sources"]

    score = calculate_weather_score(weather["days"], prefs, expected_days=len(dates))
    notes.extend(score.pop("data_quality_notes"))
    result.update(score)
    return result


def analyze_cities_weather(
    cities: list[str],
    start_date: date | str,
    end_date: date | str,
    preferences: WeatherPreferences | None = None,
    *,
    max_workers: int = 4,
    location_service: LocationService | None = None,
    weather_service: WeatherService | None = None,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """Birden fazla şehri threading ile eş zamanlı analiz eder (sıra korunur).

    COMP303 threading konusu için: max_workers=1 ile sıralı, 4 ile paralel çalıştırıp
    süreleri karşılaştırabilirsiniz.
    """
    from concurrent.futures import ThreadPoolExecutor

    trip_dates(start_date, end_date)  # girdi hatasını thread'lere girmeden yakala
    location_service = location_service or LocationService()
    weather_service = weather_service or WeatherService()

    def work(city: str) -> dict[str, Any]:
        return analyze_city_weather(
            city, start_date, end_date, preferences,
            location_service=location_service, weather_service=weather_service, today=today,
        )

    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as pool:
        return list(pool.map(work, cities))


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) != 4:
        print("Kullanım: python -m budgettrail.services.weather_service <Şehir> <başlangıç> <bitiş>")
        sys.exit(1)
    output = analyze_city_weather(sys.argv[1], sys.argv[2], sys.argv[3])
    print(json.dumps(output, ensure_ascii=False, indent=2))
