"""Hava durumu uygunluk puanı (0–100). Saf hesaplama: API çağrısı yapmaz.

Formül (proje planındaki gibi):
    S_w = 0.50 * T + 0.30 * R + 0.20 * W

    T (sıcaklık): Günlük en yüksek sıcaklık ("gündüz sıcaklığı") kullanıcının ideal
       aralığındaysa 100. Aralığın dışına çıktıkça doğrusal azalır; aralıktan
       temp_zero_score_distance_c (varsayılan 10 °C) uzakta 0 olur.
    R (yağış): 100 - yağış olasılığı (%). Olasılık yoksa (geçmiş veri) yağış
       miktarından: < 0.2 mm ise 100, sonra her mm için -10 puan.
    W (rüzgâr): Günlük en yüksek rüzgâr <= 20 km/s ise 100, 50 km/s ve üstü 0,
       arası doğrusal.

Her bileşen günlerin ortalamasıdır. Bir bileşenin hiç verisi yoksa ağırlıklar
kalan bileşenler arasında yeniden dağıtılır ve not eklenir. Verisi olan gün oranı
(kapsam) min_coverage_percent'in altındaysa puan None döner; puanlama modülü
None'u asla 0 kabul etmez.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import isfinite
from typing import Any


class WeatherScoringError(ValueError):
    """Geçersiz tercih veya girdi."""


@dataclass(frozen=True)
class WeatherPreferences:
    ideal_temp_min_c: float = 18.0
    ideal_temp_max_c: float = 25.0
    temp_zero_score_distance_c: float = 10.0
    comfortable_wind_kmh: float = 20.0
    max_wind_kmh: float = 50.0
    temperature_weight: float = 0.50
    rain_weight: float = 0.30
    wind_weight: float = 0.20
    min_coverage_percent: float = 50.0

    def __post_init__(self) -> None:
        numbers = (
            self.ideal_temp_min_c, self.ideal_temp_max_c, self.temp_zero_score_distance_c,
            self.comfortable_wind_kmh, self.max_wind_kmh, self.temperature_weight,
            self.rain_weight, self.wind_weight, self.min_coverage_percent,
        )
        if any(_num(n) is None for n in numbers):
            raise WeatherScoringError("Hava tercihlerinin hepsi sayı olmalı.")
        if self.ideal_temp_min_c > self.ideal_temp_max_c:
            raise WeatherScoringError("İdeal sıcaklık alt sınırı üst sınırdan büyük olamaz.")
        if self.temp_zero_score_distance_c <= 0:
            raise WeatherScoringError("temp_zero_score_distance_c pozitif olmalı.")
        if not 0 <= self.comfortable_wind_kmh < self.max_wind_kmh:
            raise WeatherScoringError("Rüzgâr sınırları: 0 <= rahat rüzgâr < en yüksek rüzgâr olmalı.")
        weights = (self.temperature_weight, self.rain_weight, self.wind_weight)
        if any(w < 0 for w in weights) or sum(weights) == 0:
            raise WeatherScoringError("Ağırlıklar negatif olamaz ve toplamları 0 olamaz.")
        if not 0 <= self.min_coverage_percent <= 100:
            raise WeatherScoringError("min_coverage_percent 0–100 arasında olmalı.")


def _num(value: Any) -> float | None:
    """Geçerli sayıysa float döndürür; None, NaN, bool, metin vb. için None."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if isfinite(number) else None


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, value))


def _mean(values: Sequence[float]) -> float | None:
    return sum(values) / len(values) if values else None


