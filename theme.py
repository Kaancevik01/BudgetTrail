"""Görsel kimlik: renkler, yazı tipleri ve sayfa CSS'i.

Premium seyahat dili: fildişi zemin, gece mavisi-siyah yüzeyler, şampanya
altını vurgu, başlıklarda serif (Fraunces), metinde Manrope, etiketlerde mono.

Şehir renkleri sabit sırayla atanır ve bir şehir tüm kartlarda ve grafiklerde
aynı rengi taşır. Sıra renk körlüğü simülasyonuyla (döteranopi, protanopi,
tritanopi) kontrol edildi: ilk dört renk her koşulda belirgin biçimde ayrışır.
Renk hiçbir yerde tek başına bilgi taşımaz; şehir adları her zaman yazılıdır.
"""
from fonts_css import FONT_FACES   # yerel yazı tipleri (internet gerekmez)

# --- Yüzeyler ve metin ---
IVORY = "#F5F1E8"        # sayfa zemini
SURFACE = "#FFFDF8"      # kartlar
SURFACE_2 = "#F0EADD"    # ikincil yüzey
LINE = "#E4DCCB"
INK = "#16171C"
INK_2 = "#45444B"
INK_3 = "#6A665E"

NIGHT = "#0F1115"        # öneri kartı, kenar çubuğu
NIGHT_2 = "#171A21"
NIGHT_3 = "#252A35"
ON_NIGHT = "#F3EEE4"
ON_NIGHT_2 = "#A9A49A"

GOLD = "#7F6027"         # fildişi üzerinde altın (metin; 4.5:1 kontrastı geçer)
GOLD_LIGHT = "#D9B46A"   # gece üzerinde altın

SAPPHIRE = "#1F4E8C"
EMERALD = "#2E9483"

OK_BG, OK_FG = "#E2EFE6", "#1D6A44"
WARN_BG, WARN_FG = "#F6E7CF", "#87500F"
INFO_BG, INFO_FG = "#E6ECF4", "#1F3F6B"

# Puan bileşenleri (maliyet katkısı / hava katkısı)
COST_PART = SAPPHIRE
WEATHER_PART = EMERALD

# Şehir sırası: safir, altın, bordo, zümrüt, ametist, zeytin
CITY_COLORS = ["#1F4E8C", "#E0A548", "#A8324F", "#2E9483", "#6A4BA8", "#93A04A"]
MAX_CITIES = len(CITY_COLORS)

COST_COLORS = {
    "Ulaşım": "#1F4E8C", "Konaklama": "#E0A548", "Yemek": "#A8324F",
    "Şehir içi": "#2E9483", "Aktivite": "#6A4BA8", "Ek pay": "#B8AF9C",
}

FONT_DISPLAY = "'Fraunces', 'Georgia', serif"
FONT_SANS = "'Manrope', system-ui, -apple-system, 'Segoe UI', sans-serif"
FONT_MONO = "'JetBrains Mono', ui-monospace, 'SFMono-Regular', monospace"

# Geriye dönük uyumluluk (charts.py vb.)
BLUE, TEAL, AMBER = SAPPHIRE, EMERALD, GOLD

