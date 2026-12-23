"""Plotly grafikleri. Tüm grafikler aynı şablonu ve şehir renklerini kullanır."""
from __future__ import annotations

from typing import Dict, List

import plotly.graph_objects as go

from models import CityResult, Trip
from theme import (COST_COLORS, COST_PART, EMERALD, FONT_DISPLAY, FONT_SANS, INK, INK_2, INK_3, LINE, NIGHT,
                   SURFACE, WEATHER_PART)

BASE_LAYOUT = dict(
    font=dict(family=FONT_SANS, size=13, color=INK_2),
    paper_bgcolor=SURFACE,
    plot_bgcolor=SURFACE,
    margin=dict(l=12, r=20, t=64, b=12),
    hoverlabel=dict(bgcolor=NIGHT, bordercolor=NIGHT, font=dict(color="#F3EEE4", family=FONT_SANS)),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, font=dict(size=12),
                traceorder="normal"),
    title=dict(font=dict(size=19, color=INK, family=FONT_DISPLAY), x=0.01, xanchor="left"),
)
AXIS = dict(gridcolor="#EFE9DC", zerolinecolor=LINE, linecolor=LINE, tickfont=dict(color=INK_3))


def cost_breakdown(results: List[CityResult], trip: Trip) -> go.Figure:
    """Yatay yığılmış çubuk: her şehir için maliyet kalemleri + bütçe çizgisi."""
    cities = [r.city.name_tr for r in results][::-1]
    fig = go.Figure()
    for name, color in COST_COLORS.items():
        values = [r.cost.as_dict()[name] for r in results][::-1]
        fig.add_bar(
            y=cities, x=values, name=name, orientation="h",
            marker=dict(color=color, line=dict(color=SURFACE, width=2)),
            hovertemplate=f"<b>%{{y}}</b><br>{name}: %{{x:,.0f}} {trip.currency}<extra></extra>",
        )
    fig.add_vline(x=trip.budget, line=dict(color=INK, width=2, dash="dash"),
                  annotation_text=f"Bütçe {trip.budget:,.0f} {trip.currency}".replace(",", "."),
                  annotation_position="top", annotation_font=dict(color=INK, size=12))
    fig.update_layout(**BASE_LAYOUT, barmode="stack", bargap=0.38, height=110 + 64 * len(results),
                      title_text=f"Maliyet kırılımı ({trip.currency})")
    fig.update_xaxes(**AXIS, tickformat=",.0f", separatethousands=True)
    fig.update_yaxes(**AXIS, showgrid=False)
    return fig


def temperature_chart(results: List[CityResult], trip: Trip, colors: Dict[str, str]) -> go.Figure:
    """Günlük en yüksek sıcaklık; hedef aralık gölgeli bant olarak gösterilir."""
    fig = go.Figure()
    fig.add_hrect(y0=trip.temp_min, y1=trip.temp_max, fillcolor=EMERALD, opacity=0.10, line_width=0,
                  annotation_text="Hedef aralık", annotation_position="top left",
                  annotation_font=dict(color=EMERALD, size=11))
    for r in results:
        fig.add_scatter(
            x=[d.day for d in r.weather.days], y=[d.temp_max for d in r.weather.days],
            name=r.city.name_tr, mode="lines+markers",
            line=dict(color=colors[r.city.key], width=2.5),
            marker=dict(size=9, line=dict(color=SURFACE, width=2)),
            hovertemplate=f"<b>{r.city.name_tr}</b><br>%{{x|%d.%m}}: %{{y:.1f}} °C<extra></extra>",
        )
    fig.update_layout(**BASE_LAYOUT, height=360, title_text="Gündüz sıcaklığı (°C)", hovermode="x unified")
    fig.update_xaxes(**AXIS, tickformat="%d.%m")
    fig.update_yaxes(**AXIS, ticksuffix=" °")
    return fig


def rain_chart(results: List[CityResult], colors: Dict[str, str]) -> go.Figure:
    fig = go.Figure()
    for r in results:
        fig.add_bar(
            x=[d.day for d in r.weather.days], y=[d.precip_probability for d in r.weather.days],
            name=r.city.name_tr, marker=dict(color=colors[r.city.key], line=dict(color=SURFACE, width=2)),
            hovertemplate=f"<b>{r.city.name_tr}</b><br>%{{x|%d.%m}}: %{{y:.0f}}%<extra></extra>",
        )
    fig.update_layout(**BASE_LAYOUT, height=360, barmode="group", bargap=0.25,
                      title_text="Yağış olasılığı (%)")
    fig.update_xaxes(**AXIS, tickformat="%d.%m")
    fig.update_yaxes(**AXIS, range=[0, 100], ticksuffix="%")
    return fig


def score_chart(results: List[CityResult], trip: Trip) -> go.Figure:
    """Ağırlıklı katkılar: genel puanın ne kadarı maliyetten, ne kadarı havadan."""
    cities = [r.city.name_tr for r in results][::-1]
    fig = go.Figure()
    fig.add_bar(y=cities, x=[trip.cost_weight * r.cost_score for r in results][::-1], orientation="h",
                name=f"Maliyet katkısı (%{round(trip.cost_weight * 100)})",
                marker=dict(color=COST_PART, line=dict(color=SURFACE, width=2)),
                hovertemplate="<b>%{y}</b><br>Maliyet katkısı: %{x:.1f}<extra></extra>")
    fig.add_bar(y=cities, x=[trip.weather_weight * r.weather_score.total for r in results][::-1], orientation="h",
                name=f"Hava katkısı (%{round(trip.weather_weight * 100)})",
                marker=dict(color=WEATHER_PART, line=dict(color=SURFACE, width=2)),
                hovertemplate="<b>%{y}</b><br>Hava katkısı: %{x:.1f}<extra></extra>")
    fig.update_layout(**BASE_LAYOUT, barmode="stack", bargap=0.38, height=110 + 64 * len(results),
                      title_text="Genel puanın bileşenleri (0–100)")
    fig.update_xaxes(**AXIS, range=[0, 100])
    fig.update_yaxes(**AXIS, showgrid=False)
    return fig