def _round(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


# ---------------------------------------------------------------- bileşenler
def score_temperature(temp_max_c: Any, prefs: WeatherPreferences) -> float | None:
    t = _num(temp_max_c)
    if t is None:
        return None
    if prefs.ideal_temp_min_c <= t <= prefs.ideal_temp_max_c:
        return 100.0
    distance = prefs.ideal_temp_min_c - t if t < prefs.ideal_temp_min_c else t - prefs.ideal_temp_max_c
    return _clamp(100.0 * (1 - distance / prefs.temp_zero_score_distance_c))


def score_rain(precip_probability_percent: Any, precip_sum_mm: Any = None) -> float | None:
    probability = _num(precip_probability_percent)
    if probability is not None:
        return _clamp(100.0 - probability)
    amount = _num(precip_sum_mm)
    if amount is None:
        return None
    if amount < 0.2:
        return 100.0
    return _clamp(100.0 - amount * 10.0)


def score_wind(wind_max_kmh: Any, prefs: WeatherPreferences) -> float | None:
    w = _num(wind_max_kmh)
    if w is None:
        return None
    if w <= prefs.comfortable_wind_kmh:
        return 100.0
    if w >= prefs.max_wind_kmh:
        return 0.0
    span = prefs.max_wind_kmh - prefs.comfortable_wind_kmh
    return _clamp(100.0 * (prefs.max_wind_kmh - w) / span)


# ---------------------------------------------------------------- ana fonksiyon
def calculate_weather_score(
    days: Sequence[Mapping[str, Any]],
    preferences: WeatherPreferences | None = None,
    *,
    expected_days: int | None = None,
) -> dict[str, Any]:
    """Günlük hava verilerinden hava puanını ve açıklamalarını hesaplar.

    days: weather_service'in döndürdüğü günler (anahtarlar: temperature_max_c,
          precipitation_probability_max_percent, precipitation_sum_mm, wind_speed_max_kmh ...).
    expected_days: seyahatteki gün sayısı (verilmezse len(days)).
    """
    prefs = preferences or WeatherPreferences()
    expected = len(days) if expected_days is None else expected_days
    if expected <= 0:
        raise WeatherScoringError("Seyahat en az 1 gün olmalı.")

    t_scores: list[float] = []
    r_scores: list[float] = []
    w_scores: list[float] = []
    temps_max: list[float] = []
    temps_min: list[float] = []
    probs: list[float] = []
    rain_mm: list[float] = []
    winds: list[float] = []
    usable_days = 0

    for day in days:
        t = score_temperature(day.get("temperature_max_c"), prefs)
        r = score_rain(day.get("precipitation_probability_max_percent"), day.get("precipitation_sum_mm"))
        w = score_wind(day.get("wind_speed_max_kmh"), prefs)
        if t is not None:
            usable_days += 1          # sıcaklığı olmayan gün "kullanılamaz" sayılır
            t_scores.append(t)
        if r is not None:
            r_scores.append(r)
        if w is not None:
            w_scores.append(w)
        for value, bucket in (
            (day.get("temperature_max_c"), temps_max),
            (day.get("temperature_min_c"), temps_min),
            (day.get("precipitation_probability_max_percent"), probs),
            (day.get("precipitation_sum_mm"), rain_mm),
            (day.get("wind_speed_max_kmh"), winds),
        ):
            number = _num(value)
            if number is not None:
                bucket.append(number)

    coverage = min(100.0, usable_days / expected * 100.0)
    components = {
        "temperature": _mean(t_scores),
        "rain": _mean(r_scores),
        "wind": _mean(w_scores),
    }
    weights = {
        "temperature": prefs.temperature_weight,
        "rain": prefs.rain_weight,
        "wind": prefs.wind_weight,
    }
    labels = {"temperature": "Sıcaklık", "rain": "Yağış", "wind": "Rüzgâr"}
    notes: list[str] = []

    score: float | None = None
    if usable_days == 0:
        notes.append("Seyahat tarihleri için hava verisi alınamadı.")
    elif coverage < prefs.min_coverage_percent:
        notes.append(
            f"Seyahat günlerinin yalnızca %{coverage:.0f}'i için hava verisi var; "
            "hava puanı hesaplanmadı."
        )
    else:
        available = {k: weights[k] for k, v in components.items() if v is not None and weights[k] > 0}
        missing = [labels[k] for k, v in components.items() if v is None and weights[k] > 0]
        if missing:
            notes.append(
                f"{', '.join(missing)} verisi bulunamadı; hava puanı mevcut bileşenlerle hesaplandı."
            )
        total_weight = sum(available.values())
        if total_weight > 0:
            score = _clamp(sum(components[k] * w for k, w in available.items()) / total_weight)
        if coverage < 100:
            notes.append(f"Hava verisi seyahat günlerinin %{coverage:.0f}'ini kapsıyor.")

    summary = {
        "avg_temp_max_c": _round(_mean(temps_max)),
        "avg_temp_min_c": _round(_mean(temps_min)),
        "avg_precip_probability_percent": _round(_mean(probs)),
        "total_precip_mm": _round(sum(rain_mm)) if rain_mm else None,
        "avg_wind_max_kmh": _round(_mean(winds)),
    }

    return {
        "weather_score": _round(score),
        "temperature_score": _round(components["temperature"]),
        "rain_score": _round(components["rain"]),
        "wind_score": _round(components["wind"]),
        "weather_coverage_percent": round(coverage, 1),
        "weather_summary": summary,
        "weather_highlights": build_highlights(components, summary, prefs) if score is not None else [],
        "data_quality_notes": notes,
    }


def build_highlights(
    components: Mapping[str, float | None],
    summary: Mapping[str, float | None],
    prefs: WeatherPreferences,
) -> list[str]:
    """Arayüzdeki 'Öne çıkanlar' kutusu için kısa Türkçe cümleler."""
    highlights: list[str] = []
    temp = components.get("temperature")
    if temp is not None:
        if temp >= 80:
            highlights.append("Sıcaklık hedef aralığınıza yakın.")
        elif temp < 50:
            highlights.append("Sıcaklık hedef aralığınızın oldukça dışında.")
    prob = summary.get("avg_precip_probability_percent")
    rain = components.get("rain")
    if prob is not None:
        if prob <= 30:
            highlights.append("Az yağış bekleniyor.")
        elif prob >= 60:
            highlights.append("Yağış ihtimali yüksek.")
    elif rain is not None:
        if rain >= 80:
            highlights.append("Az yağış bekleniyor.")
        elif rain < 40:
            highlights.append("Yağışlı günler bekleniyor.")
    wind = summary.get("avg_wind_max_kmh")
    if wind is not None:
        if wind <= prefs.comfortable_wind_kmh:
            highlights.append("Rüzgâr yürüyüşe elverişli.")
        elif wind >= (prefs.comfortable_wind_kmh + prefs.max_wind_kmh) / 2:
            highlights.append("Kuvvetli rüzgâr bekleniyor.")
    return highlights