CSS = f"""
<style>
{FONT_FACES}

html, body, .stApp, .stMarkdown, button, input, select, textarea {{ font-family: {FONT_SANS}; }}
.stApp {{ background: {IVORY}; color: {INK}; }}
.block-container {{ padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1240px; }}
[data-testid="stHeader"] {{ background: transparent; }}

/* --- Kenar çubuğu --- */
[data-testid="stSidebar"] {{ background: {NIGHT}; border-right: 1px solid {NIGHT_3}; }}
[data-testid="stSidebar"] * {{ color: {ON_NIGHT}; }}
[data-testid="stSidebar"] label p {{ font-weight: 600; font-size: 0.84rem; color: {ON_NIGHT_2}; }}
[data-testid="stSidebar"] input, [data-testid="stSidebar"] [data-baseweb="select"] > div,
[data-testid="stSidebar"] [data-baseweb="input"] > div {{
  background: {NIGHT_2} !important; border-color: {NIGHT_3} !important; color: {ON_NIGHT} !important;
  -webkit-text-fill-color: {ON_NIGHT} !important;
}}
[data-testid="stSidebar"] [data-testid="stDateInput"] div:not([data-testid="stWidgetLabel"]):not([data-testid="stWidgetLabel"] *),
[data-testid="stSidebar"] [data-testid="stMultiSelect"] div:not([data-testid="stWidgetLabel"]):not([data-testid="stWidgetLabel"] *):not([data-baseweb="tag"] *),
[data-testid="stSidebar"] [data-testid="stSelectbox"] div:not([data-testid="stWidgetLabel"]):not([data-testid="stWidgetLabel"] *),
[data-testid="stSidebar"] [data-testid="stNumberInput"] [data-baseweb="input"],
[data-testid="stSidebar"] [data-testid="stNumberInput"] [data-baseweb="input"] div,
[data-testid="stSidebar"] [data-testid="stNumberInput"] button {{ background-color: {NIGHT_2} !important; border-color: {NIGHT_3} !important; }}
[data-testid="stSidebar"] [data-testid="stDateInput"] input {{ color:{ON_NIGHT} !important; -webkit-text-fill-color:{ON_NIGHT} !important; }}
[data-testid="stSidebar"] span[data-baseweb="tag"] {{ background-color: rgba(217,180,106,0.14) !important;
  border: 1px solid rgba(217,180,106,0.45) !important; border-radius: 999px !important; }}
[data-testid="stSidebar"] span[data-baseweb="tag"] * {{ color: {GOLD_LIGHT} !important; background: transparent !important; }}
[data-testid="stSidebar"] [data-testid="stExpander"] details {{ border-color: {NIGHT_3} !important; background: {NIGHT_2}; }}
[data-testid="stSidebar"] .stButton > button {{
  min-height: 50px; border: 0; border-radius: 999px; background: {GOLD_LIGHT}; color: {NIGHT};
  font-weight: 800; font-size: 1rem; letter-spacing: 0.02em; box-shadow: 0 6px 20px rgba(217,180,106,0.25);
}}
[data-testid="stSidebar"] .stButton > button:hover {{ background: #E7C784; color: {NIGHT}; }}
[data-testid="stSidebar"] .stButton > button p {{ color: {NIGHT} !important; }}
.bt-side-brand {{ display:flex; align-items:center; gap:12px; margin: 6px 0 4px; }}
.bt-side-logo {{ width:38px; height:38px; border-radius:50%; border:1.5px solid {GOLD_LIGHT}; color:{GOLD_LIGHT} !important;
  display:flex; align-items:center; justify-content:center; font-family:{FONT_DISPLAY}; font-weight:600; font-size:19px; }}
.bt-side-name {{ font-family:{FONT_DISPLAY}; font-weight:600; font-size:1.3rem; color:{ON_NIGHT} !important; letter-spacing:-0.01em; }}
.bt-side-tag {{ font-size:0.78rem; color:{ON_NIGHT_2} !important; margin: 0 0 14px 50px; }}
.bt-side-section {{ font-family:{FONT_MONO}; font-size:0.66rem; letter-spacing:0.16em; color:{GOLD_LIGHT} !important;
  margin: 20px 0 8px; text-transform: uppercase; display:flex; align-items:center; gap:10px; }}
.bt-side-section::after {{ content:""; flex:1; height:1px; background:{NIGHT_3}; }}

/* --- Ortak --- */
.bt-eyebrow {{ font-family:{FONT_MONO}; font-size:0.7rem; font-weight:600; letter-spacing:0.16em; text-transform:uppercase; color:{GOLD}; }}
.bt-serif {{ font-family:{FONT_DISPLAY}; letter-spacing:-0.015em; }}
.bt-pill {{ display:inline-flex; align-items:center; gap:6px; padding:6px 12px; border-radius:999px;
  font-size:0.78rem; font-weight:700; line-height:1; white-space:nowrap; }}
.bt-pill-ok {{ background:{OK_BG}; color:{OK_FG}; }}
.bt-pill-warn {{ background:{WARN_BG}; color:{WARN_FG}; }}
.bt-pill-dark {{ background:rgba(243,238,228,0.08); color:{ON_NIGHT}; border:1px solid rgba(243,238,228,0.14); }}
.bt-pill-gold {{ background:rgba(217,180,106,0.12); color:{GOLD_LIGHT}; border:1px solid rgba(217,180,106,0.35); }}
.bt-pill-info {{ background:{INFO_BG}; color:{INFO_FG}; }}
.bt-section-title {{ margin: 44px 0 16px; }}
.bt-section-h {{ font-family:{FONT_DISPLAY}; font-size:1.75rem; font-weight:600; color:{INK}; letter-spacing:-0.02em; line-height:1.2; }}
.bt-section-sub {{ color:{INK_3}; font-size:0.95rem; margin-top:6px; max-width:720px; line-height:1.55; }}
.bt-section-title .bt-eyebrow {{ margin-bottom:8px; }}

/* --- Üst bant --- */
.bt-header {{ background:{NIGHT}; border-radius:24px; padding:34px 38px; color:{ON_NIGHT};
  display:grid; grid-template-columns:minmax(0,1.4fr) minmax(0,1fr); gap:28px; position:relative; overflow:hidden;
  border:1px solid {NIGHT_3}; }}
.bt-header::before {{ content:""; position:absolute; right:-120px; top:-140px; width:420px; height:420px; border-radius:50%;
  border:1px solid rgba(217,180,106,0.25); }}
.bt-header::after {{ content:""; position:absolute; right:-40px; top:-60px; width:260px; height:260px; border-radius:50%;
  border:1px solid rgba(217,180,106,0.18); }}
.bt-header > * {{ position:relative; z-index:1; }}
.bt-header h1 {{ font-family:{FONT_DISPLAY}; color:{ON_NIGHT}; margin:10px 0 10px; font-size:2.6rem; font-weight:600;
  letter-spacing:-0.02em; line-height:1.08; padding:0; }}
.bt-header h1 em {{ font-style:italic; color:{GOLD_LIGHT}; font-weight:500; }}
.bt-header p {{ margin:0; color:{ON_NIGHT_2}; font-size:1rem; line-height:1.6; max-width:540px; }}
.bt-chips {{ display:flex; flex-wrap:wrap; gap:8px; align-content:flex-end; justify-content:flex-end; }}

/* --- Öneri kartı --- */
.bt-hero {{ margin-top:22px; background:{NIGHT}; border-radius:28px; padding:36px; color:{ON_NIGHT};
  display:grid; grid-template-columns: minmax(0,1fr) auto; gap:30px; position:relative; overflow:hidden;
  border:1px solid {NIGHT_3}; box-shadow: 0 30px 60px -30px rgba(15,17,21,0.55); }}
.bt-hero::before {{ content:""; position:absolute; inset:0;
  background: radial-gradient(520px 260px at 0% 0%, var(--city) 0%, transparent 72%); opacity:0.28; }}
.bt-hero::after {{ content:""; position:absolute; left:36px; right:36px; top:0; height:1px;
  background: linear-gradient(90deg, transparent, {GOLD_LIGHT}, transparent); opacity:0.7; }}
.bt-hero > * {{ position:relative; }}
.bt-hero-city {{ font-family:{FONT_DISPLAY}; font-size:4rem; line-height:1; font-weight:600; letter-spacing:-0.03em;
  margin:12px 0 14px; color:#FFFFFF; }}
.bt-hero-text {{ font-size:1.08rem; line-height:1.6; color:#D9D4CA; max-width:640px; }}
.bt-hero-badges {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:18px; }}
.bt-ring {{ width:176px; height:176px; border-radius:50%; display:flex; align-items:center; justify-content:center;
  background: conic-gradient({GOLD_LIGHT} calc(var(--score) * 1%), rgba(243,238,228,0.08) 0); }}
.bt-ring-inner {{ width:150px; height:150px; border-radius:50%; background:{NIGHT}; display:flex; flex-direction:column;
  align-items:center; justify-content:center; }}
.bt-ring-num {{ font-family:{FONT_DISPLAY}; font-size:3.4rem; font-weight:600; line-height:1; color:#FFFFFF; }}
.bt-ring-sub {{ font-family:{FONT_MONO}; font-size:0.66rem; color:{ON_NIGHT_2}; margin-top:8px; letter-spacing:0.14em; }}
.bt-hero-stats {{ grid-column: 1 / -1; display:grid; grid-template-columns: repeat(3, minmax(0,1fr)); gap:1px;
  background: {NIGHT_3}; border-radius:18px; overflow:hidden; border:1px solid {NIGHT_3}; }}
.bt-stat {{ background:{NIGHT_2}; padding:18px 20px; }}
.bt-stat-label {{ font-family:{FONT_MONO}; font-size:0.64rem; letter-spacing:0.14em; color:{ON_NIGHT_2}; text-transform:uppercase; }}
.bt-stat-value {{ font-family:{FONT_DISPLAY}; font-size:1.8rem; font-weight:600; margin-top:6px; color:#FFFFFF; }}
.bt-stat-note {{ font-size:0.8rem; color:{ON_NIGHT_2}; margin-top:4px; }}
.bt-meter {{ height:4px; border-radius:2px; background:rgba(243,238,228,0.1); margin-top:12px; overflow:hidden; }}
.bt-meter > div {{ height:4px; border-radius:2px; }}

/* --- Karar özeti --- */
.bt-story {{ display:grid; grid-template-columns: minmax(0,1.5fr) minmax(0,1fr); gap:18px; margin-top:18px; }}
.bt-story-main {{ background:{SURFACE}; border:1px solid {LINE}; border-radius:22px; padding:28px 30px; }}
.bt-story-main p {{ font-size:1.02rem; line-height:1.75; color:{INK_2}; margin:0 0 10px; }}
.bt-story-main p:first-of-type {{ font-family:{FONT_DISPLAY}; font-size:1.35rem; line-height:1.4; color:{INK}; font-weight:500; }}
.bt-story-side {{ background:{SURFACE_2}; border-radius:22px; padding:24px 26px; display:flex; flex-direction:column; gap:14px; }}
.bt-kv {{ display:flex; justify-content:space-between; gap:12px; font-size:0.9rem; padding-bottom:10px; border-bottom:1px solid {LINE}; }}
.bt-kv:last-child {{ border-bottom:0; padding-bottom:0; }}
.bt-kv span {{ color:{INK_3}; }}
.bt-kv b {{ color:{INK}; text-align:right; }}

/* --- Ağırlık duyarlılığı --- */
.bt-sens {{ background:{SURFACE}; border:1px solid {LINE}; border-radius:22px; padding:24px 28px; }}
.bt-sens-bar {{ position:relative; display:flex; height:44px; border-radius:12px; overflow:hidden; gap:2px; margin:16px 0 8px; }}
.bt-sens-seg {{ display:flex; align-items:center; justify-content:center; color:#FFFFFF; font-weight:700; font-size:0.85rem;
  white-space:nowrap; overflow:hidden; text-overflow:ellipsis; padding:0 8px; }}
.bt-sens-marker {{ position:absolute; top:-6px; bottom:-6px; width:3px; background:{INK}; border-radius:2px; }}
.bt-sens-axis {{ display:flex; justify-content:space-between; font-family:{FONT_MONO}; font-size:0.7rem; color:{INK_3}; }}
.bt-sens p {{ margin:12px 0 0; color:{INK_2}; line-height:1.6; }}

/* --- Şehir kartları --- */
.bt-grid {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); gap:18px; }}
.bt-card {{ background:{SURFACE}; border:1px solid {LINE}; border-radius:22px; padding:22px 22px 20px;
  box-shadow: 0 1px 2px rgba(22,23,28,0.04), 0 16px 32px -20px rgba(22,23,28,0.18); position:relative; overflow:hidden; }}
.bt-card::before {{ content:""; position:absolute; left:0; right:0; top:0; height:4px; background:var(--city); }}
.bt-card.is-top {{ box-shadow: 0 0 0 2px var(--city), 0 24px 40px -24px rgba(22,23,28,0.35); border-color:transparent; }}
.bt-card-head {{ display:flex; justify-content:space-between; align-items:flex-start; gap:10px; margin-top:4px; }}
.bt-rank {{ width:36px; height:36px; border-radius:50%; border:1.5px solid var(--city); color:var(--city); font-weight:800;
  display:flex; align-items:center; justify-content:center; font-size:0.95rem; flex:none; font-family:{FONT_DISPLAY}; }}
.bt-card-name {{ font-family:{FONT_DISPLAY}; font-size:1.45rem; font-weight:600; color:{INK}; line-height:1.1; }}
.bt-card-country {{ font-family:{FONT_MONO}; font-size:0.68rem; color:{INK_3}; letter-spacing:0.12em; margin-top:4px; }}
.bt-card-score {{ text-align:right; }}
.bt-card-score b {{ font-family:{FONT_DISPLAY}; font-size:2.2rem; font-weight:600; color:{INK}; line-height:1; }}
.bt-card-score span {{ display:block; font-size:0.7rem; color:{INK_3}; margin-top:2px; }}
.bt-split {{ display:flex; height:8px; border-radius:4px; overflow:hidden; background:{SURFACE_2}; margin:18px 0 8px; gap:2px; }}
.bt-split-legend {{ display:flex; justify-content:space-between; font-size:0.75rem; color:{INK_2}; }}
.bt-dot {{ display:inline-block; width:8px; height:8px; border-radius:50%; margin-right:6px; vertical-align:middle; }}
.bt-metrics {{ display:grid; grid-template-columns: repeat(2, minmax(0,1fr)); gap:12px 14px; margin:16px 0 14px;
  padding-top:16px; border-top:1px solid {LINE}; }}
.bt-metric-label {{ font-size:0.74rem; color:{INK_3}; }}
.bt-metric-value {{ font-size:1.02rem; font-weight:700; color:{INK}; margin-top:2px; font-variant-numeric: tabular-nums; }}
.bt-metric-value.warn {{ color:{WARN_FG}; }}
.bt-card-note {{ font-size:0.84rem; line-height:1.5; color:{INK_2}; margin:0 0 14px; }}
.bt-tag-top {{ margin-left:6px; }}

/* --- Neden paneli --- */
.bt-why {{ background:{SURFACE}; border:1px solid {LINE}; border-radius:22px; padding:28px; }}
.bt-formula {{ font-family:{FONT_MONO}; background:{NIGHT}; color:{ON_NIGHT}; border-radius:16px; padding:18px 20px;
  font-size:0.9rem; line-height:1.8; overflow-x:auto; }}
.bt-formula b {{ color:{GOLD_LIGHT}; }}
.bt-formula em {{ color:#9EC1EA; font-style:normal; }}
.bt-why-cols {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap:32px; margin-top:22px; }}
.bt-why-text {{ font-size:0.9rem; line-height:1.6; color:{INK_2}; margin-top:8px; }}
.bt-bar-row {{ margin-top:14px; }}
.bt-bar-head {{ display:flex; justify-content:space-between; font-size:0.88rem; color:{INK}; font-weight:700; }}
.bt-bar-head span {{ color:{INK_3}; font-weight:500; }}
.bt-bar {{ height:8px; border-radius:4px; background:{SURFACE_2}; margin-top:7px; overflow:hidden; }}
.bt-bar > div {{ height:8px; border-radius:4px; }}
.bt-cost-row {{ display:grid; grid-template-columns: 92px minmax(0,1fr) 96px; gap:12px; align-items:center;
  font-size:0.86rem; margin-top:10px; color:{INK_2}; }}
.bt-cost-row .num {{ text-align:right; font-weight:700; color:{INK}; font-variant-numeric: tabular-nums; }}
.bt-total {{ display:flex; justify-content:space-between; font-weight:800; font-size:1rem; margin-top:16px; padding-top:14px; border-top:1px solid {LINE}; }}
.bt-days {{ display:grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr)); gap:10px; margin-top:12px; }}
.bt-day {{ background:{IVORY}; border:1px solid {LINE}; border-radius:14px; padding:12px; text-align:center; }}
.bt-day-date {{ font-family:{FONT_MONO}; font-size:0.66rem; letter-spacing:0.08em; color:{INK_3}; text-transform:uppercase; }}
.bt-day-temp {{ font-family:{FONT_DISPLAY}; font-size:1.5rem; font-weight:600; color:{INK}; margin:4px 0 2px; }}
.bt-day-temp.in {{ color:{EMERALD}; }}
.bt-day-meta {{ font-size:0.74rem; color:{INK_2}; line-height:1.4; }}
.bt-callout {{ border-radius:16px; padding:15px 18px; font-size:0.92rem; line-height:1.55; margin-top:14px; }}
.bt-callout-warn {{ background:{WARN_BG}; color:{WARN_FG}; }}
.bt-callout-info {{ background:{INFO_BG}; color:{INFO_FG}; }}

/* --- Karşılama (boş durum) --- */
.bt-welcome {{ margin-top:22px; display:grid; gap:18px; }}
.bt-steps {{ display:grid; grid-template-columns: repeat(auto-fit, minmax(210px,1fr)); gap:16px; }}
.bt-step {{ background:{SURFACE}; border:1px solid {LINE}; border-radius:20px; padding:22px; }}
.bt-step-n {{ font-family:{FONT_DISPLAY}; font-size:2.2rem; color:{GOLD}; font-weight:500; line-height:1; }}
.bt-step b {{ display:block; margin-top:12px; color:{INK}; font-size:1.02rem; }}
.bt-step span {{ display:block; color:{INK_2}; font-size:0.88rem; line-height:1.55; margin-top:6px; }}
.bt-explain {{ display:grid; grid-template-columns: minmax(0,1fr) minmax(0,1fr); gap:18px; }}
.bt-explain-card {{ background:{SURFACE}; border:1px solid {LINE}; border-radius:20px; padding:24px 26px; }}
.bt-explain-card h4 {{ font-family:{FONT_DISPLAY}; font-size:1.25rem; font-weight:600; margin:8px 0 10px; color:{INK}; }}
.bt-explain-card p, .bt-explain-card li {{ color:{INK_2}; font-size:0.92rem; line-height:1.65; }}
.bt-explain-card ul {{ padding-left:18px; margin:6px 0 0; }}
.bt-cta {{ background:{NIGHT}; color:{ON_NIGHT}; border-radius:20px; padding:22px 26px; display:flex; flex-wrap:wrap;
  justify-content:space-between; align-items:center; gap:12px; }}
.bt-cta b {{ font-family:{FONT_DISPLAY}; font-size:1.2rem; font-weight:600; color:#FFFFFF; }}
.bt-cta span {{ color:{ON_NIGHT_2}; font-size:0.9rem; }}

/* --- Alt bilgi --- */
.bt-footer {{ margin-top:56px; padding-top:22px; border-top:1px solid {LINE}; display:flex; flex-wrap:wrap; justify-content:space-between;
  gap:12px; font-size:0.8rem; color:{INK_3}; }}
.bt-footer b {{ color:{INK_2}; font-weight:700; }}

/* --- Streamlit sekmeleri ve radyo düğmeleri --- */
.stTabs [data-baseweb="tab-list"] {{ gap:6px; border-bottom:1px solid {LINE}; }}
.stTabs [data-baseweb="tab"] {{ font-weight:700; color:{INK_3}; }}
.stTabs [aria-selected="true"] {{ color:{INK} !important; }}
.stTabs [data-baseweb="tab-highlight"] {{ background:{GOLD} !important; }}
div[role="radiogroup"] label p {{ font-weight:600; }}

@media (max-width: 820px) {{
  .bt-header {{ grid-template-columns: 1fr; padding:26px; }}
  .bt-chips {{ justify-content:flex-start; }}
  .bt-header h1 {{ font-size:2rem; }}
  .bt-hero {{ grid-template-columns: 1fr; padding:24px; }}
  .bt-hero-city {{ font-size:2.8rem; }}
  .bt-hero-stats {{ grid-template-columns: 1fr; }}
  .bt-story, .bt-explain {{ grid-template-columns: 1fr; }}
  .bt-ring {{ width:140px; height:140px; }}
  .bt-ring-inner {{ width:118px; height:118px; }}
  .bt-ring-num {{ font-size:2.6rem; }}
}}
</style>
"""
