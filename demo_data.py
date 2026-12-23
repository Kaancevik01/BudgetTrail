"""Çevrimdışı demo verisi.

İnternet yokken ya da sunum sırasında API'lere güvenmek istemediğinizde
kullanılır. Değerler GERÇEK TAHMİN DEĞİLDİR; yalnızca arayüzü göstermek için
sabit, tekrarlanabilir örneklerdir ve arayüzde "Demo verisi" rozetiyle işaretlenir.
Günler, budgettrail.services.weather_service'in döndürdüğü biçimdedir; böylece
aynı puanlama kodu (weather_scoring) demo verisine de uygulanır.
"""
from __future__ import annotations

from datetime import date, timedelta

from models import WeatherDay, WeatherReport

# Şehir (city_prices.csv'deki ad): (temp_max, temp_min, yağış olasılığı %, yağış mm, rüzgâr km/s)
_BASE = {
    "Prague":    (16.0, 7.0, 35, 1.2, 18),
    "Rome":      (22.0, 13.0, 15, 0.3, 12),
    "Budapest":  (19.0, 9.0, 25, 0.8, 14),
    "Vienna":    (17.0, 8.0, 30, 1.0, 22),
    "Barcelona": (22.0, 15.0, 20, 0.6, 16),
    "Lisbon":    (21.0, 14.0, 30, 1.4, 20),
    "Krakow":    (15.0, 6.0, 40, 1.5, 17),
    "Amsterdam": (14.0, 8.0, 55, 2.6, 28),
    "Paris":     (17.0, 9.0, 40, 1.6, 18),
    "Berlin":    (16.0, 7.0, 35, 1.1, 20),
}


def _generic_base(city_key: str):
    """Listede olmayan şehirler için ada bağlı, sabit (her çalıştırmada aynı) örnek değerler."""
    h = sum(ord(ch) * (i + 1) for i, ch in enumerate(city_key))
    tmax = 12.0 + h % 13            # 12–24 °C
    return (tmax, tmax - 8.0, 15 + h % 45, round((h % 25) / 10, 1), 10 + h % 18)


# Günden güne küçük, sabit dalgalanma (rastgele değil, her çalıştırmada aynı)
_WAVE = [0.0, 1.5, -1.0, 2.0, -0.5, 1.0, -1.5]


def demo_days(city_key: str, start: date, end: date) -> list[dict]:
    tmax, tmin, prob, mm, wind = _BASE.get(city_key) or _generic_base(city_key)
    days = []
    for i in range((end - start).days + 1):
        w = _WAVE[i % len(_WAVE)]
        days.append({
            "date": (start + timedelta(days=i)).isoformat(),
            "temperature_max_c": round(tmax + w, 1),
            "temperature_min_c": round(tmin + w / 2, 1),
            "precipitation_probability_max_percent": float(max(0.0, min(100.0, prob + 6 * w))),
            "precipitation_sum_mm": round(max(0.0, mm + 0.3 * w), 1),
            "wind_speed_max_kmh": max(0.0, wind - w),
            "weather_code": None,
            "source": "demo",
            "fetched_at": None,
        })
    return days


def demo_weather(city_key: str, start: date, end: date) -> WeatherReport:
    raw = demo_days(city_key, start, end)
    return WeatherReport(days=[WeatherDay.from_service(d) for d in raw], raw_days=raw, sources=["demo"])
