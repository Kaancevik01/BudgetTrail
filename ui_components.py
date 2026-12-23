"""Arayüz bileşenleri: saf Python fonksiyonları, HTML metni döndürür.

Streamlit'e bağımlı değildir; app.py bunları st.markdown(..., unsafe_allow_html=True)
ile basar. Böylece tasarım Streamlit olmadan da önizlenebilir ve test edilebilir.
Not: Streamlit markdown'ı girintili satırları kod bloğu sanabilir, bu yüzden her
bileşen tek satıra indirgenir (_compact). Başlıklar <h2> yerine <div> ile yazılır;
Streamlit <h2>'yi kendi bileşeniyle sarıp stilini eziyor.
"""
from __future__ import annotations

from html import escape
from typing import Dict, List

import insights
from cost_service import FOOD_TIERS, HOTEL_TIERS
from models import CityResult, Trip
from recommendation_service import fmt_money, headline
from theme import (COST_COLORS, COST_PART, EMERALD, GOLD, GOLD_LIGHT, OK_FG, SAPPHIRE, WARN_FG,
                   WEATHER_PART, CITY_COLORS)

SOURCE_LABELS = {
    "forecast": "Hava: Open-Meteo 16 günlük tahmin",
    "climate": "Hava: son 3 yılın iklim ortalaması",
    "archive": "Hava: gerçekleşmiş (arşiv) veri",
    "none": "Hava verisi yok",
    "demo": "Demo verisi · gerçek tahmin değil",
}
MONTHS_TR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]
DAYS_TR = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]


def _compact(html: str) -> str:
    # Satırlar boşlukla birleşir: satır sonuna düşen iki kelime yapışmasın.
    return " ".join(line.strip() for line in html.splitlines() if line.strip())


def _num(x: float | None, digits: int = 0) -> str:
    if x is None:
        return "–"   # veri yok
    s = f"{x:,.{digits}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_date(d) -> str:
    return f"{d.day} {MONTHS_TR[d.month - 1]}"


def _budget_pill(ok: bool) -> str:
    return ('<span class="bt-pill bt-pill-ok">✓ Bütçe içinde</span>' if ok
            else '<span class="bt-pill bt-pill-warn">! Bütçeyi aşıyor</span>')


# ---------------------------------------------------------------- kenar çubuğu
def sidebar_brand() -> str:
    return _compact('<div class="bt-side-brand"><div class="bt-side-logo">B</div>'
                    '<div class="bt-side-name">BudgetTrail</div></div>'
                    '<div class="bt-side-tag">Bütçene ve havaya göre şehir seç</div>')


def sidebar_section(label: str) -> str:
    return f'<div class="bt-side-section">{escape(label)}</div>'


# ---------------------------------------------------------------- başlıklar
def section_title(title: str, subtitle: str = "", eyebrow: str = "") -> str:
    eb = f'<div class="bt-eyebrow">{escape(eyebrow)}</div>' if eyebrow else ""
    sub = f'<div class="bt-section-sub">{escape(subtitle)}</div>' if subtitle else ""
    return _compact(f'<div class="bt-section-title" role="heading" aria-level="2">{eb}'
                    f'<div class="bt-section-h">{escape(title)}</div>{sub}</div>')


def header(trip: Trip | None) -> str:
    chips = ""
    if trip is not None:
        chips = "".join(f'<span class="bt-pill bt-pill-dark">{escape(t)}</span>' for t in [
            " · ".join(c.name_tr for c in trip.cities),
            f"{fmt_date(trip.start_date)} – {fmt_date(trip.end_date)} · {trip.days} gün",
            f"{trip.travelers} kişi",
            f"Bütçe {fmt_money(trip.budget, trip.currency)}",
        ]) + (f'<span class="bt-pill bt-pill-gold">Maliyet %{round(trip.cost_weight * 100)} · '
              f'Hava %{round(trip.weather_weight * 100)}</span>')
    return _compact(f"""
    <div class="bt-header">
      <div>
        <div class="bt-eyebrow" style="color:{GOLD_LIGHT}">Akıllı seyahat ve şehir öneri sistemi</div>
        <h1>Bir sonraki şehrin, <em>bütçene ve havaya</em> göre seçilsin.</h1>
        <p>BudgetTrail aday şehirlerin toplam maliyetini ve seyahat günlerindeki havayı tek bir puanda
           birleştirir, sonra önerisinin nedenini sayılarla açıklar.</p>
      </div>
      <div class="bt-chips">{chips}</div>
    </div>""")


