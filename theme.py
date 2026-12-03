"""
PhonePe visual identity: CSS, logo lockup and the Plotly template.

The palette mirrors the PhonePe app — signature purple #5F259F on white/light
surfaces, rounded cards, soft shadows.
"""

from __future__ import annotations

import plotly.graph_objects as go
import plotly.io as pio

# --------------------------------------------------------------------------
# Palette
# --------------------------------------------------------------------------
PURPLE = "#5F259F"
PURPLE_DK = "#3D1766"
PURPLE_MD = "#7C3AED"
PURPLE_LT = "#A78BFA"
LAVENDER = "#DDD6FE"
LAVENDER_BG = "#F5F0FA"
CYAN = "#00B9F1"
GREEN = "#22C55E"
AMBER = "#F59E0B"
RED = "#EF4444"
GREY = "#6B7280"
INK = "#1A1A2E"
WHITE = "#FFFFFF"

PALETTE = [PURPLE, CYAN, PURPLE_MD, PURPLE_LT, AMBER, GREEN, LAVENDER, RED, "#8B5CF6", "#06B6D4"]

# --------------------------------------------------------------------------
# Plotly template
# --------------------------------------------------------------------------
def register_template() -> str:
    tpl = go.layout.Template()
    tpl.layout = go.Layout(
        colorway=PALETTE,
        font=dict(family="Inter, -apple-system, Segoe UI, sans-serif", size=13, color=INK),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=10, r=10, t=48, b=10),
        title=dict(font=dict(size=16, color=PURPLE_DK, family="Inter, sans-serif"), x=0, xanchor="left"),
        xaxis=dict(showgrid=False, linecolor="#E5E7EB", tickfont=dict(size=11, color=GREY),
                   title=dict(font=dict(size=12, color=GREY))),
        yaxis=dict(showgrid=True, gridcolor="#F1EDF7", zeroline=False,
                   tickfont=dict(size=11, color=GREY), title=dict(font=dict(size=12, color=GREY))),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0,
                    font=dict(size=11), bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor=PURPLE_DK, font=dict(color=WHITE, size=12), bordercolor=PURPLE_DK),
        bargap=0.28,
    )
    pio.templates["phonepe"] = tpl
    pio.templates.default = "phonepe"
    return "phonepe"


# --------------------------------------------------------------------------
# CSS
# --------------------------------------------------------------------------
CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"], .stApp {{
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}}
.stApp {{
    background: linear-gradient(180deg, {LAVENDER_BG} 0%, #FFFFFF 340px);
}}
.block-container {{ padding-top: 1.2rem; padding-bottom: 3rem; max-width: 1400px; }}

/* ---------- Hero ---------- */
.pp-hero {{
    background: linear-gradient(120deg, {PURPLE_DK} 0%, {PURPLE} 55%, {PURPLE_MD} 100%);
    border-radius: 22px;
    padding: 26px 32px;
    margin-bottom: 22px;
    display: flex; align-items: center; justify-content: space-between;
    box-shadow: 0 14px 40px rgba(95,37,159,0.28);
    position: relative; overflow: hidden;
}}
.pp-hero::after {{
    content: ""; position: absolute; right: -60px; top: -80px;
    width: 300px; height: 300px; border-radius: 50%;
    background: radial-gradient(circle, rgba(0,185,241,0.30) 0%, rgba(0,185,241,0) 70%);
}}
.pp-hero-left {{ display: flex; align-items: center; gap: 18px; z-index: 2; }}
.pp-logo {{
    width: 54px; height: 54px; border-radius: 15px;
    background: {WHITE};
    display: flex; align-items: center; justify-content: center;
    font-weight: 800; font-size: 26px; color: {PURPLE};
    box-shadow: 0 6px 18px rgba(0,0,0,0.18);
    letter-spacing: -1px;
}}
.pp-hero h1 {{
    color: {WHITE}; font-size: 27px; font-weight: 800; margin: 0; line-height: 1.15;
    letter-spacing: -0.5px;
}}
.pp-hero p {{ color: rgba(255,255,255,0.82); margin: 4px 0 0; font-size: 13.5px; font-weight: 500; }}
.pp-hero-badge {{
    background: rgba(255,255,255,0.16); color: {WHITE};
    border: 1px solid rgba(255,255,255,0.28);
    padding: 8px 16px; border-radius: 999px; font-size: 12px; font-weight: 600;
    z-index: 2; white-space: nowrap;
}}

/* ---------- KPI cards ---------- */
.kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 14px; margin: 6px 0 20px; }}
.kpi {{
    background: {WHITE}; border: 1px solid #EDE7F6; border-radius: 18px;
    padding: 18px 20px; position: relative; overflow: hidden;
    box-shadow: 0 4px 16px rgba(95,37,159,0.07);
    transition: transform .18s ease, box-shadow .18s ease;
}}
.kpi:hover {{ transform: translateY(-3px); box-shadow: 0 12px 28px rgba(95,37,159,0.16); }}
.kpi::before {{
    content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 4px;
    background: linear-gradient(180deg, {PURPLE}, {CYAN});
}}
.kpi .kpi-icon {{ font-size: 20px; margin-bottom: 6px; }}
.kpi .kpi-label {{ font-size: 11.5px; color: {GREY}; font-weight: 600; text-transform: uppercase; letter-spacing: .6px; }}
.kpi .kpi-value {{ font-size: 25px; font-weight: 800; color: {PURPLE_DK}; margin-top: 4px; letter-spacing: -0.6px; }}
.kpi .kpi-sub {{ font-size: 11.5px; color: {GREY}; margin-top: 3px; font-weight: 500; }}

