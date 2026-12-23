"""BudgetTrail — Streamlit arayüzü.

Çalıştırma:  streamlit run app.py

Akış: kenar çubuğundaki girdiler → "Karşılaştır" → şehir verileri paralel
çekilir ve oturumda saklanır. Ağırlık, bütçe, sıcaklık aralığı gibi
ayarlar değiştiğinde veri YENİDEN ÇEKİLMEZ; yalnızca puanlama tekrar
çalışır, böylece sıralama anında güncellenir.
"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

import charts
import database
import ui_components as ui
from cost_service import FOOD_TIERS, HOTEL_TIERS, CostService
from exchange_service import ExchangeService
from models import Trip
from theme import CITY_COLORS, CSS, MAX_CITIES
from trip_planner import TripPlanner
from budgettrail.services.location_service import LocationService
from budgettrail.services.weather_service import MAX_TRIP_DAYS, WeatherService

LOCATION_CACHE = Path(__file__).parent / "data" / "locations_cache.json"

st.set_page_config(page_title="BudgetTrail", layout="wide", initial_sidebar_state="expanded")
st.markdown(CSS, unsafe_allow_html=True)


def html(fragment: str) -> None:
    st.markdown(fragment, unsafe_allow_html=True)


def _r1(x):
    """Tabloda eksik bileşen (None) boş kalır."""
    return None if x is None else round(x, 1)


# ---------- Servisler (oturumlar arası paylaşılır) ----------
@st.cache_resource(ttl=3600, show_spinner=False)
def get_services(offline: bool):
    exchange = ExchangeService(offline=offline)
    costs = CostService(exchange)
    planner = TripPlanner(LocationService(cache_path=LOCATION_CACHE), WeatherService(),
                          costs, exchange, offline=offline)
    return exchange, costs, planner


# ---------- Kenar çubuğu: girdiler ----------
with st.sidebar:
    html(ui.sidebar_brand())
    offline = st.toggle("Demo modu (internet gerektirmez)", value=False,
                        help="Sunumda API'lere güvenmek istemediğinizde sabit örnek hava ve kur verisi kullanır.")
    exchange, costs, planner = get_services(offline)
    all_cities = {c.name_tr: c for c in costs.cities()}

    html(ui.sidebar_section("Seyahat"))
    city_names = st.multiselect("Aday şehirler", list(all_cities), default=["Prag", "Roma", "Budapeşte"],
                                max_selections=MAX_CITIES, placeholder="Şehir seç…")
    today = date.today()
    dates = st.date_input("Tarihler", value=(today + timedelta(days=7), today + timedelta(days=11)),
                          min_value=today, format="DD.MM.YYYY")
    c1, c2 = st.columns([1, 1])
    travelers = c1.number_input("Kişi", min_value=1, max_value=10, value=2, step=1)
    currency = c2.selectbox("Para birimi", ["EUR", "TRY", "USD"], index=0)
    budget = st.number_input(f"Toplam bütçe ({currency})", min_value=0.0, step=50.0,
                             value=float(round(exchange.convert(1500, "EUR", currency), -1)))

    html(ui.sidebar_section("Tercihler"))
    # "Orta" seviye = ekibin fiyat tablosundaki değerin kendisi; diğerleri katsayıyla türetilir.
    hotel_tier = st.selectbox("Konaklama", list(HOTEL_TIERS), index=1, format_func=HOTEL_TIERS.get)
    food_tier = st.selectbox("Yemek", list(FOOD_TIERS), index=1, format_func=FOOD_TIERS.get)
    temp_range = st.slider("İdeal gündüz sıcaklığı (°C)", -5, 40, (18, 25))

    html(ui.sidebar_section("Karar ağırlığı"))
    cost_pct = st.slider("Neye daha çok önem veriyorsun?", 0, 100, 60, step=5, format="Maliyet %d%%",
                         help="Toplam her zaman %100'dür: maliyet artınca hava ağırlığı azalır.")
    st.caption(f"Maliyet %{cost_pct} · Hava %{100 - cost_pct}")

    defaults = {n: costs.default_transport(all_cities[n].key, currency) for n in city_names}
    needs_ticket = [n for n, v in defaults.items() if v is None]
    with st.expander("Bilet fiyatları ve ek pay", expanded=bool(needs_ticket)):
        st.caption(f"Kişi başı gidiş-dönüş bilet ({currency}). Dolu gelenler İstanbul çıkışlı kaba tahmindir; "
                   "boş (0) olanlar için kendi bulduğun fiyatı yaz.")
        tickets = {}
        for name in city_names:
            city = all_cities[name]
            tickets[city.key] = st.number_input(
                name, min_value=0.0, step=10.0, key=f"ticket_{city.key}_{currency}_{offline}",
                value=float(defaults[name] or 0.0))
        buffer_pct = st.slider("Beklenmeyen harcama payı", 0, 30, 10, format="%d%%")

    compare = st.button("Karşılaştır", type="primary", width="stretch")


# ---------- Girdi doğrulama ----------
def build_trip() -> Trip | None:
    if len(city_names) < 2:
        return None
    if not isinstance(dates, (tuple, list)) or len(dates) != 2:
        return None
    start, end = dates
    if (end - start).days + 1 > MAX_TRIP_DAYS:
        return None
    return Trip(
        cities=[all_cities[n] for n in city_names], start_date=start, end_date=end,
        travelers=int(travelers), budget=float(budget), currency=currency,
        hotel_tier=hotel_tier, food_tier=food_tier,
        temp_min=float(temp_range[0]), temp_max=float(temp_range[1]),
        cost_weight=cost_pct / 100, buffer_rate=buffer_pct / 100, transport_per_person=tickets,
    )


trip = build_trip()
fetch_key = (tuple(city_names), tuple(dates) if isinstance(dates, (tuple, list)) else dates, offline)

if compare:
    if trip is None:
        st.session_state.pop("fetched", None)
        st.session_state["input_error"] = (f"En az 2 şehir ve bir başlangıç–bitiş tarihi seçmelisin "
                                           f"(seyahat en fazla {MAX_TRIP_DAYS} gün).")
    else:
        st.session_state.pop("input_error", None)
        with st.spinner(f"{len(trip.cities)} şehir için hava ve kur verileri paralel çekiliyor…"):
            reports, errors = planner.fetch_all(trip, parallel=True)
        st.session_state["fetched"] = {"key": fetch_key, "reports": reports, "errors": errors}

fetched = st.session_state.get("fetched")

# ---------- Ana alan ----------
html(ui.header(trip))
tab_results, tab_history, tab_method = st.tabs(["Sonuçlar", "Geçmiş", "Yöntem"])

with tab_results:
    if st.session_state.get("input_error"):
        html(ui.notice(st.session_state["input_error"], "warn"))

    if not fetched or trip is None:
        html(ui.welcome())
    else:
        if fetched["key"] != fetch_key:
            html(ui.notice("Şehirleri, tarihleri veya modu değiştirdin. Güncel veri için tekrar "
                           "“Karşılaştır”a bas. Aşağıdaki sonuçlar önceki veriyle hesaplandı.", "info"))
        # Puanlama her çalıştırmada yeniden yapılır; veri oturumda hazır.
        results, unscored = planner.score(trip, fetched["reports"])
        colors = {c.key: CITY_COLORS[i] for i, c in enumerate(trip.cities)}

        for city_name, message in {**fetched["errors"], **unscored}.items():
            html(ui.notice(f"{city_name} sıralamaya alınmadı: {message} "
                           "İnternet bağlantını kontrol et ya da Demo modunu aç.", "warn"))
        if exchange.using_fallback and not offline:
            html(ui.notice("Döviz servisine ulaşılamadı; yaklaşık sabit kurlar kullanıldı.", "warn"))
        elif not offline:
            approx = [c.name_tr for c in trip.cities if exchange.is_approx(c.currency)]
            if approx:
                html(ui.notice(f"{', '.join(approx)} için canlı kur bulunamadı; yaklaşık sabit kur kullanıldı. "
                               "Bu şehirlerin maliyeti tahminidir.", "info"))
        no_ticket = [c.name_tr for c in trip.cities if not trip.transport_per_person.get(c.key)]
        if no_ticket:
            html(ui.notice(f"{', '.join(no_ticket)} için bilet fiyatı girilmedi; bu şehirlerin maliyeti bilet hariç "
                           "hesaplandı ve olduğundan ucuz görünür. Soldaki “Bilet fiyatları” bölümünden ekle.", "warn"))
        if any(rep.source == "climate" for rep in fetched["reports"].values()):
            html(ui.notice("Seçtiğin tarihlerin bir kısmı 16 günlük tahmin penceresinin dışında. Bu günler için "
                           "hava puanı tahmine değil, son 3 yılın aynı günlerindeki iklim ortalamasına dayanıyor.",
                           "info"))

        if not results:
            html(ui.notice("Hiçbir şehir için veri alınamadı. Demo modunu açıp tekrar deneyebilirsin.", "warn"))
        else:
            top = results[0]
            any_within = any(r.within_budget for r in results)
            html(ui.recommendation_hero(top, trip, colors[top.city.key], any_within))

            html(ui.decision_story(results, trip))

            html(ui.section_title("Sıralama", "Bütçeye uyan şehirler önce gelir, kendi aralarında genel puana göre "
                                  "dizilir. Renkli çubuk, genel puanın ne kadarının maliyetten ne kadarının "
                                  "havadan geldiğini gösterir.", eyebrow="Adaylar"))
            html(ui.city_cards(results, trip, colors))

            html(ui.section_title("Tercihin sonucu ne kadar etkiliyor?",
                                  "Soldaki ağırlık ayarını %0'dan %100'e kaydırsan önerinin nasıl değişeceği. "
                                  "Siyah çizgi şu anki ayarın.", eyebrow="Duyarlılık"))
            html(ui.weight_sensitivity(results, trip, colors))

            html(ui.section_title("Neden bu sıra?", "Bir şehir seç: puan formülü, hava ve maliyet kırılımı, "
                                  "gün gün hava ve veri notları.", eyebrow="Şeffaf puanlama"))
            chosen = st.radio("Şehir", [r.city.name_tr for r in results], horizontal=True,
                              label_visibility="collapsed")
            html(ui.why_panel(next(r for r in results if r.city.name_tr == chosen), trip))

            html(ui.section_title("Grafiklerle karşılaştırma", "Çubuk ve çizgilerin üzerine gelince tam değerleri görürsün.",
                                  eyebrow="Görsel analiz"))
            g1, g2, g3 = st.tabs(["Maliyet", "Hava", "Puan bileşenleri"])
            chart_cfg = {"displayModeBar": False}
            with g1:
                st.plotly_chart(charts.cost_breakdown(results, trip), width="stretch", config=chart_cfg)
            with g2:
                a, b = st.columns(2)
                a.plotly_chart(charts.temperature_chart(results, trip, colors), width="stretch", config=chart_cfg)
                b.plotly_chart(charts.rain_chart(results, colors), width="stretch", config=chart_cfg)
            with g3:
                st.plotly_chart(charts.score_chart(results, trip), width="stretch", config=chart_cfg)

            html(ui.section_title("Kaydet ve dışa aktar", "Tüm puanlar ve maliyet kalemleri tablo hâlinde. "
                                  "CSV olarak indirebilir ya da karşılaştırmayı geçmişe kaydedebilirsin.",
                                  eyebrow="Veri"))
            table = pd.DataFrame([{
                "Sıra": r.rank, "Şehir": r.city.name_tr, "Genel puan": round(r.overall, 1),
                "Maliyet puanı (S_c)": round(r.cost_score, 1), "Hava puanı (S_w)": round(r.weather_score.total, 1),
                "Sıcaklık (T)": _r1(r.weather_score.temperature), "Yağış (R)": _r1(r.weather_score.rain),
                "Rüzgâr (W)": _r1(r.weather_score.wind),
                **{f"{k} ({trip.currency})": round(v, 2) for k, v in r.cost.as_dict().items()},
                f"Toplam ({trip.currency})": round(r.cost.total, 2),
                "Bütçe içinde": "Evet" if r.within_budget else "Hayır",
                "Hava kaynağı": r.weather.source,
            } for r in results])
            st.dataframe(table, hide_index=True, width="stretch")
            s1, s2, _ = st.columns([1, 1, 2])
            s1.download_button("CSV indir", table.to_csv(index=False).encode("utf-8-sig"),
                               file_name="budgettrail_sonuclar.csv", mime="text/csv", width="stretch")
            if s2.button("Karşılaştırmayı kaydet", width="stretch"):
                trip_id = database.save_comparison(trip, results)
                st.toast(f"Kaydedildi (No {trip_id}). Geçmiş sekmesinden görebilirsin.")

with tab_history:
    df = database.history()
    if df.empty:
        html(ui.notice("Henüz kaydedilmiş karşılaştırma yok. Sonuçlar sekmesindeki "
                       "“Karşılaştırmayı kaydet” düğmesini kullan.", "info"))
    else:
        st.dataframe(df, hide_index=True, width="stretch")
        d1, d2, _ = st.columns([1, 1, 2])
        to_delete = d1.selectbox("Silinecek kayıt", df["No"].tolist(), label_visibility="collapsed")
        if d2.button("Kaydı sil", width="stretch"):
            database.delete_trip(int(to_delete))
            st.rerun()

with tab_method:
    html(ui.section_title("Öneri nasıl üretiliyor?", "BudgetTrail kara kutu değildir: her puan aşağıdaki formüllerle "
                          "hesaplanır ve sonuç ekranında adım adım gösterilir.", eyebrow="Yöntem"))
    m1, m2 = st.columns(2, gap="large")
    with m1:
        st.markdown(r"""
