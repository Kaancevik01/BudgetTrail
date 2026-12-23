"""Sıralı ve paralel (threading) veri çekiminin hız kıyası.

Kullanım:  python benchmark.py            (gerçek API'lerle, internet gerekir)
           python benchmark.py --simulate  (her istek 0.6 sn sürüyormuş gibi; internetsiz)

Çıktıyı rapordaki "Threading ve Performans" bölümünde tablo/grafik olarak kullanabilirsiniz.
"""
from __future__ import annotations

import sys
import time
from datetime import date, timedelta
from statistics import mean

from cost_service import CostService
from demo_data import demo_weather
from exchange_service import ExchangeService
from models import Trip
from trip_planner import TripPlanner
from budgettrail.services.location_service import LocationService
from budgettrail.services.weather_service import WeatherService

CITY_KEYS = ["Prague", "Rome", "Budapest", "Vienna", "Barcelona", "Lisbon"]
RUNS = 3


def main(simulate: bool) -> None:
    exchange = ExchangeService(offline=simulate)
    costs = CostService(exchange)
    planner = TripPlanner(LocationService(), WeatherService(), costs, exchange)
    cities = {c.key: c for c in costs.cities()}
    start = date.today() + timedelta(days=5)

    def slow_fake(city, trip):
        time.sleep(0.6)   # tipik geocoding + forecast gecikmesi
        return demo_weather(city.key, trip.start_date, trip.end_date)

    fetcher = slow_fake if simulate else None
    print(f"{'Şehir':>6} | {'Sıralı (sn)':>11} | {'Paralel (sn)':>12} | Hızlanma")
    print("-" * 48)
    for n in range(2, len(CITY_KEYS) + 1):
        trip = Trip(cities=[cities[k] for k in CITY_KEYS[:n]], start_date=start,
                    end_date=start + timedelta(days=4), travelers=2, budget=1500)
        timings = {}
        for parallel in (False, True):
            runs = []
            for _ in range(RUNS):
                t0 = time.perf_counter()
                planner.fetch_all(trip, parallel=parallel, fetcher=fetcher)
                runs.append(time.perf_counter() - t0)
            timings[parallel] = mean(runs)
        print(f"{n:>6} | {timings[False]:>11.2f} | {timings[True]:>12.2f} | {timings[False] / timings[True]:.1f}x")


if __name__ == "__main__":
    main(simulate="--simulate" in sys.argv)