/* ---------- Section headers ---------- */
.sec {{
    display: flex; align-items: center; gap: 10px;
    margin: 26px 0 12px; padding-bottom: 8px; border-bottom: 2px solid #F1EDF7;
}}
.sec .bar {{ width: 5px; height: 22px; border-radius: 3px; background: linear-gradient(180deg, {PURPLE}, {CYAN}); }}
.sec h2 {{ font-size: 18px; font-weight: 700; color: {PURPLE_DK}; margin: 0; letter-spacing: -0.3px; }}
.sec .hint {{ font-size: 12px; color: {GREY}; margin-left: auto; font-weight: 500; }}

/* ---------- Cards ---------- */
.card {{
    background: {WHITE}; border: 1px solid #EDE7F6; border-radius: 18px;
    padding: 18px 20px; box-shadow: 0 4px 16px rgba(95,37,159,0.06); margin-bottom: 14px;
}}
.insight {{
    background: linear-gradient(90deg, {LAVENDER_BG}, {WHITE});
    border-left: 4px solid {PURPLE}; border-radius: 10px;
    padding: 11px 16px; font-size: 13px; color: {PURPLE_DK}; margin: 8px 0 18px;
    font-weight: 500; line-height: 1.5;
}}
.insight b {{ color: {PURPLE}; }}