#### 1 · Toplam maliyet
$C_{\text{toplam}} = C_{\text{ulaşım}} + C_{\text{konaklama}} + C_{\text{yemek}} + C_{\text{şehir içi}} + C_{\text{aktivite}} + C_{\text{ek pay}}$

Bilet fiyatını kullanıcı girer; günlük harcamalar ekibin fiyat tablosundan (108 şehir) gelir ve güncel kurla
bütçe para birimine çevrilir. Tablodaki fiyatlar **orta seviye** kabul edilir; ekonomik otel ×0,65, konforlu otel
×1,6, uygun restoran ×0,70, iyi restoran ×1,7 ile türetilir. Odada en fazla iki kişi kalır, ek pay varsayılan %10'dur.

#### 2 · Göreli maliyet puanı
$S_c = 100 \cdot \dfrac{C_{max} - C_i}{C_{max} - C_{min}}$

Adaylar arasında en ucuz şehir 100, en pahalı şehir 0 alır. Bütün maliyetler eşitse herkes 100 alır.
**Bütçe ayrı bir kuraldır:** bütçeyi aşan şehirler puanı ne olursa olsun bütçeye uyanların arkasına dizilir.
""")
    with m2:
        st.markdown(r"""
#### 3 · Hava puanı
$S_w = 0{,}50\,T + 0{,}30\,R + 0{,}20\,W$ — her gün için hesaplanır, sonra ortalaması alınır.

