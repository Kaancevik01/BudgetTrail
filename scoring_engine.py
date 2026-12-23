"""Normalizasyon ve ağırlık motoru.

Formüller (sunum, slayt 05–07):
  S_c       = 100 · (C_max − C_i) / (C_max − C_min)          (göreli maliyet puanı)
  S_w       = 0.50·T + 0.30·R + 0.20·W                          (iklim uygunluğu)
  S_overall = w_c·S_c + w_w·S_w,  w_c + w_w = 1                (arayüzden ayarlanır)

Hava puanı (S_w ve T, R, W) budgettrail.services.weather_scoring modülünde
hesaplanır; bu modül yalnızca maliyet puanını ve genel sıralamayı yapar.
"""
from __future__ import annotations

from typing import List

from budgettrail.services.weather_scoring import WeatherPreferences, calculate_weather_score
from models import CityResult, Trip, WeatherReport, WeatherScore


def weather_score(report: WeatherReport, trip: Trip) -> WeatherScore:
    """Ham hava günlerini kullanıcının sıcaklık tercihine göre puanlar (API çağrısı yok)."""
    prefs = WeatherPreferences(ideal_temp_min_c=trip.temp_min, ideal_temp_max_c=trip.temp_max)
    result = calculate_weather_score(report.raw_days, prefs, expected_days=trip.days)
    return WeatherScore.from_result(result)


def cost_scores(totals: List[float]) -> List[float]:
    """Min-max normalizasyon. Tüm maliyetler eşitse herkes 100 alır (sıfıra bölme yok)."""
    c_min, c_max = min(totals), max(totals)
    if c_max - c_min < 1e-9:
        return [100.0 for _ in totals]
    return [100.0 * (c_max - c) / (c_max - c_min) for c in totals]


def rank(results: List[CityResult], trip: Trip) -> List[CityResult]:
    """Puanları doldurur ve sonuçları sıralar.

    Hava puanı None olan şehirler buraya gelmeden ayrılır (trip_planner); None
    hiçbir zaman 0 kabul edilmez.

    Sıralama kuralı: önce bütçe içindeki şehirler (kendi aralarında genel puana
    göre), ardından bütçeyi aşanlar. Böylece önerilen şehir her zaman bütçeye
    uyan en iyi seçenek olur; hiçbiri uymuyorsa en yüksek puanlı şehir gösterilir
    ve arayüz uyarı verir.
    """
    if not results:
        return []
    for r, s_c in zip(results, cost_scores([r.cost.total for r in results])):
        r.cost_score = s_c
        r.within_budget = r.cost.total <= trip.budget
        r.overall = trip.cost_weight * s_c + trip.weather_weight * r.weather_score.total
    ordered = sorted(results, key=lambda r: (not r.within_budget, -r.overall))
    for i, r in enumerate(ordered, start=1):
        r.rank = i
    return ordered
