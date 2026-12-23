"""1. kişi modülünün testleri (internet gerekmez; Open-Meteo yanıtları taklit edilir).

Çalıştırma (proje kök klasöründen):
    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import os
import tempfile
import unittest
from datetime import date, timedelta
from urllib.parse import urlparse

import requests

from budgettrail.services.location_service import (
    LocationNotFoundError,
    LocationService,
    search_name_for,
)
from budgettrail.services.weather_scoring import (
    WeatherPreferences,
    WeatherScoringError,
    calculate_weather_score,
    score_rain,
    score_temperature,
    score_wind,
)
from budgettrail.services.weather_service import (
    ARCHIVE_URL,
    FORECAST_URL,
    WeatherInputError,
    WeatherService,
    analyze_city_weather,
    analyze_cities_weather,
    shift_years,
    trip_dates,
)

TODAY = date(2026, 12, 3)


# ------------------------------------------------------------------ sahte HTTP
class FakeResponse:
    def __init__(self, payload, status=200):
        self._payload = payload
        self.status_code = status

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


GEO_RESULTS = {
    "Prague": [{"name": "Prague", "latitude": 50.088, "longitude": 14.42, "country_code": "CZ",
                "country": "Czechia", "timezone": "Europe/Prague", "feature_code": "PPLC", "population": 1165581}],
    "Rome": [{"name": "Rome", "latitude": 41.89, "longitude": 12.51, "country_code": "IT",
              "country": "Italy", "timezone": "Europe/Rome", "feature_code": "PPLC", "population": 2318895}],
    "Valencia": [
        {"name": "Valencia", "latitude": 10.16, "longitude": -68.0, "country_code": "VE",
         "country": "Venezuela", "timezone": "America/Caracas", "feature_code": "PPLA", "population": 1484430},
        {"name": "Valencia", "latitude": 39.47, "longitude": -0.38, "country_code": "ES",
         "country": "Spain", "timezone": "Europe/Madrid", "feature_code": "PPLA2", "population": 814208},
    ],
    "Cologne": [{"name": "Cologne", "latitude": 50.93, "longitude": 6.95, "country_code": "DE",
                 "country": "Germany", "timezone": "Europe/Berlin", "feature_code": "PPLA2", "population": 963395}],
}


def _days(start: str, end: str) -> list[str]:
    s, e = date.fromisoformat(start), date.fromisoformat(end)
    return [(s + timedelta(days=i)).isoformat() for i in range((e - s).days + 1)]


class FakeSession:
    """URL'ye göre Open-Meteo benzeri yanıt üretir ve çağrıları kaydeder."""

    def __init__(self, fail_first=0, forecast_status=200, archive_fail_years=()):
        self.calls = []
        self.fail_first = fail_first
        self.forecast_status = forecast_status
        self.archive_fail_years = set(archive_fail_years)

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, dict(params or {})))
        if self.fail_first > 0:
            self.fail_first -= 1
            return FakeResponse({"error": True, "reason": "busy"}, status=503)
        host = urlparse(url).netloc
        if host.startswith("geocoding-api"):
            name = params["name"]
            results = GEO_RESULTS.get(name, [])
            if params.get("countryCode"):
                results = [r for r in results if r["country_code"] == params["countryCode"]]
            return FakeResponse({"results": results} if results else {"generationtime_ms": 0.1})
        days = _days(params["start_date"], params["end_date"])
        n = len(days)
        if url == FORECAST_URL:
            if self.forecast_status != 200:
                return FakeResponse({"error": True, "reason": "Parameter error"}, status=self.forecast_status)
            daily = {
                "time": days,
                "weather_code": [3] * n,
                "temperature_2m_max": [20.0] * n,
                "temperature_2m_min": [10.0] * n,
                "precipitation_sum": [0.0] * n,
                "precipitation_probability_max": [20] * n,
                "wind_speed_10m_max": [15.0] * n,
            }
        elif url == ARCHIVE_URL:
            year = int(params["start_date"][:4])
            if year in self.archive_fail_years:
                return FakeResponse({"error": True, "reason": "x"}, status=400)
            # Her yıl farklı değer: 2025 -> 12°C ve 2 mm, 2024 -> 14°C ve 0 mm, 2023 -> 16°C ve 0 mm
            temp = {2025: 12.0, 2024: 14.0, 2023: 16.0}.get(year, 10.0)
            rain = 2.0 if year == 2025 else 0.0
            daily = {
                "time": days,
                "weather_code": [61] * n,
                "temperature_2m_max": [temp] * n,
                "temperature_2m_min": [temp - 8] * n,
                "precipitation_sum": [rain] * n,
                "wind_speed_10m_max": [25.0] * n,
            }
        else:
            return FakeResponse({}, status=404)
        return FakeResponse({"latitude": params["latitude"], "longitude": params["longitude"],
                             "timezone": "Europe/Prague", "daily": daily})