- **T (sıcaklık):** gündüz en yüksek sıcaklık ideal aralıktaysa 100; aralıktan uzaklaştıkça azalır, 10 °C uzakta 0.
- **R (yağış):** 100 − yağış olasılığı. Olasılık yoksa yağış miktarından hesaplanır.
- **W (rüzgâr):** 20 km/s'ye kadar 100, 50 km/s ve üstü 0.

Bir bileşenin verisi yoksa ağırlığı diğerlerine dağıtılır. Günlerin yarısından azında veri varsa hava puanı
hesaplanmaz ve şehir sıralamaya alınmaz; **eksik veri asla 0 sayılmaz.**

#### 4 · Genel puan
$S_{\text{genel}} = w_c \cdot S_c + w_h \cdot S_w,\quad w_c + w_h = 1$

Ağırlığı kullanıcı belirler. "Duyarlılık" bölümü, ağırlık değişirse önerinin değişip değişmeyeceğini gösterir.
""")
    html(ui.section_title("Veri kaynakları ve sınırlar", eyebrow="Şeffaflık"))
    st.markdown("""
- **Open-Meteo Geocoding:** şehir → koordinat; aynı adlı şehirler ülke koduyla ayrılır.
- **Open-Meteo Forecast:** önümüzdeki 16 gün için günlük tahmin.
- **Open-Meteo Archive:** 16 günden uzak tarihler için son 3 yılın aynı günlerinin ortalaması (tahmin değil, iklim beklentisi).
- **Frankfurter:** döviz kurları (önce çoklu merkez bankası v2, olmazsa ECB v1). Canlı kuru olmayan para birimlerinde yaklaşık sabit kur kullanılır ve ekranda belirtilir.
- **Sınırlar:** Fiyat tablosu ortalama değerlerdir; mevsim, etkinlik ve rezervasyon zamanına göre gerçek fiyatlar değişir. Uçuş fiyatı gerçek zamanlı çekilmez.
""")

html(ui.footer())
