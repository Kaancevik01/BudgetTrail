"""Uçtan uca veri hattı: girdi → konum → hava → maliyet → kur → puan → öneri.

Konum ve hava verisi budgettrail.services paketinden (location_service,
weather_service) gelir. Her şehrin verisi birbirinden bağımsız olduğu için
şehirler ThreadPoolExecutor ile paralel çekilir (I/O-bound iş, GIL engel olmaz).
Streamlit çağrıları burada YAPILMAZ; bu modül saf Python'dur ve test edilebilir.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

from api_client import ApiError
from budgettrail.services.location_service import LocationNotFoundError, LocationService, LocationServiceError
from budgettrail.services.weather_service import WeatherService, WeatherServiceError
from cost_service import CostService
from demo_data import demo_weather
from exchange_service import ExchangeService
from models import City, CityResult, Trip, WeatherDay, WeatherReport
from recommendation_service import explain
from scoring_engine import rank, weather_score

WeatherFetcher = Callable[[City, Trip], WeatherReport]
FETCH_ERRORS = (LocationServiceError, WeatherServiceError, ApiError)


@dataclass
class PlanResult:
    results: List[CityResult]
    errors: Dict[str, str] = field(default_factory=dict)   # şehir adı -> neden sıralamaya girmedi
    fx_fallback: bool = False


class TripPlanner:
    def __init__(self, locations: LocationService, weather: WeatherService, costs: CostService,
                 exchange: ExchangeService, offline: bool = False, max_workers: int = 6):
        self.locations = locations
        self.weather = weather
        self.costs = costs
        self.exchange = exchange
        self.offline = offline
        self.max_workers = max_workers

    # --- tek şehir için hava verisi ---
    def fetch_weather(self, city: City, trip: Trip) -> WeatherReport:
        if self.offline:
            return demo_weather(city.key, trip.start_date, trip.end_date)
        try:
            location = self.locations.get_location(city.name_en, city.country_code)
        except LocationNotFoundError as exc:
            raise LocationNotFoundError(f"{city.name_tr} için konum bulunamadı") from exc
        data = self.weather.get_daily_weather(location.latitude, location.longitude,
                                              trip.start_date, trip.end_date)
        return WeatherReport(
            days=[WeatherDay.from_service(d) for d in data["days"]],
            raw_days=data["days"],
            sources=data["sources"],
            notes=data["notes"],
        )

    def fetch_all(self, trip: Trip, parallel: bool = True,
                  fetcher: Optional[WeatherFetcher] = None) -> Tuple[Dict[str, WeatherReport], Dict[str, str]]:
        fetch = fetcher or self.fetch_weather
        reports: Dict[str, WeatherReport] = {}
        errors: Dict[str, str] = {}
        if parallel and len(trip.cities) > 1:
            with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
                futures = {pool.submit(fetch, c, trip): c for c in trip.cities}
                for fut in as_completed(futures):
                    city = futures[fut]
                    try:
                        reports[city.key] = fut.result()
                    except FETCH_ERRORS as exc:
                        errors[city.name_tr] = str(exc)
        else:
            for city in trip.cities:
                try:
                    reports[city.key] = fetch(city, trip)
                except FETCH_ERRORS as exc:
                    errors[city.name_tr] = str(exc)
        return reports, errors

    # --- puanlama: ağır iş yok, her slider değişiminde yeniden çalışabilir ---
    def score(self, trip: Trip, reports: Dict[str, WeatherReport]) -> Tuple[List[CityResult], Dict[str, str]]:
        """Sıralanmış sonuçlar ve hava puanı hesaplanamadığı için dışarıda kalan şehirler."""
        results: List[CityResult] = []
        unscored: Dict[str, str] = {}
        for city in trip.cities:
            report = reports.get(city.key)
            if report is None:
                continue
            ws = weather_score(report, trip)
            if ws.total is None:   # None asla 0 sayılmaz: şehir sıralamaya alınmaz
                reason = " ".join(report.notes + ws.notes) or "Hava verisi yetersiz."
                unscored[city.name_tr] = reason
                continue
            results.append(CityResult(city=city, cost=self.costs.calculate(trip, city),
                                      weather=report, weather_score=ws))
        ordered = rank(results, trip)
        explain(ordered, trip)
        return ordered, unscored

    def plan(self, trip: Trip, parallel: bool = True) -> PlanResult:
        reports, errors = self.fetch_all(trip, parallel=parallel)
        results, unscored = self.score(trip, reports)
        return PlanResult(results=results, errors={**errors, **unscored},
                          fx_fallback=self.exchange.using_fallback)