/* ---------- Chips ---------- */
.chips {{ display: flex; flex-wrap: wrap; gap: 7px; margin: 8px 0 14px; }}
.chip {{
    background: {LAVENDER_BG}; color: {PURPLE_DK}; border: 1px solid {LAVENDER};
    padding: 5px 12px; border-radius: 999px; font-size: 11.5px; font-weight: 600;
}}
.chip-none {{ background: #F3F4F6; color: {GREY}; border-color: #E5E7EB; }}

/* ---------- Buttons ---------- */
.stButton > button {{
    background: linear-gradient(135deg, {PURPLE}, {PURPLE_MD});
    color: {WHITE}; border: none; border-radius: 11px;
    padding: 9px 20px; font-weight: 600; font-size: 13.5px;
    box-shadow: 0 4px 14px rgba(95,37,159,0.28);
    transition: all .16s ease;
}}
.stButton > button:hover {{
    transform: translateY(-1px); box-shadow: 0 8px 22px rgba(95,37,159,0.38);
    color: {WHITE};
}}
.stDownloadButton > button {{
    background: {WHITE}; color: {PURPLE}; border: 1.5px solid {PURPLE};
    border-radius: 11px; font-weight: 600; font-size: 13px;
}}
.stDownloadButton > button:hover {{ background: {LAVENDER_BG}; color: {PURPLE_DK}; }}

/* ---------- Inputs ---------- */
.stTextInput > div > div > input, .stSelectbox > div > div, .stMultiSelect > div > div {{
    border-radius: 11px !important; border-color: #E5DDF2 !important;
}}
.stTextInput > div > div > input:focus {{ border-color: {PURPLE} !important; box-shadow: 0 0 0 3px rgba(95,37,159,0.12) !important; }}

/* ---------- Tabs ---------- */
.stTabs [data-baseweb="tab-list"] {{ gap: 6px; background: transparent; }}
.stTabs [data-baseweb="tab"] {{
    background: {WHITE}; border: 1px solid #EDE7F6; border-radius: 11px;
    padding: 8px 18px; font-weight: 600; font-size: 13px; color: {GREY};
}}
.stTabs [aria-selected="true"] {{
    background: linear-gradient(135deg, {PURPLE}, {PURPLE_MD}) !important;
    color: {WHITE} !important; border-color: transparent !important;
}}

/* ---------- Dataframe ---------- */
[data-testid="stDataFrame"] {{ border-radius: 14px; overflow: hidden; border: 1px solid #EDE7F6; }}

/* ---------- Sidebar ---------- */
[data-testid="stSidebar"] {{
    background: linear-gradient(180deg, {PURPLE_DK} 0%, {PURPLE} 100%);
}}
[data-testid="stSidebar"] * {{ color: {WHITE} !important; }}
[data-testid="stSidebar"] .stRadio label {{ font-size: 13.5px; font-weight: 500; }}
[data-testid="stSidebar"] hr {{ border-color: rgba(255,255,255,0.18); }}
[data-testid="stSidebar"] .stButton > button {{
    background: rgba(255,255,255,0.14); border: 1px solid rgba(255,255,255,0.3);
    box-shadow: none;
}}
[data-testid="stSidebar"] .stButton > button:hover {{ background: rgba(255,255,255,0.24); }}

/* ---------- Page indicator ---------- */
.pagebar {{
    display: flex; align-items: center; justify-content: space-between;
    background: {WHITE}; border: 1px solid #EDE7F6; border-radius: 14px;
    padding: 10px 18px; margin: 4px 0 16px; box-shadow: 0 3px 12px rgba(95,37,159,0.06);
}}
.pagebar .dots {{ display: flex; gap: 7px; }}
.pagebar .dot {{ width: 9px; height: 9px; border-radius: 50%; background: #E5DDF2; }}
.pagebar .dot.on {{ background: {PURPLE}; width: 26px; border-radius: 5px; }}
.pagebar .lbl {{ font-size: 12.5px; font-weight: 700; color: {PURPLE_DK}; }}

/* ---------- Q&A ---------- */
.qa-q {{
    background: linear-gradient(120deg, {PURPLE_DK}, {PURPLE});
    color: {WHITE}; border-radius: 18px; padding: 22px 26px; margin-bottom: 14px;
    font-size: 19px; font-weight: 700; line-height: 1.4;
    box-shadow: 0 10px 30px rgba(95,37,159,0.25);
}}
.qa-a {{
    background: {WHITE}; border: 1px solid #EDE7F6; border-left: 5px solid {CYAN};
    border-radius: 14px; padding: 16px 20px; font-size: 15px; color: {INK};
    font-weight: 500; margin-bottom: 14px; box-shadow: 0 4px 16px rgba(95,37,159,0.06);
}}
.qa-a b {{ color: {PURPLE}; }}

/* ---------- Misc ---------- */
.stAlert {{ border-radius: 12px; }}
code {{ background: {LAVENDER_BG}; color: {PURPLE_DK}; border-radius: 5px; padding: 1px 5px; }}
#MainMenu, footer {{ visibility: hidden; }}
</style>
"""


def hero(title: str, subtitle: str, badge: str = "PhonePe Pulse") -> str:
    """Return the hero header HTML with the PhonePe text lockup."""
    return f"""
<div class="pp-hero">
  <div class="pp-hero-left">
    <div class="pp-logo">पे</div>
    <div>
      <h1>{title}</h1>
      <p>{subtitle}</p>
    </div>
  </div>
  <div class="pp-hero-badge">{badge}</div>
</div>
"""


def kpi(label: str, value: str, sub: str = "", icon: str = "📊") -> str:
    return f"""
<div class="kpi">
  <div class="kpi-icon">{icon}</div>
  <div class="kpi-label">{label}</div>
  <div class="kpi-value">{value}</div>
  <div class="kpi-sub">{sub}</div>
</div>
"""


def kpi_grid(cards: list[str]) -> str:
    return '<div class="kpi-grid">' + "".join(cards) + "</div>"


def section(title: str, hint: str = "") -> str:
    h = f'<span class="hint">{hint}</span>' if hint else ""
    return f'<div class="sec"><span class="bar"></span><h2>{title}</h2>{h}</div>'


def insight(text: str) -> str:
    return f'<div class="insight">{text}</div>'


def chips(items: list[str]) -> str:
    if not items:
        return '<div class="chips"><span class="chip chip-none">No filters — showing all data</span></div>'
    return '<div class="chips">' + "".join(f'<span class="chip">{i}</span>' for i in items) + "</div>"


def pagebar(current: int, total: int, name: str) -> str:
    dots = "".join(f'<span class="dot{" on" if i == current else ""}"></span>' for i in range(total))
    return f"""
<div class="pagebar">
  <span class="lbl">Page {current + 1} of {total} · {name}</span>
  <span class="dots">{dots}</span>
</div>
"""
