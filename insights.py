"""Sonuçları anlatıya çeviren yardımcılar (saf Python, Streamlit'e bağımlı değil).

Her fonksiyon yalnızca hesaplanmış sonuçlardan cümle kurar; yeni veri uydurmaz.
  * decision_story  — "Karar özeti": kazanan, ikinciyle farkı, bütçe, sağlamlık, veri kaynağı
  * weight_segments — Maliyet ağırlığı %0–100 arasında hangi şehrin önerildiği
  * budget_story    — Bir şehrin bütçe kullanımı ve en büyük kalemi
  * weather_story   — Bir şehrin gün gün havasının özeti
"""
from __future__ import annotations

from typing import List, Optional, Tuple

from models import CityResult, Trip
from recommendation_service import fmt_money

MONTHS_TR = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos",
             "Eylül", "Ekim", "Kasım", "Aralık"]


def _fmt(x: float, digits: int = 0) -> str:
    s = f"{x:,.{digits}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def _day(d) -> str:
    return f"{d.day} {MONTHS_TR[d.month - 1]}"


# ---------------------------------------------------------------- ağırlık duyarlılığı
def winner_for_weight(results: List[CityResult], cost_weight: float) -> Optional[CityResult]:
    """scoring_engine.rank ile aynı kural: bütçeye uyanlar önce, sonra genel puan."""
    if not results:
        return None
    def overall(r: CityResult) -> float:
        return cost_weight * r.cost_score + (1 - cost_weight) * r.weather_score.total
    return sorted(results, key=lambda r: (not r.within_budget, -overall(r)))[0]


def weight_segments(results: List[CityResult], step: int = 5) -> List[Tuple[int, int, CityResult]]:
    """[(başlangıç %, bitiş %, kazanan), ...] — maliyet ağırlığı ekseninde."""
    segments: List[Tuple[int, int, CityResult]] = []
    for pct in range(0, 101, step):
        w = winner_for_weight(results, pct / 100)
        if segments and segments[-1][2] is w:
            segments[-1] = (segments[-1][0], pct, w)
        else:
            segments.append((pct, pct, w))
    return segments


def robustness_sentence(results: List[CityResult], trip: Trip) -> str:
    segs = weight_segments(results)
    top = results[0]
    if len(segs) == 1:
        return (f"Maliyet–hava ağırlığını nasıl ayarlarsan ayarla {top.city.name_tr} önde kalıyor; "
                "bu öneri tercihine karşı sağlam.")
    current = round(trip.cost_weight * 100)
    # Mevcut ağırlığa en yakın sınırlar
    boundaries = [(segs[i][1], segs[i + 1][0], segs[i][2], segs[i + 1][2]) for i in range(len(segs) - 1)]
    lo_b = [b for b in boundaries if b[1] <= current]
    hi_b = [b for b in boundaries if b[0] >= current]
    parts = []
    if lo_b:
        a_end, _, a, _ = lo_b[-1]
        parts.append(f"maliyeti tamamen yok sayarsan (%0) {a.city.name_tr} öne geçiyor" if a_end == 0 else
                     f"maliyet ağırlığını %{a_end} veya altına indirirsen {a.city.name_tr} öne geçiyor")
    if hi_b:
        _, b_start, _, b = hi_b[0]
        parts.append(f"yalnızca maliyete bakarsan (%100) {b.city.name_tr} öne geçiyor" if b_start == 100 else
                     f"%{b_start} veya üstüne çıkarırsan {b.city.name_tr} öne geçiyor")
    if not parts:
        return ""
    own = next((e - st for st, e, w in segs if w is top), 0)
    lead = (f"{top.city.name_tr} neredeyse her ayarda önde; yalnızca uç durumda değişiyor: "
            if own >= 80 else "Sonuç ağırlığa duyarlı: ")
    return lead + ", ".join(parts) + "."


