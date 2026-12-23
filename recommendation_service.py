"""Kural tabanlı açıklama üretici: "neden bu şehir?" sorusunun metni."""
from __future__ import annotations

from typing import List

from models import CityResult, Trip

GOOD = 70.0   # Bir alt puanın "iyi" sayıldığı eşik


def _at_least(value, threshold: float) -> bool:
    """Eksik (None) bileşen hiçbir zaman "iyi" sayılmaz."""
    return value is not None and value >= threshold


def fmt_money(amount: float, ccy: str) -> str:
    """Türkçe biçim: 1.500 EUR"""
    return f"{amount:,.0f}".replace(",", ".") + f" {ccy}"


def explain(results: List[CityResult], trip: Trip) -> None:
    """Her sonuca `reasons` ve gerekiyorsa `warning` ekler (yerinde günceller)."""
    if not results:
        return
    cheapest = min(results, key=lambda r: r.cost.total)
    best_weather = max(results, key=lambda r: r.weather_score.total)

    for r in results:
        reasons = []
        ws = r.weather_score
        if r.within_budget:
            reasons.append("tahmini maliyet bütçenizin altında")
        if _at_least(ws.temperature, GOOD):
            reasons.append("sıcaklık hedef aralığınıza yakın")
        if r is cheapest and len(results) > 1:
            reasons.append("adaylar arasında en ekonomik seçenek")
        if r is best_weather and len(results) > 1 and r is not cheapest:
            reasons.append("hava koşulları adaylar arasında en iyisi")
        if _at_least(ws.rain, GOOD):
            reasons.append("az yağış bekleniyor")
        if _at_least(ws.wind, 90):
            reasons.append("rüzgâr yürüyüşe elverişli")
        r.reasons = reasons   # Önem sırasına göre: bütçe, sıcaklık, kıyas, yağış, rüzgâr

        if not r.within_budget:
            over = r.cost.total - trip.budget
            if r is best_weather and len(results) > 1:
                r.warning = (f"Hava koşulları açısından en yüksek puanı aldı ancak tahmini toplam maliyet "
                             f"{fmt_money(trip.budget, trip.currency)} bütçenizi "
                             f"{fmt_money(over, trip.currency)} aşıyor.")
            else:
                r.warning = (f"Tahmini toplam maliyet bütçenizi {fmt_money(over, trip.currency)} aşıyor.")


def headline(top: CityResult, max_reasons: int = 3) -> str:
    """Öneri kartındaki tek cümlelik gerekçe (en önemli 3 neden)."""
    reasons = top.reasons[:max_reasons]
    if not reasons:
        return f"{top.city.name_tr}, seçtiğiniz ağırlıklara göre en yüksek genel puanı aldı."
    text = ", ".join(reasons[:-1])
    text = f"{text} ve {reasons[-1]}" if text else reasons[-1]
    return text[0].upper() + text[1:] + "."
