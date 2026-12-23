"""Uygulama katmanının birim testleri: python -m pytest -q

Hava puanının bileşen testleri (T, R, W, kapsam, konum, iklim tahmini)
test_weather_module.py içindedir; burada maliyet, sıralama, öneri ve iki
modülün birlikte çalışması test edilir.
"""
from datetime import date, timedelta
from unittest.mock import MagicMock

import pytest

from api_client import ApiError
from budgettrail.services.location_service import LocationNotFoundError, LocationService
from budgettrail.services.weather_service import WeatherService
from cost_service import CostService
from database import history, save_comparison
from demo_data import demo_weather
from exchange_service import ExchangeService
from models import Trip
from recommendation_service import fmt_money, headline
from scoring_engine import cost_scores
from test_weather_module import FakeSession
from trip_planner import TripPlanner

START = date(2026, 11, 20)


@pytest.fixture
def services():
    fx = ExchangeService(offline=True)
    costs = CostService(fx)
    planner = TripPlanner(LocationService(), WeatherService(), costs, fx, offline=True)
    return fx, costs, planner, {c.key: c for c in costs.cities()}


def make_trip(cities, keys, **kw):
    base = dict(start_date=START, end_date=START + timedelta(days=4), travelers=2, budget=1500)
    base.update(kw)
    return Trip(cities=[cities[k] for k in keys], **base)


# ---------- maliyet puanı ve kur ----------
def test_cost_scores_minmax_and_equal_costs():
    assert cost_scores([1000, 1500, 2000]) == [100, 50, 0]
    assert cost_scores([1200, 1200]) == [100, 100]   # sıfıra bölme yok


def test_trip_derived_values():
    t = Trip(cities=[], start_date=START, end_date=START + timedelta(days=4), travelers=3, budget=1)
    assert (t.days, t.nights, t.rooms) == (5, 4, 2)


def test_cost_breakdown_rome(services):
    _, costs, _, cities = services
    trip = make_trip(cities, ["Rome"], transport_per_person={"Rome": 200})
    c = costs.calculate(trip, cities["Rome"])
    assert c.transport == 400                 # 2 kişi × 200
    assert c.stay == 4 * 1 * 120              # 4 gece × 1 oda × 120 EUR (ekibin tablosu)
    assert c.food == 5 * 2 * 35
    assert c.local == 5 * 2 * 8 and c.activity == 5 * 2 * 15
    assert c.buffer == pytest.approx(0.10 * (c.total - c.buffer))


def test_tier_multipliers_scale_from_team_prices(services):
    _, costs, _, cities = services
    base = costs.calculate(make_trip(cities, ["Rome"]), cities["Rome"])
    cheap = costs.calculate(make_trip(cities, ["Rome"], hotel_tier="economy", food_tier="budget"), cities["Rome"])
    assert cheap.stay == pytest.approx(base.stay * 0.65) and cheap.food == pytest.approx(base.food * 0.70)


def test_all_team_cities_load_with_country_code_and_rate(services):
    fx, costs, _, cities = services
    assert len(cities) == 108
    assert all(c.country_code for c in cities.values())
    assert cities["Cologne / Bonn"].name_tr == "Köln / Bonn"
    trip = make_trip(cities, ["Tbilisi"], transport_per_person={"Tbilisi": 300})
    assert costs.calculate(trip, cities["Tbilisi"]).total > 300      # GEL → EUR çevrildi


def test_missing_live_rate_uses_approx_table_and_is_flagged():
    client = MagicMock()
    client.get_json.return_value = [{"date": "2026-12-11", "base": "EUR", "quote": "CZK", "rate": 24.3}]
    fx = ExchangeService(client=client)                       # v2 yanıtı: yalnızca CZK var
    assert fx.convert(24.3, "CZK", "EUR") == pytest.approx(1.0)
    assert not fx.is_approx("CZK") and fx.is_approx("RSD")
    assert fx.convert(117.2, "RSD", "EUR") == pytest.approx(1.0)
    assert "RSD" in fx.approx_currencies and fx.source == "frankfurter-v2"


def test_ticket_default_missing_for_unknown_city(services):
    _, costs, _, cities = services
    assert costs.default_transport("Prague", "EUR") == 180
    assert costs.default_transport("Tbilisi", "EUR") is None


def test_currency_conversion_uses_cross_rate():
    fx = ExchangeService(offline=True)
    assert fx.convert(24.5, "CZK", "EUR") == pytest.approx(1.0)
    assert fx.convert(1, "EUR", "TRY") == pytest.approx(50.0)
    assert fx.rate("HUF", "CZK") == pytest.approx(24.5 / 390)