def make_services(**kwargs):
    session = FakeSession(**kwargs)
    return (session, LocationService(session=session),
            WeatherService(session=session, sleep=lambda s: None))


# ------------------------------------------------------------------ puanlama
class WeatherScoringTests(unittest.TestCase):
    def setUp(self):
        self.prefs = WeatherPreferences(ideal_temp_min_c=18, ideal_temp_max_c=25)

    def test_temperature_component(self):
        self.assertEqual(score_temperature(20, self.prefs), 100.0)
        self.assertEqual(score_temperature(18, self.prefs), 100.0)
        self.assertAlmostEqual(score_temperature(13, self.prefs), 50.0)   # 5°C altında
        self.assertAlmostEqual(score_temperature(30, self.prefs), 50.0)   # 5°C üstünde
        self.assertEqual(score_temperature(-5, self.prefs), 0.0)
        self.assertIsNone(score_temperature(None, self.prefs))
        self.assertIsNone(score_temperature(float("nan"), self.prefs))
        self.assertIsNone(score_temperature(True, self.prefs))

    def test_rain_component(self):
        self.assertEqual(score_rain(20), 80.0)
        self.assertEqual(score_rain(None, 0.0), 100.0)
        self.assertEqual(score_rain(None, 3.0), 70.0)
        self.assertEqual(score_rain(None, 50.0), 0.0)
        self.assertIsNone(score_rain(None, None))

    def test_wind_component(self):
        self.assertEqual(score_wind(14, self.prefs), 100.0)
        self.assertEqual(score_wind(35, self.prefs), 50.0)
        self.assertEqual(score_wind(60, self.prefs), 0.0)

    def test_weighted_formula(self):
        # T=100, R=80, W=50  ->  0.5*100 + 0.3*80 + 0.2*50 = 84
        days = [{"temperature_max_c": 22, "precipitation_probability_max_percent": 20,
                 "wind_speed_max_kmh": 35}] * 3
        result = calculate_weather_score(days, self.prefs)
        self.assertEqual(result["weather_score"], 84.0)
        self.assertEqual(result["temperature_score"], 100.0)
        self.assertEqual(result["weather_coverage_percent"], 100.0)
        self.assertEqual(result["weather_summary"]["avg_temp_max_c"], 22.0)
        self.assertIn("Sıcaklık hedef aralığınıza yakın.", result["weather_highlights"])

    def test_low_coverage_gives_none_not_zero(self):
        days = [{"temperature_max_c": 22}] + [{"temperature_max_c": None}] * 4
        result = calculate_weather_score(days, self.prefs)
        self.assertIsNone(result["weather_score"])
        self.assertEqual(result["weather_coverage_percent"], 20.0)
        self.assertTrue(result["data_quality_notes"])

    def test_missing_component_reweights(self):
        days = [{"temperature_max_c": 22, "precipitation_probability_max_percent": 50}] * 2
        result = calculate_weather_score(days, self.prefs)
        # T=100 (0.5), R=50 (0.3), rüzgâr yok -> (50+15)/0.8 = 81.25
        self.assertEqual(result["weather_score"], 81.2)
        self.assertTrue(any("Rüzgâr" in n for n in result["data_quality_notes"]))

    def test_score_always_in_range(self):
        days = [{"temperature_max_c": 60, "precipitation_probability_max_percent": 150,
                 "wind_speed_max_kmh": 999}]
        self.assertEqual(calculate_weather_score(days, self.prefs)["weather_score"], 0.0)

    def test_invalid_preferences(self):
        with self.assertRaises(WeatherScoringError):
            WeatherPreferences(ideal_temp_min_c=30, ideal_temp_max_c=20)
        with self.assertRaises(WeatherScoringError):
            WeatherPreferences(temperature_weight=0, rain_weight=0, wind_weight=0)