# ---------------------------------------------------------------- öneri kartı
def recommendation_hero(top: CityResult, trip: Trip, color: str, any_within: bool) -> str:
    score = round(top.overall)
    ccy = trip.currency
    total = top.cost.total
    used = min(total / trip.budget, 1.0) * 100 if trip.budget else 100
    remaining = trip.budget - total
    meter_color = "#7BC79A" if top.within_budget else GOLD_LIGHT
    budget_note = (f"Bütçeden {fmt_money(remaining, ccy)} kalıyor" if remaining >= 0
                   else f"Bütçeyi {fmt_money(-remaining, ccy)} aşıyor")
    eyebrow = "Önerilen şehir" if any_within else "En yüksek puan · hiçbir şehir bütçeye sığmıyor"
    return _compact(f"""
    <div class="bt-hero" style="--city:{color}">
      <div>
        <div class="bt-eyebrow" style="color:{GOLD_LIGHT}">{escape(eyebrow)}</div>
        <div class="bt-hero-city">{escape(top.city.name_tr)}</div>
        <div class="bt-hero-text">{escape(headline(top))}</div>
        <div class="bt-hero-badges">
          {_budget_pill(top.within_budget)}
          <span class="bt-pill bt-pill-dark">{escape(SOURCE_LABELS.get(top.weather.source, ""))}</span>
        </div>
      </div>
      <div class="bt-ring" style="--score:{score}" role="img" aria-label="Genel puan {score} / 100">
        <div class="bt-ring-inner"><div class="bt-ring-num">{score}</div><div class="bt-ring-sub">/ 100 PUAN</div></div>
      </div>
      <div class="bt-hero-stats">
        <div class="bt-stat">
          <div class="bt-stat-label">Toplam maliyet</div>
          <div class="bt-stat-value">{fmt_money(total, ccy)}</div>
          <div class="bt-meter"><div style="width:{used:.0f}%; background:{meter_color}"></div></div>
          <div class="bt-stat-note">{escape(budget_note)}</div>
        </div>
        <div class="bt-stat">
          <div class="bt-stat-label">Gündüz sıcaklığı</div>
          <div class="bt-stat-value">{_num(top.weather.avg_temp_max, 1)} °C</div>
          <div class="bt-stat-note">Hedef aralık {_num(trip.temp_min)}–{_num(trip.temp_max)} °C</div>
        </div>
        <div class="bt-stat">
          <div class="bt-stat-label">Yağış olasılığı</div>
          <div class="bt-stat-value">%{_num(top.weather.avg_precip_probability)}</div>
          <div class="bt-stat-note">Rüzgâr ortalaması {_num(top.weather.avg_wind)} km/s</div>
        </div>
      </div>
    </div>""")


# ---------------------------------------------------------------- karar özeti
def decision_story(results: List[CityResult], trip: Trip) -> str:
    paras = "".join(f"<p>{escape(p)}</p>" for p in insights.decision_story(results, trip))
    top = results[0]
    cheapest = min(results, key=lambda r: r.cost.total)
    best_w = max(results, key=lambda r: r.weather_score.total)
    within = sum(1 for r in results if r.within_budget)
    rows = [
        ("Karşılaştırılan şehir", str(len(results))),
        ("Bütçeye uyan", f"{within} / {len(results)}"),
        ("En ekonomik", f"{cheapest.city.name_tr} · {fmt_money(cheapest.cost.total, trip.currency)}"),
        ("En iyi hava", f"{best_w.city.name_tr} · {_num(best_w.weather_score.total)} puan"),
        ("Seyahat", f"{trip.days} gün · {trip.nights} gece · {trip.travelers} kişi"),
        ("Fiyat seviyesi", f"{HOTEL_TIERS[trip.hotel_tier]} · {FOOD_TIERS[trip.food_tier]}"),
    ]
    side = "".join(f'<div class="bt-kv"><span>{escape(k)}</span><b>{escape(v)}</b></div>' for k, v in rows)
    return _compact(f"""
    <div class="bt-story">
      <div class="bt-story-main"><div class="bt-eyebrow" style="margin-bottom:12px">Karar özeti</div>{paras}</div>
      <div class="bt-story-side"><div class="bt-eyebrow">Bir bakışta</div>{side}</div>
    </div>""")


