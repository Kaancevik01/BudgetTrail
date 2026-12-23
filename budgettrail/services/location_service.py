"""Şehir adını koordinata çeviren servis (Open-Meteo Geocoding API).

Kullanım:
    service = LocationService()
    location = service.get_location("Prague")
    print(location.latitude, location.longitude)

Tüm şehirleri kontrol etmek için (proje kök klasöründen):
    python -m budgettrail.services.location_service data/city_prices.csv
"""

from __future__ import annotations

import json
import threading
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import requests

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"

# city_prices.csv içindeki her şehrin ülke kodu (ISO 3166-1 alpha-2).
# Aynı isimli şehirler karışmasın diye API'ye countryCode olarak gönderilir
# (ör. "Valencia" İspanya/Venezuela, "Paris" Fransa/ABD).
# Not: Kosova için GeoNames "XK" kodunu kullanır.
CITY_COUNTRY_CODES: dict[str, str] = {
    "Prague": "CZ", "Rome": "IT", "Budapest": "HU",
    "Berlin": "DE", "Bremen": "DE", "Dortmund": "DE", "Düsseldorf": "DE",
    "Frankfurt": "DE", "Friedrichshafen": "DE", "Hamburg": "DE", "Hannover": "DE",
    "Karlsruhe / Baden-Baden": "DE", "Cologne / Bonn": "DE", "Leipzig": "DE",
    "Munich": "DE", "Nuremberg": "DE", "Stuttgart": "DE",
    "Tirana": "AL",
    "Graz": "AT", "Salzburg": "AT", "Vienna": "AT",
    "Brussels": "BE", "Charleroi": "BE",
    "Birmingham": "GB", "Bristol": "GB", "Edinburgh": "GB", "London": "GB", "Manchester": "GB",
    "Sarajevo": "BA", "Tuzla": "BA",
    "Sofia": "BG", "Varna": "BG",
    "Copenhagen": "DK", "Billund": "DK",
    "Tallinn": "EE",
    "Helsinki": "FI", "Rovaniemi": "FI",
    "Bordeaux": "FR", "Lyon": "FR", "Marseille": "FR", "Nice": "FR", "Paris": "FR",
    "Strasbourg": "FR", "Toulouse": "FR",
    "Batumi": "GE", "Kutaisi": "GE", "Tbilisi": "GE",
    "Dubrovnik": "HR", "Zagreb": "HR",
    "Amsterdam": "NL", "Eindhoven": "NL", "Rotterdam": "NL",
    "Dublin": "IE",
    "Alicante": "ES", "Barcelona": "ES", "Bilbao": "ES", "Madrid": "ES", "Malaga": "ES",
    "Seville": "ES", "Valencia": "ES",
    "Gothenburg": "SE", "Stockholm": "SE",
    "Geneva": "CH", "Zurich": "CH", "Basel": "CH",
    "Bari": "IT", "Bologna": "IT", "Catania": "IT", "Milan": "IT", "Bergamo": "IT",
    "Naples": "IT", "Palermo": "IT", "Pisa": "IT", "Turin": "IT", "Venice": "IT",
    "Podgorica": "ME", "Tivat": "ME",
    "Pristina": "XK",
    "Skopje": "MK", "Ohrid": "MK",
    "Riga": "LV", "Vilnius": "LT", "Luxembourg": "LU", "Valletta": "MT",
    "Chisinau": "MD", "Oslo": "NO",
    "Katowice": "PL", "Krakow": "PL", "Warsaw": "PL",
    "Lisbon": "PT", "Porto": "PT",
    "Bucharest": "RO", "Cluj-Napoca": "RO", "Constanta": "RO",
    "Kazan": "RU", "Moscow": "RU", "Nizhny Novgorod": "RU", "Saint Petersburg": "RU", "Sochi": "RU",
    "Belgrade": "RS", "Nis": "RS", "Kraljevo": "RS",
    "Bratislava": "SK", "Ljubljana": "SI",
    "Athens": "GR", "Heraklion": "GR", "Rhodes": "GR", "Thessaloniki": "GR",
}


class LocationServiceError(RuntimeError):
    """API'ye ulaşılamadı veya API geçersiz yanıt döndürdü."""


class LocationNotFoundError(LocationServiceError):
    """Şehir için uygun bir sonuç bulunamadı."""


@dataclass(frozen=True)
class Location:
    """Bir şehrin konum bilgisi. Alan adları veritabanındaki destinations tablosuyla aynıdır."""

    destination_key: str      # city_prices.csv'deki şehir adı (modüller arası ortak anahtar)
    name: str                 # API'nin döndürdüğü şehir adı
    country: str | None
    country_code: str | None
    latitude: float
    longitude: float
    timezone: str | None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def search_name_for(city: str) -> str:
    """CSV'deki adı API'de aranacak ada çevirir: 'Cologne / Bonn' -> 'Cologne'."""
    name = city.strip()
    if "/" in name:
        name = name.split("/")[0].strip()
    return name