# ------------------------------------------------------------------ konum
class LocationServiceTests(unittest.TestCase):
    def test_picks_correct_country(self):
        _, ls, _ = make_services()
        loc = ls.get_location("Valencia")
        self.assertEqual(loc.country_code, "ES")
        self.assertAlmostEqual(loc.latitude, 39.47)

    def test_slash_names(self):
        self.assertEqual(search_name_for("Cologne / Bonn"), "Cologne")
        _, ls, _ = make_services()
        loc = ls.get_location("Cologne / Bonn")
        self.assertEqual(loc.destination_key, "Cologne / Bonn")
        self.assertEqual(loc.name, "Cologne")

    def test_not_found(self):
        _, ls, _ = make_services()
        with self.assertRaises(LocationNotFoundError):
            ls.get_location("Atlantis")

    def test_cache_avoids_second_call(self):
        session, ls, _ = make_services()
        ls.get_location("Prague")
        ls.get_location("Prague")
        self.assertEqual(len(session.calls), 1)

    def test_cache_file_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "loc.json")
            session = FakeSession()
            LocationService(session=session, cache_path=path).get_location("Prague")
            session2 = FakeSession()
            loc = LocationService(session=session2, cache_path=path).get_location("Prague")
            self.assertEqual(loc.country_code, "CZ")
            self.assertEqual(session2.calls, [])

    def test_empty_name(self):
        _, ls, _ = make_services()
        with self.assertRaises(ValueError):
            ls.get_location("  ")


# ------------------------------------------------------------------ hava servisi
class WeatherServiceTests(unittest.TestCase):
    def test_trip_dates_inclusive(self):
        self.assertEqual(len(trip_dates("2026-11-20", "2026-11-24")), 5)
        with self.assertRaises(WeatherInputError):
            trip_dates("2026-11-24", "2026-11-20")
        with self.assertRaises(WeatherInputError):
            trip_dates("20.11.2026", "2026-11-24")

    def test_shift_years_leap_day(self):
        self.assertEqual(shift_years(date(2028, 2, 29), -1), date(2027, 2, 28))

    def test_forecast_range(self):
        session, _, ws = make_services()
        out = ws.get_daily_weather(50.0, 14.0, "2026-12-10", "2026-12-14", today=TODAY)
        self.assertEqual(len(out["days"]), 5)
        self.assertEqual(out["sources"], ["open-meteo-forecast"])
        day = out["days"][0]
        self.assertEqual(day["date"], "2026-12-10")
        self.assertEqual(day["temperature_max_c"], 20.0)
        self.assertEqual(day["precipitation_probability_max_percent"], 20.0)
        self.assertEqual(day["weather_code"], 3)
        self.assertIsInstance(day["weather_code"], int)
        self.assertEqual(session.calls[0][1]["timezone"], "auto")

    def test_far_future_uses_climate_average(self):
        session, _, ws = make_services()
        out = ws.get_daily_weather(50.0, 14.0, "2027-03-01", "2027-03-03", today=TODAY)
        self.assertEqual(out["sources"], ["open-meteo-climate-estimate"])
        archive_years = sorted(int(p["start_date"][:4]) for u, p in session.calls if u == ARCHIVE_URL)
        self.assertEqual(archive_years, [2024, 2025, 2026])
        day = out["days"][0]
        self.assertIsNone(day["weather_code"])
        self.assertTrue(any("gerçek tahmin değildir" in n for n in out["notes"]))

    def test_climate_values_are_averaged(self):
        session, _, ws = make_services()
        # 2027-12 tarihleri: 2026-12 henüz arşivde değil -> 2025, 2024, 2023 kullanılmalı
        out = ws.get_daily_weather(50.0, 14.0, "2027-12-20", "2027-12-21", today=TODAY)
        archive_years = sorted(int(p["start_date"][:4]) for u, p in session.calls if u == ARCHIVE_URL)
        self.assertEqual(archive_years, [2023, 2024, 2025])
        day = out["days"][0]
        self.assertEqual(day["temperature_max_c"], 14.0)              # (12+14+16)/3
        self.assertAlmostEqual(day["precipitation_probability_max_percent"], 33.3)  # 3 yılın 1'i yağışlı
        self.assertAlmostEqual(day["precipitation_sum_mm"], 0.7)

    def test_mixed_forecast_and_climate(self):
        _, _, ws = make_services()
        # bugün+15 = 2026-12-18 tahmin, sonrası iklim
        out = ws.get_daily_weather(50.0, 14.0, "2026-12-16", "2026-12-21", today=TODAY)
        self.assertEqual(out["sources"], ["open-meteo-forecast", "open-meteo-climate-estimate"])
        self.assertEqual([d["source"] for d in out["days"]],
                         ["open-meteo-forecast"] * 3 + ["open-meteo-climate-estimate"] * 3)

    def test_past_uses_archive(self):
        session, _, ws = make_services()
        out = ws.get_daily_weather(50.0, 14.0, "2026-11-20", "2026-11-24", today=TODAY)
        self.assertEqual(out["sources"], ["open-meteo-archive"])
        self.assertIsNone(out["days"][0]["precipitation_probability_max_percent"])
        self.assertEqual(session.calls[0][0], ARCHIVE_URL)

    def test_retry_on_server_error(self):
        session, _, ws = make_services(fail_first=2)
        out = ws.get_daily_weather(50.0, 14.0, "2026-12-10", "2026-12-11", today=TODAY)
        self.assertEqual(out["days"][0]["temperature_max_c"], 20.0)
        self.assertEqual(len(session.calls), 3)

    def test_api_failure_does_not_crash(self):
        _, _, ws = make_services(forecast_status=400)
        out = ws.get_daily_weather(50.0, 14.0, "2026-12-10", "2026-12-11", today=TODAY)
        self.assertTrue(all(d["temperature_max_c"] is None for d in out["days"]))
        self.assertEqual(len(out["days"]), 2)
        self.assertTrue(out["notes"])

    def test_cache(self):
        session, _, ws = make_services()
        ws.get_daily_weather(50.0, 14.0, "2026-12-10", "2026-12-11", today=TODAY)
        ws.get_daily_weather(50.0, 14.0, "2026-12-10", "2026-12-11", today=TODAY)
        self.assertEqual(len(session.calls), 1)