# ---------------------------------------------------------------- karar özeti
def decision_story(results: List[CityResult], trip: Trip) -> List[str]:
    if not results:
        return []
    ccy = trip.currency
    top = results[0]
    n = len(results)
    out: List[str] = []

    lead = (f"{top.city.name_tr}, {n} aday arasında {round(top.overall)} puanla öne çıkıyor."
            if top.within_budget else
            f"Hiçbir aday bütçeye sığmadı; en yüksek puanı {round(top.overall)} ile {top.city.name_tr} aldı.")
    out.append(lead)

    if n > 1:
        second = results[1]
        cost_diff = second.cost.total - top.cost.total
        w_diff = top.weather_score.total - second.weather_score.total
        cost_txt = (f"{fmt_money(abs(cost_diff), ccy)} daha ucuz" if cost_diff > 0.5 else
                    f"{fmt_money(abs(cost_diff), ccy)} daha pahalı" if cost_diff < -0.5 else "neredeyse aynı fiyatta")
        if abs(w_diff) < 1:
            w_txt = "hava puanı neredeyse aynı"
        else:
            w_txt = f"hava puanı {_fmt(abs(w_diff))} puan daha {'yüksek' if w_diff > 0 else 'düşük'}"
        joiner = "ve" if (cost_diff > 0.5) == (w_diff >= 1) or abs(w_diff) < 1 else "ama"
        out.append(f"İkinci sıradaki şehirle ({second.city.name_tr}) karşılaştırıldığında {cost_txt} {joiner} {w_txt}.")

    share = top.cost.total / trip.budget * 100 if trip.budget else 0
    per_day = top.cost.total / max(trip.travelers, 1) / max(trip.days, 1)
    if top.within_budget:
        out.append(f"Tahmini toplam {fmt_money(top.cost.total, ccy)}, yani bütçenin %{_fmt(share)} kadarı; geriye "
                   f"{fmt_money(trip.budget - top.cost.total, ccy)} kalıyor. Bu, kişi başı günde yaklaşık "
                   f"{fmt_money(per_day, ccy)} demek.")
    else:
        out.append(f"Tahmini toplam {fmt_money(top.cost.total, ccy)} ile bütçeyi "
                   f"{fmt_money(top.cost.total - trip.budget, ccy)} aşıyor.")

    over = [r for r in results if not r.within_budget and r is not top]
    if over:
        best_w = max(results, key=lambda r: r.weather_score.total)
        names = ", ".join(r.city.name_tr for r in over)
        if best_w in over:
            out.append(f"{best_w.city.name_tr} havada en iyi puanı alsa da bütçeyi aştığı için sıralamanın sonuna alındı.")
        else:
            out.append(f"{names} bütçeyi aştığı için sıralamanın sonunda.")

    robust = robustness_sentence(results, trip)
    if robust:
        out.append(robust)
    return out


# ---------------------------------------------------------------- şehir bazında
def budget_story(r: CityResult, trip: Trip) -> str:
    items = r.cost.as_dict()
    name, value = max(items.items(), key=lambda kv: kv[1])
    share = value / r.cost.total * 100 if r.cost.total else 0
    per_day = r.cost.total / max(trip.travelers, 1) / max(trip.days, 1)
    return (f"En büyük kalem {name.lower()}: toplamın %{_fmt(share)} kadarı. Kişi başı günlük ortalama "
            f"{fmt_money(per_day, trip.currency)}.")


def weather_story(r: CityResult, trip: Trip) -> str:
    days = [d for d in r.weather.days if d.temp_max is not None]
    if not days:
        return "Bu şehir için gün gün hava verisi yok."
    in_range = sum(1 for d in days if trip.temp_min <= d.temp_max <= trip.temp_max)
    warm = max(days, key=lambda d: d.temp_max)
    cool = min(days, key=lambda d: d.temp_max)
    rainy = [d for d in r.weather.days if d.precip_probability is not None and d.precip_probability >= 50]
    parts = [f"{len(days)} günün {in_range} tanesinde gündüz sıcaklığı hedef aralıkta."]
    if warm is not cool:
        parts.append(f"En ılık gün {_day(warm.day)} ({_fmt(warm.temp_max)} °C), en serin gün "
                     f"{_day(cool.day)} ({_fmt(cool.temp_max)} °C).")
    parts.append("Yağış olasılığı %50'yi geçen gün yok." if not rainy else
                 f"Yağış olasılığı %50'yi geçen {len(rainy)} gün var; şemsiyeyi unutma.")
    return " ".join(parts)
