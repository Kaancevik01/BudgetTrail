"""BudgetTrail veri sınıfları (OOP katmanı).

Uygulamanın tüm modülleri bu sınıflarla konuşur; API'den gelen ham JSON
servis katmanında bu nesnelere dönüştürülür.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import List, Optional


@dataclass(frozen=True)
class City:
    """Karşılaştırılabilir bir aday şehir."""
    key: str                 # city_prices.csv'deki şehir adı (örn. "Prague"), modüller arası ortak anahtar
    name_tr: str             # Arayüzde görünen ad (örn. "Prag")
    name_en: str             # Geocoding sorgusunda kullanılan ad
    country_code: str        # ISO-3166 alfa-2, geocoding belirsizliğini çözer
    currency: str            # Yerel fiyatların para birimi (örn. "CZK")
    latitude: Optional[float] = None
    longitude: Optional[float] = None


@dataclass
class Trip:
    """Kullanıcının karşılaştırma isteği."""
    cities: List[City]
    start_date: date
    end_date: date
    travelers: int
    budget: float
    currency: str = "EUR"
    hotel_tier: str = "mid"          # economy | mid | comfort (mid = fiyat tablosundaki değer)
    food_tier: str = "mid"           # budget | mid | high
    temp_min: float = 18.0
    temp_max: float = 25.0
    cost_weight: float = 0.60        # Hava ağırlığı = 1 - cost_weight
    buffer_rate: float = 0.10        # Beklenmeyen harcama payı
    transport_per_person: dict = field(default_factory=dict)  # city.key -> gidiş-dönüş bilet (trip.currency)

    @property
    def days(self) -> int:
        return (self.end_date - self.start_date).days + 1

    @property
    def nights(self) -> int:
        return max(self.days - 1, 0)

    @property
    def rooms(self) -> int:
        # Her odada en fazla 2 kişi varsayılır.
        return (self.travelers + 1) // 2

    @property
    def weather_weight(self) -> float:
        return round(1.0 - self.cost_weight, 4)


@dataclass
class CostBreakdown:
    """C_total = C_transport + C_stay + C_food + C_local + C_act + C_buffer"""
    transport: float
    stay: float
    food: float
    local: float
    activity: float
    buffer: float
    currency: str = "EUR"

    @property
    def total(self) -> float:
        return self.transport + self.stay + self.food + self.local + self.activity + self.buffer

    def as_dict(self) -> dict:
        return {
            "Ulaşım": self.transport,
            "Konaklama": self.stay,
            "Yemek": self.food,
            "Şehir içi": self.local,
            "Aktivite": self.activity,
            "Ek pay": self.buffer,
        }


@dataclass
class WeatherDay:
    """Tek günün hava verisi. Değeri alınamayan alanlar None olabilir."""
    day: date
    temp_max: Optional[float]
    temp_min: Optional[float]
    precip_probability: Optional[float]   # 0–100 (%)
    precip_sum: Optional[float]           # mm
    wind_max: Optional[float]             # km/s
    source: Optional[str] = None

    @classmethod
    def from_service(cls, row: dict) -> "WeatherDay":
        """budgettrail.services.weather_service'in gün sözlüğünü dönüştürür."""
        return cls(
            day=date.fromisoformat(row["date"]),
            temp_max=row.get("temperature_max_c"),
            temp_min=row.get("temperature_min_c"),
            precip_probability=row.get("precipitation_probability_max_percent"),
            precip_sum=row.get("precipitation_sum_mm"),
            wind_max=row.get("wind_speed_max_kmh"),
            source=row.get("source"),
        )


def _avg(values) -> Optional[float]:
    nums = [v for v in values if v is not None]
    return sum(nums) / len(nums) if nums else None


@dataclass
class WeatherReport:
    """Bir şehrin seyahat günlerine ait hava verisi (weather_service çıktısının özeti)."""
    days: List[WeatherDay]
    raw_days: List[dict] = field(default_factory=list)   # weather_scoring'e verilen ham günler
    sources: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)       # konum/hava servisi notları

    @property
    def source(self) -> str:
        """Arayüz rozeti için baskın kaynak: demo | climate | archive | forecast | none."""
        if "demo" in self.sources:
            return "demo"
        if "open-meteo-climate-estimate" in self.sources:
            return "climate"
        if "open-meteo-archive" in self.sources:
            return "archive"
        if "open-meteo-forecast" in self.sources:
            return "forecast"
        return "none"

    @property
    def avg_temp_max(self) -> Optional[float]:
        return _avg(d.temp_max for d in self.days)

    @property
    def avg_precip_probability(self) -> Optional[float]:
        return _avg(d.precip_probability for d in self.days)

    @property
    def avg_wind(self) -> Optional[float]:
        return _avg(d.wind_max for d in self.days)


@dataclass
class WeatherScore:
    """budgettrail.services.weather_scoring.calculate_weather_score sonucunun nesne hâli.

    S_w = 0.50T + 0.30R + 0.20W. Eksik bileşen varsa ağırlıklar kalanlara dağıtılır;
    veri kapsamı yetersizse total None olur (asla 0 sayılmaz).
    """
    total: Optional[float]
    temperature: Optional[float]   # T
    rain: Optional[float]          # R
    wind: Optional[float]          # W
    coverage: float = 100.0
    highlights: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)

    @classmethod
    def from_result(cls, result: dict) -> "WeatherScore":
        return cls(
            total=result["weather_score"],
            temperature=result["temperature_score"],
            rain=result["rain_score"],
            wind=result["wind_score"],
            coverage=result["weather_coverage_percent"],
            highlights=list(result.get("weather_highlights") or []),
            notes=list(result.get("data_quality_notes") or []),
        )


@dataclass
class CityResult:
    """Bir şehrin tüm hesaplanmış sonuçları."""
    city: City
    cost: CostBreakdown
    weather: WeatherReport
    weather_score: WeatherScore
    cost_score: float = 0.0       # S_c (min-max, 0–100)
    overall: float = 0.0          # S_overall
    within_budget: bool = True
    rank: int = 0
    reasons: List[str] = field(default_factory=list)
    warning: Optional[str] = None
