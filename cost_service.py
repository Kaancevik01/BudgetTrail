"""Bileşen bazlı bütçe hesaplayıcı.

C_total = C_transport + C_stay + C_food + C_local + C_act + C_buffer

Veri kaynakları:
  * data/city_prices.csv  — ekibin fiyat tablosu (DEĞİŞTİRİLMEDEN kullanılır)
  * data/city_extras.csv  — arayüz için ek bilgiler: Türkçe ad, varsayılan bilet tahmini
  * Ülke kodu             — budgettrail.services.location_service.CITY_COUNTRY_CODES

Bilet fiyatı kullanıcıdan gelir. Yerel fiyatlar ExchangeService ile kullanıcının
bütçe para birimine çevrilir.
"""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional

import pandas as pd

from budgettrail.services.location_service import CITY_COUNTRY_CODES
from exchange_service import ExchangeService
from models import City, CostBreakdown, Trip

DATA_DIR = Path(__file__).parent / "data"
PRICES_PATH = DATA_DIR / "city_prices.csv"
EXTRAS_PATH = DATA_DIR / "city_extras.csv"

HOTEL_TIERS = {"economy": "Ekonomik otel", "mid": "Orta sınıf otel", "comfort": "Konforlu otel"}
FOOD_TIERS = {"budget": "Uygun restoran", "mid": "Orta seviye", "high": "İyi restoranlar"}

# city_prices.csv'deki fiyatlar "orta" seviye kabul edilir (çarpan 1,0).
# Diğer seviyeler bu tek fiyattan türetilir. Katsayılar varsayımdır; ekip değiştirebilir.
HOTEL_MULTIPLIER = {"economy": 0.65, "mid": 1.0, "comfort": 1.6}
FOOD_MULTIPLIER = {"budget": 0.70, "mid": 1.0, "high": 1.7}


class CostService:
    def __init__(self, exchange: ExchangeService, prices_path: Path = PRICES_PATH,
                 extras_path: Path = EXTRAS_PATH):
        self.exchange = exchange
        prices = pd.read_csv(prices_path)
        extras = pd.read_csv(extras_path) if extras_path.exists() else pd.DataFrame(columns=["city"])
        merged = prices.merge(extras, on="city", how="left")
        merged["name_tr"] = merged.get("name_tr", pd.Series(dtype=str)).fillna(merged["city"])
        self.prices = merged.set_index("city")

    def cities(self) -> List[City]:
        """Türkçe ada göre alfabetik sıralı aday şehirler."""
        out = [
            City(key=name, name_tr=row["name_tr"], name_en=name,
                 country_code=CITY_COUNTRY_CODES.get(name, ""), currency=row["currency"])
            for name, row in self.prices.iterrows()
        ]
        return sorted(out, key=lambda c: c.name_tr.replace("İ", "I").replace("Ş", "S").replace("Ü", "U")
                      .replace("Ö", "O").replace("Ç", "C").lower())

    def default_transport(self, city_key: str, to_ccy: str) -> Optional[float]:
        """Varsayılan kişi başı gidiş-dönüş bilet tahmini; tahmin yoksa None."""
        eur = self.prices.loc[city_key].get("default_ticket_eur")
        if eur is None or pd.isna(eur):
            return None
        return round(self.exchange.convert(float(eur), "EUR", to_ccy))

    def calculate(self, trip: Trip, city: City) -> CostBreakdown:
        row = self.prices.loc[city.key]
        fx = self.exchange.rate(city.currency, trip.currency)   # yerel -> bütçe para birimi

        ticket = trip.transport_per_person.get(city.key)
        if ticket is None:
            ticket = self.default_transport(city.key, trip.currency) or 0.0

        hotel_night = row["accommodation_per_room_night"] * HOTEL_MULTIPLIER[trip.hotel_tier]
        food_day = row["food_per_person_day"] * FOOD_MULTIPLIER[trip.food_tier]

        transport = ticket * trip.travelers
        stay = trip.nights * trip.rooms * hotel_night * fx
        food = trip.days * trip.travelers * food_day * fx
        local = trip.days * trip.travelers * row["transport_per_person_day"] * fx
        activity = trip.days * trip.travelers * row["activities_per_person_day"] * fx
        buffer = trip.buffer_rate * (transport + stay + food + local + activity)

        return CostBreakdown(
            transport=float(transport), stay=float(stay), food=float(food),
            local=float(local), activity=float(activity), buffer=float(buffer),
            currency=trip.currency,
        )