def test_exchange_falls_back_when_api_fails():
    client = MagicMock()
    client.get_json.side_effect = ApiError("Frankfurter", "bağlantı kurulamadı")
    fx = ExchangeService(client=client)
    assert fx.convert(24.5, "CZK", "EUR") == pytest.approx(1.0)
    assert fx.using_fallback


# ---------- uçtan uca senaryo (sunum, slayt 02 ve 07) ----------
def test_sample_scenario_recommends_budapest(services):
    _, _, planner, cities = services
    result = planner.plan(make_trip(cities, ["Prague", "Rome", "Budapest"]))
    names = [r.city.name_tr for r in result.results]
    assert names[0] == "Budapeşte"
    rome = next(r for r in result.results if r.city.key == "Rome")
    assert not rome.within_budget and rome.rank == 3
    assert "bütçenizi" in rome.warning
    assert "bütçenizin altında" in headline(result.results[0])


def test_temperature_preference_changes_weather_score_without_refetch(services):
    _, _, planner, cities = services
    trip = make_trip(cities, ["Prague", "Rome"])
    reports, _ = planner.fetch_all(trip)
    warm, _ = planner.score(trip, reports)
    trip.temp_min, trip.temp_max = 10, 16           # serin hava seven kullanıcı
    cool, _ = planner.score(trip, reports)
    score = lambda rs, k: next(r.weather_score.total for r in rs if r.city.key == k)
    assert score(cool, "Prague") > score(warm, "Prague")


def test_over_budget_city_never_ranks_above_affordable_one(services):
    _, _, planner, cities = services
    trip = make_trip(cities, ["Prague", "Rome", "Budapest"], cost_weight=0.0)  # yalnızca hava
    assert planner.plan(trip).results[0].within_budget


def test_parallel_and_sequential_give_same_results(services):
    _, _, planner, cities = services
    trip = make_trip(cities, ["Prague", "Rome", "Budapest", "Vienna"])
    seq = [(r.city.key, round(r.overall, 6)) for r in planner.plan(trip, parallel=False).results]
    par = [(r.city.key, round(r.overall, 6)) for r in planner.plan(trip, parallel=True).results]
    assert seq == par


def test_failed_city_is_reported_not_crashing(services):
    _, _, planner, cities = services
    trip = make_trip(cities, ["Prague", "Rome"])

    def flaky(city, t):
        if city.key == "Rome":
            raise LocationNotFoundError("Roma için konum bulunamadı")
        return demo_weather(city.key, t.start_date, t.end_date)

    reports, errors = planner.fetch_all(trip, fetcher=flaky)
    assert list(reports) == ["Prague"] and errors == {"Roma": "Roma için konum bulunamadı"}


def test_city_without_weather_is_excluded_not_scored_zero(services):
    _, _, planner, cities = services
    trip = make_trip(cities, ["Prague", "Budapest"])
    reports, _ = planner.fetch_all(trip)
    for day in reports["Prague"].raw_days:          # Prag'ın hava verisi hiç gelmemiş gibi
        day["temperature_max_c"] = None
    results, unscored = planner.score(trip, reports)
    assert [r.city.key for r in results] == ["Budapest"]
    assert "Prag" in unscored


# ---------- iki modül birlikte: gerçek servisler, sahte HTTP ----------
def test_planner_with_teammate_services_and_fake_http():
    session = FakeSession()
    fx = ExchangeService(offline=True)
    costs = CostService(fx)
    planner = TripPlanner(LocationService(session=session), WeatherService(session=session, sleep=lambda s: None),
                          costs, fx)
    cities = {c.key: c for c in costs.cities()}
    start = date.today() + timedelta(days=7)         # tahmin penceresinde
    trip = make_trip(cities, ["Prague", "Rome"], start_date=start, end_date=start + timedelta(days=4))
    result = planner.plan(trip)
    assert result.errors == {}
    assert all(r.weather.source == "forecast" for r in result.results)
    # FakeSession: 20 °C, %20 yağış, 15 km/s  →  T=100, R=80, W=100  →  S_w = 94
    assert all(r.weather_score.total == 94.0 for r in result.results)
    assert result.results[0].city.key == "Prague"    # aynı hava, Prag daha ucuz


# ---------- veritabanı ve biçimlendirme ----------
def test_save_and_read_history(tmp_path, services):
    _, _, planner, cities = services
    trip = make_trip(cities, ["Prague", "Budapest"])
    results = planner.plan(trip).results
    db = tmp_path / "t.db"
    trip_id = save_comparison(trip, results, db)
    df = history(db)
    assert df.iloc[0]["No"] == trip_id and df.iloc[0]["Öneri"] == results[0].city.name_tr


def test_money_format_is_turkish():
    assert fmt_money(1500, "EUR") == "1.500 EUR"