# ------------------------------------------------------------------ uçtan uca
class AnalyzeCityTests(unittest.TestCase):
    def test_contract_fields(self):
        _, ls, ws = make_services()
        out = analyze_city_weather("Prague", "2026-12-10", "2026-12-14",
                                   location_service=ls, weather_service=ws, today=TODAY)
        for key in ("destination_key", "weather_score", "weather_coverage_percent",
                    "temperature_score", "rain_score", "wind_score", "weather_days",
                    "latitude", "longitude", "country_code", "data_quality_notes"):
            self.assertIn(key, out)
        self.assertEqual(out["destination_key"], "Prague")
        # T=100, R=80, W=100 -> 50 + 24 + 20 = 94
        self.assertEqual(out["weather_score"], 94.0)

    def test_unknown_city_returns_none_score(self):
        _, ls, ws = make_services()
        out = analyze_city_weather("Atlantis", "2026-12-10", "2026-12-14",
                                   location_service=ls, weather_service=ws, today=TODAY)
        self.assertIsNone(out["weather_score"])
        self.assertTrue(out["data_quality_notes"])

    def test_threaded_keeps_order(self):
        _, ls, ws = make_services()
        out = analyze_cities_weather(["Rome", "Prague", "Valencia"], "2026-12-10", "2026-12-12",
                                     location_service=ls, weather_service=ws, today=TODAY)
        self.assertEqual([o["destination_key"] for o in out], ["Rome", "Prague", "Valencia"])

    def test_integrates_with_teammates_scoring_and_repository(self):
        from budgettrail.repositories.result_repository import ResultRepository
        from budgettrail.services.recommendation_service import generate_recommendations
        from budgettrail.services.scoring_service import ScoringService

        _, ls, ws = make_services()
        weather_rows = analyze_cities_weather(["Prague", "Rome"], "2026-12-10", "2026-12-14",
                                              location_service=ls, weather_service=ws, today=TODAY)
        costs = {"Prague": 1192.0, "Rome": 1771.0}   # 2. kişinin modülünden gelecek
        rows = [{**w, "total_estimated_cost": costs[w["destination_key"]], "currency": "EUR"}
                for w in weather_rows]
        scored = ScoringService().score_destinations(rows, budget=1500, cost_weight=60, weather_weight=40)
        self.assertEqual(scored[0]["destination_key"], "Prague")
        self.assertEqual(scored[0]["overall_score"], 0.6 * 100 + 0.4 * 94.0)
        result = generate_recommendations(scored)
        self.assertEqual(result.best_destination_key, "Prague")

        with tempfile.TemporaryDirectory() as tmp:
            repo = ResultRepository(os.path.join(tmp, "t.db"))
            trip_id = repo.save_comparison(
                {"name": "test", "start_date": "2026-12-10", "end_date": "2026-12-14",
                 "traveler_count": 2, "budget_amount": 1500, "budget_currency": "EUR"},
                result.destinations,
            )
            saved = repo.get_comparison(trip_id)
            self.assertEqual(len(saved["destinations"][0]["weather_days"]), 5)
            self.assertEqual(saved["destinations"][0]["latitude"], 50.088)


if __name__ == "__main__":
    unittest.main()