class LocationService:
    """Open-Meteo Geocoding API ile şehir -> koordinat dönüşümü (önbellekli)."""

    def __init__(
        self,
        session: requests.Session | None = None,
        timeout: float = 10.0,
        language: str = "en",
        cache_path: str | Path | None = None,
    ) -> None:
        self.session = session or requests.Session()
        self.timeout = timeout
        self.language = language
        self.cache_path = Path(cache_path) if cache_path else None
        self._cache: dict[str, Location] = {}
        self._lock = threading.Lock()  # threading ile birden çok şehir aynı anda sorgulanabilir
        self._load_cache_file()

    # ------------------------------------------------------------------ public
    def get_location(self, city: str, country_code: str | None = None) -> Location:
        """Şehrin konumunu döndürür.

        country_code verilmezse CITY_COUNTRY_CODES tablosuna bakılır.
        Hata durumunda LocationNotFoundError / LocationServiceError fırlatır.
        """
        if not isinstance(city, str) or not city.strip():
            raise ValueError("Şehir adı boş olamaz.")
        key = city.strip()
        code = (country_code or CITY_COUNTRY_CODES.get(key) or "").upper() or None
        cache_key = f"{key}|{code or ''}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        results = self._search(search_name_for(key), code)
        best = self._pick_best(results, code)
        if best is None:
            where = f" ({code})" if code else ""
            raise LocationNotFoundError(f"'{key}'{where} için konum bulunamadı.")

        location = Location(
            destination_key=key,
            name=str(best.get("name") or key),
            country=best.get("country"),
            country_code=(best.get("country_code") or code),
            latitude=float(best["latitude"]),
            longitude=float(best["longitude"]),
            timezone=best.get("timezone"),
        )
        with self._lock:
            self._cache[cache_key] = location
            self._save_cache_file()
        return location

    # ----------------------------------------------------------------- helpers
    def _search(self, name: str, country_code: str | None) -> list[dict[str, Any]]:
        params: dict[str, Any] = {
            "name": name,
            "count": 10,
            "language": self.language,
            "format": "json",
        }
        if country_code:
            params["countryCode"] = country_code
        try:
            response = self.session.get(GEOCODING_URL, params=params, timeout=self.timeout)
            response.raise_for_status()
            data = response.json()
        except requests.RequestException as error:
            raise LocationServiceError(f"Konum servisine ulaşılamadı: {error}") from error
        except ValueError as error:  # JSON çözümlenemedi
            raise LocationServiceError("Konum servisi geçersiz yanıt döndürdü.") from error
        if not isinstance(data, dict):
            raise LocationServiceError("Konum servisi beklenmeyen formatta yanıt döndürdü.")
        if data.get("error"):
            raise LocationServiceError(f"Konum servisi hatası: {data.get('reason')}")
        # Sonuç yoksa Open-Meteo "results" anahtarını hiç göndermez.
        return data.get("results") or []

    @staticmethod
    def _pick_best(results: list[dict[str, Any]], country_code: str | None) -> dict[str, Any] | None:
        candidates = [
            r for r in results
            if r.get("latitude") is not None and r.get("longitude") is not None
        ]
        if country_code:
            candidates = [r for r in candidates if (r.get("country_code") or "").upper() == country_code]
        if not candidates:
            return None

        # Önce yerleşim yerleri (feature_code PPL, PPLC, PPLA...), sonra en kalabalık olan.
        def rank(result: dict[str, Any]) -> tuple[bool, int]:
            is_place = str(result.get("feature_code") or "").startswith("PPL")
            return is_place, int(result.get("population") or 0)

        return max(candidates, key=rank)

    def _load_cache_file(self) -> None:
        if not self.cache_path or not self.cache_path.exists():
            return
        try:
            raw = json.loads(self.cache_path.read_text(encoding="utf-8"))
            self._cache = {k: Location(**v) for k, v in raw.items()}
        except (OSError, ValueError, TypeError):
            self._cache = {}  # bozuk önbellek dosyası: yok say, API'den tekrar al

    def _save_cache_file(self) -> None:
        if not self.cache_path:
            return
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {k: v.as_dict() for k, v in self._cache.items()}
            self.cache_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass  # önbellek yazılamazsa uygulama yine çalışmalı


if __name__ == "__main__":
    # CSV'deki bütün şehirleri API ile kontrol eder; bulunamayanları listeler.
    import sys

    import pandas as pd

    csv_path = sys.argv[1] if len(sys.argv) > 1 else "data/city_prices.csv"
    cities = pd.read_csv(csv_path)["city"].tolist()
    service = LocationService(cache_path="data/locations_cache.json")
    problems = 0
    for city in cities:
        try:
            loc = service.get_location(city)
            print(f"OK   {city:<26} -> {loc.name}, {loc.country_code}  ({loc.latitude:.3f}, {loc.longitude:.3f})")
        except LocationServiceError as error:
            problems += 1
            print(f"HATA {city:<26} -> {error}")
    print(f"\n{len(cities)} şehir kontrol edildi, {problems} sorunlu.")