def weight_sensitivity(results: List[CityResult], trip: Trip, colors: Dict[str, str]) -> str:
    segs = insights.weight_segments(results)
    bars = []
    for start, end, city in segs:
        width = (end - start) // 5 + 1          # %0, %5, ... %100: 21 nokta; her nokta eşit pay
        bars.append(f'<div class="bt-sens-seg" style="flex:{width} 1 0; background:{colors[city.city.key]}" '
                    f'title="Maliyet %{start}–%{end}: {escape(city.city.name_tr)}">{escape(city.city.name_tr)}</div>')
    marker = round(trip.cost_weight * 100)
    slot = 100 / 21
    marker_left = (marker / 5) * slot + slot / 2
    text = insights.robustness_sentence(results, trip)
    return _compact(f"""
    <div class="bt-sens">
      <div class="bt-eyebrow">Maliyet ağırlığı ekseninde öneri</div>
      <div class="bt-sens-bar" role="img" aria-label="{escape(text)}">
        {''.join(bars)}
        <div class="bt-sens-marker" style="left:calc({marker_left:.2f}% - 1px)" title="Şu anki ayar"></div>
      </div>
      <div class="bt-sens-axis"><span>%0 · yalnızca hava</span><span>Şu an: maliyet %{marker}</span><span>%100 · yalnızca maliyet</span></div>
      <p>{escape(text)}</p>
    </div>""")


# ---------------------------------------------------------------- şehir kartları
def city_cards(results: List[CityResult], trip: Trip, colors: Dict[str, str]) -> str:
    cards = []
    for r in results:
        color = colors[r.city.key]
        c_part = trip.cost_weight * r.cost_score
        w_part = trip.weather_weight * r.weather_score.total
        remaining = trip.budget - r.cost.total
        is_top = r.rank == 1
        top_tag = '<span class="bt-pill bt-pill-info bt-tag-top">Öneri</span>' if is_top else ""
        note = r.warning or (", ".join(r.reasons[:2]).capitalize() + "." if r.reasons else "")
        cards.append(f"""
        <div class="bt-card{' is-top' if is_top else ''}" style="--city:{color}">
          <div class="bt-card-head">
            <div style="display:flex; gap:12px; align-items:center">
              <div class="bt-rank">{r.rank}</div>
              <div>
                <div class="bt-card-name">{escape(r.city.name_tr)}</div>
                <div class="bt-card-country">{escape(r.city.country_code)} · {escape(r.city.currency)}</div>
              </div>
            </div>
            <div class="bt-card-score"><b>{round(r.overall)}</b><span>genel puan</span></div>
          </div>
          <div class="bt-split" role="img" aria-label="Maliyetten {round(c_part)}, havadan {round(w_part)} puan">
            <div style="width:{c_part:.1f}%; background:{COST_PART}"></div>
            <div style="width:{w_part:.1f}%; background:{WEATHER_PART}"></div>
          </div>
          <div class="bt-split-legend">
            <span><span class="bt-dot" style="background:{COST_PART}"></span>Maliyet +{round(c_part)}</span>
            <span><span class="bt-dot" style="background:{WEATHER_PART}"></span>Hava +{round(w_part)}</span>
          </div>
          <div class="bt-metrics">
            <div><div class="bt-metric-label">Toplam maliyet</div>
                 <div class="bt-metric-value{'' if r.within_budget else ' warn'}">{fmt_money(r.cost.total, trip.currency)}</div></div>
            <div><div class="bt-metric-label">{'Bütçeden kalan' if remaining >= 0 else 'Bütçe aşımı'}</div>
                 <div class="bt-metric-value{'' if remaining >= 0 else ' warn'}">{fmt_money(abs(remaining), trip.currency)}</div></div>
            <div><div class="bt-metric-label">Gündüz sıcaklığı</div>
                 <div class="bt-metric-value">{_num(r.weather.avg_temp_max, 1)} °C</div></div>
            <div><div class="bt-metric-label">Yağış olasılığı</div>
                 <div class="bt-metric-value">%{_num(r.weather.avg_precip_probability)}</div></div>
          </div>
          <p class="bt-card-note">{escape(note)}</p>
          {_budget_pill(r.within_budget)}{top_tag}
        </div>""")
    return _compact(f'<div class="bt-grid">{"".join(cards)}</div>')


# ---------------------------------------------------------------- neden paneli
def _bar(label: str, weight_label: str, value: float | None, color: str) -> str:
    if value is None:
        shown, width = "veri yok, ağırlığı diğerlerine dağıtıldı", 0.0
    else:
        shown, width = f"{round(value)} / 100", max(value, 0)
    return f"""
    <div class="bt-bar-row">
      <div class="bt-bar-head">{escape(label)} <span>{escape(weight_label)} · {shown}</span></div>
      <div class="bt-bar"><div style="width:{width:.1f}%; background:{color}"></div></div>
    </div>"""


def _day_cards(r: CityResult, trip: Trip) -> str:
    cards = []
    for d in r.weather.days:
        in_range = d.temp_max is not None and trip.temp_min <= d.temp_max <= trip.temp_max
        cards.append(f"""
        <div class="bt-day">
          <div class="bt-day-date">{DAYS_TR[d.day.weekday()]} · {d.day.day} {MONTHS_TR[d.day.month - 1]}</div>
          <div class="bt-day-temp{' in' if in_range else ''}">{_num(d.temp_max)}°</div>
          <div class="bt-day-meta">Yağış %{_num(d.precip_probability)}<br>Rüzgâr {_num(d.wind_max)} km/s</div>
        </div>""")
    return f'<div class="bt-days">{"".join(cards)}</div>'


def why_panel(r: CityResult, trip: Trip) -> str:
    wc, ww = trip.cost_weight, trip.weather_weight
    ws = r.weather_score
    ccy = trip.currency
    items = r.cost.as_dict()
    biggest = max(items.values()) or 1
    cost_rows = "".join(f"""
      <div class="bt-cost-row">
        <span>{escape(name)}</span>
        <div class="bt-bar" style="margin:0"><div style="width:{100 * v / biggest:.1f}%; background:{COST_COLORS[name]}"></div></div>
        <span class="num">{fmt_money(v, ccy)}</span>
      </div>""" for name, v in items.items())

    callouts = ""
    if r.warning:
        callouts += f'<div class="bt-callout bt-callout-warn"><b>{escape(r.city.name_tr)} uyarısı:</b> {escape(r.warning)}</div>'
    data_notes = list(dict.fromkeys(r.weather.notes + ws.notes))
    if data_notes:
        callouts += ('<div class="bt-callout bt-callout-info"><b>Hava verisi hakkında:</b> '
                     + escape(" ".join(data_notes)) + "</div>")

    tier_note = f"{HOTEL_TIERS[trip.hotel_tier]} · {FOOD_TIERS[trip.food_tier]} · {trip.nights} gece · {trip.rooms} oda"
    return _compact(f"""
    <div class="bt-why">
      <div class="bt-formula">
        S<sub>overall</sub> = <em>{_num(wc, 2)}</em> × S<sub>c</sub> + <em>{_num(ww, 2)}</em> × S<sub>w</sub><br>
        &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;= {_num(wc, 2)} × {_num(r.cost_score, 1)} + {_num(ww, 2)} × {_num(ws.total, 1)}&nbsp;=&nbsp;<b>{_num(r.overall, 1)}</b>
      </div>
      <div class="bt-why-cols">
        <div>
          <div class="bt-eyebrow">Hava puanı · S<sub>w</sub> = {_num(ws.total, 1)}</div>
          {_bar("Sıcaklık (T)", "%50", ws.temperature, SAPPHIRE)}
          {_bar("Yağış (R)", "%30", ws.rain, EMERALD)}
          {_bar("Rüzgâr (W)", "%20", ws.wind, GOLD)}
          <div class="bt-why-text">{escape(insights.weather_story(r, trip))}</div>
          <div class="bt-eyebrow" style="margin-top:24px">Maliyet puanı · S<sub>c</sub> = {_num(r.cost_score, 1)}</div>
          <div class="bt-why-text">Adaylar arasında en ekonomik şehir 100, en pahalı şehir 0 puan alır; diğerleri
            aradaki konumlarına göre puanlanır (min-max normalizasyonu).</div>
        </div>
        <div>
          <div class="bt-eyebrow">Maliyet kalemleri</div>
          <div style="font-size:0.8rem; color:#6A665E; margin-top:6px">{escape(tier_note)}</div>
          {cost_rows}
          <div class="bt-total"><span>Toplam</span>
            <span style="color:{OK_FG if r.within_budget else WARN_FG}">{fmt_money(r.cost.total, ccy)} / {fmt_money(trip.budget, ccy)}</span>
          </div>
          <div class="bt-why-text">{escape(insights.budget_story(r, trip))}</div>
        </div>
      </div>
      <div class="bt-eyebrow" style="margin-top:26px">Gün gün hava</div>
      {_day_cards(r, trip)}
      {callouts}
    </div>""")


# ---------------------------------------------------------------- karşılama ekranı
def welcome() -> str:
    steps = [
        ("01", "Adayları seç", "108 Avrupa şehri arasından en fazla altı aday seç. Tarih, kişi sayısı ve toplam bütçeni gir."),
        ("02", "Tercihini söyle", "Konaklama ve yemek seviyesini, ideal gündüz sıcaklığını ve maliyet–hava dengesini ayarla."),
        ("03", "Veriler toplanır", "Her şehir için konum, gün gün hava ve döviz kuru paralel olarak çekilir."),
        ("04", "Öneri ve gerekçe", "Şehirler tek puanda sıralanır; her puanın nereden geldiği sayılarla gösterilir."),
    ]
    step_html = "".join(f'<div class="bt-step"><div class="bt-step-n">{n}</div><b>{t}</b><span>{d}</span></div>'
                        for n, t, d in steps)
    return _compact(f"""
    <div class="bt-welcome">
      <div class="bt-cta"><div><b>Hazır olduğunda soldaki panelden “Karşılaştır”a bas.</b><br>
        <span>İnternet yoksa ya da sunum yapıyorsan Demo modunu aç: sabit örnek verilerle çalışır.</span></div>
        <span class="bt-pill bt-pill-gold">Ortalama 2–3 saniye</span></div>
      <div class="bt-steps">{step_html}</div>
      <div class="bt-explain">
        <div class="bt-explain-card">
          <div class="bt-eyebrow">Maliyet nasıl hesaplanır?</div>
          <h4>Altı kalem, tek toplam</h4>
          <p>Toplam tahmini maliyet; ulaşım, konaklama, yemek, şehir içi ulaşım, aktiviteler ve beklenmeyen
             harcamalar için ek paydan oluşur. Yerel fiyatlar güncel kurla bütçe para birimine çevrilir.</p>
          <ul><li>Bilet fiyatını sen girersin</li><li>Günlük harcamalar ekibin fiyat tablosundan gelir</li>
              <li>Ek pay varsayılan olarak %10'dur</li></ul>
        </div>
        <div class="bt-explain-card">
          <div class="bt-eyebrow">Hava nasıl puanlanır?</div>
          <h4>Sıcaklık, yağış, rüzgâr</h4>
          <p>Her gün için sıcaklığın ideal aralığına yakınlığı (%50), yağış olasılığı (%30) ve rüzgâr (%20)
             puanlanır, sonra günlerin ortalaması alınır.</p>
          <ul><li>16 güne kadar gerçek tahmin kullanılır</li><li>Daha ileri tarihlerde son 3 yılın ortalaması</li>
              <li>Eksik veri 0 sayılmaz; açıkça belirtilir</li></ul>
        </div>
      </div>
    </div>""")


def footer() -> str:
    return _compact("""
    <div class="bt-footer">
      <div><b>BudgetTrail</b> · COMP303 dönem projesi</div>
      <div>Veri: Open-Meteo (konum, tahmin, arşiv) · Frankfurter (döviz) · ekip fiyat tablosu.
           Tahminler bilgi amaçlıdır; rezervasyondan önce fiyatları kontrol edin.</div>
    </div>""")


def notice(text: str, kind: str = "info") -> str:
    return f'<div class="bt-callout bt-callout-{kind}">{escape(text)}</div>'
