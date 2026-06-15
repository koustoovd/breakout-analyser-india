"""
Plotly chart builders for the Streamlit UI.
All charts return plotly Figure objects ready for st.plotly_chart().
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


# ── Colour constants ──────────────────────────────────────────────────────────
C_UP = "#26a69a"
C_DOWN = "#ef5350"
C_EMA20 = "#FF9800"
C_EMA50 = "#2196F3"
C_EMA100 = "#9C27B0"
C_EMA200 = "#F44336"
C_BB = "rgba(66,133,244,0.3)"
C_ST_BULL = "#00C853"
C_ST_BEAR = "#D50000"
C_SUPPORT = "rgba(0,200,83,0.6)"
C_RESIST = "rgba(213,0,0,0.6)"
C_PIVOT = "rgba(255,152,0,0.7)"
C_FIB = "rgba(156,39,176,0.5)"
BGCOLOR = "#0e1117"
GRID_COLOR = "#2a2a2a"


def _base_layout(title: str, height: int = 600, bg: str = BGCOLOR) -> dict:
    return dict(
        title=dict(text=title, font=dict(color="#ffffff", size=14)),
        plot_bgcolor=bg,
        paper_bgcolor=bg,
        font=dict(color="#cccccc", size=11),
        xaxis=dict(showgrid=True, gridcolor=GRID_COLOR, zeroline=False,
                   rangeslider=dict(visible=False)),
        yaxis=dict(showgrid=True, gridcolor=GRID_COLOR, zeroline=False),
        height=height,
        margin=dict(l=50, r=20, t=50, b=30),
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=10)),
        hovermode="x unified",
    )


# ── Main candlestick chart ────────────────────────────────────────────────────

def create_main_chart(
    df: pd.DataFrame,
    sr_levels: dict | None = None,
    targets: dict | None = None,
    show_emas: bool = True,
    show_bb: bool = True,
    show_supertrend: bool = True,
    ticker: str = "",
) -> go.Figure:
    """
    Candlestick chart with EMA overlays, Bollinger Bands, SuperTrend,
    support/resistance levels, and target/stop lines.
    """
    fig = make_subplots(
        rows=4, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.02,
        row_heights=[0.55, 0.15, 0.15, 0.15],
        subplot_titles=("", "MACD", "RSI", "Volume"),
    )

    # Candlestick
    fig.add_trace(go.Candlestick(
        x=df.index, open=df["Open"], high=df["High"],
        low=df["Low"], close=df["Close"],
        increasing_line_color=C_UP, decreasing_line_color=C_DOWN,
        name="Price", showlegend=False,
    ), row=1, col=1)

    # EMAs
    if show_emas:
        for w, color, dash in [
            (20, C_EMA20, "solid"), (50, C_EMA50, "solid"),
            (100, C_EMA100, "dash"), (200, C_EMA200, "dot"),
        ]:
            col = f"ema_{w}"
            if col in df.columns:
                fig.add_trace(go.Scatter(
                    x=df.index, y=df[col], name=f"EMA {w}",
                    line=dict(color=color, width=1.2, dash=dash),
                    opacity=0.85,
                ), row=1, col=1)

    # Bollinger Bands
    if show_bb and "bb_upper" in df.columns:
        fig.add_trace(go.Scatter(
            x=df.index, y=df["bb_upper"], name="BB Upper",
            line=dict(color=C_BB, width=1), fill=None, showlegend=False,
        ), row=1, col=1)
        fig.add_trace(go.Scatter(
            x=df.index, y=df["bb_lower"], name="BB",
            line=dict(color=C_BB, width=1),
            fill="tonexty", fillcolor="rgba(66,133,244,0.08)",
        ), row=1, col=1)

    # SuperTrend
    if show_supertrend and "supertrend" in df.columns and "supertrend_dir" in df.columns:
        bull_mask = df["supertrend_dir"] == 1
        bear_mask = df["supertrend_dir"] == -1
        if bull_mask.any():
            fig.add_trace(go.Scatter(
                x=df.index[bull_mask], y=df["supertrend"][bull_mask],
                name="SuperTrend ↑", mode="markers",
                marker=dict(color=C_ST_BULL, size=4, symbol="circle"),
            ), row=1, col=1)
        if bear_mask.any():
            fig.add_trace(go.Scatter(
                x=df.index[bear_mask], y=df["supertrend"][bear_mask],
                name="SuperTrend ↓", mode="markers",
                marker=dict(color=C_ST_BEAR, size=4, symbol="circle"),
            ), row=1, col=1)

    # S/R levels
    if sr_levels:
        cmp = sr_levels.get("cmp", 0)
        for lvl in sr_levels.get("swing_supports", [])[-3:]:
            fig.add_hline(y=lvl, line=dict(color=C_SUPPORT, width=1, dash="dot"),
                          row=1, col=1, annotation_text=f"S {lvl:.0f}",
                          annotation_font=dict(size=9, color=C_SUPPORT))
        for lvl in sr_levels.get("swing_resistances", [])[:3]:
            fig.add_hline(y=lvl, line=dict(color=C_RESIST, width=1, dash="dot"),
                          row=1, col=1, annotation_text=f"R {lvl:.0f}",
                          annotation_font=dict(size=9, color=C_RESIST))
        pp = sr_levels.get("pivot_points", {})
        if pp.get("pivot"):
            fig.add_hline(y=pp["pivot"], line=dict(color=C_PIVOT, width=1.2, dash="dash"),
                          row=1, col=1, annotation_text="PP",
                          annotation_font=dict(size=9, color=C_PIVOT))

    # Targets / Stop Loss
    if targets and targets.get("direction") in ("Bullish", "Bearish"):
        color_sl = C_ST_BEAR
        color_t = C_ST_BULL if targets["direction"] == "Bullish" else C_ST_BEAR
        fig.add_hline(y=targets["stop_loss"],
                      line=dict(color=color_sl, width=1.5, dash="dash"),
                      row=1, col=1,
                      annotation_text=f"SL {targets['stop_loss']:.0f}",
                      annotation_font=dict(size=9, color=color_sl))
        for i, key in enumerate(["target_1", "target_2", "target_3"], 1):
            fig.add_hline(y=targets[key],
                          line=dict(color=color_t, width=1.2, dash="dot"),
                          row=1, col=1,
                          annotation_text=f"T{i} {targets[key]:.0f}",
                          annotation_font=dict(size=9, color=color_t))

    # ── MACD (row 2) ──────────────────────────────────────────────────────────
    if "macd" in df.columns:
        fig.add_trace(go.Scatter(
            x=df.index, y=df["macd"], name="MACD",
            line=dict(color="#2196F3", width=1.5),
        ), row=2, col=1)
        fig.add_trace(go.Scatter(
            x=df.index, y=df["macd_signal"], name="Signal",
            line=dict(color="#FF9800", width=1.2),
        ), row=2, col=1)
        colors = [C_UP if v >= 0 else C_DOWN for v in df["macd_hist"].fillna(0)]
        fig.add_trace(go.Bar(
            x=df.index, y=df["macd_hist"], name="Histogram",
            marker_color=colors, showlegend=False,
        ), row=2, col=1)

    # ── RSI (row 3) ───────────────────────────────────────────────────────────
    if "rsi" in df.columns:
        fig.add_trace(go.Scatter(
            x=df.index, y=df["rsi"], name="RSI",
            line=dict(color="#E91E63", width=1.5),
        ), row=3, col=1)
        fig.add_hline(y=70, line=dict(color=C_DOWN, width=0.8, dash="dash"), row=3, col=1)
        fig.add_hline(y=30, line=dict(color=C_UP, width=0.8, dash="dash"), row=3, col=1)
        fig.add_hline(y=50, line=dict(color="#666666", width=0.8, dash="dot"), row=3, col=1)
        fig.update_yaxes(range=[0, 100], row=3, col=1)

    # ── Volume (row 4) ────────────────────────────────────────────────────────
    if "Volume" in df.columns:
        vol_colors = [
            C_UP if df["Close"].iloc[i] >= df["Open"].iloc[i] else C_DOWN
            for i in range(len(df))
        ]
        fig.add_trace(go.Bar(
            x=df.index, y=df["Volume"], name="Volume",
            marker_color=vol_colors, showlegend=False, opacity=0.7,
        ), row=4, col=1)
        if "vol_sma_20" in df.columns:
            fig.add_trace(go.Scatter(
                x=df.index, y=df["vol_sma_20"], name="Vol MA20",
                line=dict(color=C_EMA20, width=1), showlegend=False,
            ), row=4, col=1)

    # Layout
    layout = _base_layout(f"{ticker} — Technical Analysis", height=750)
    layout.update(
        xaxis4=dict(showgrid=True, gridcolor=GRID_COLOR),
        yaxis=dict(showgrid=True, gridcolor=GRID_COLOR, zeroline=False, side="right"),
        yaxis2=dict(showgrid=True, gridcolor=GRID_COLOR, zeroline=True,
                    zerolinecolor="#444", title="MACD"),
        yaxis3=dict(showgrid=True, gridcolor=GRID_COLOR, title="RSI"),
        yaxis4=dict(showgrid=True, gridcolor=GRID_COLOR, title="Volume"),
        dragmode="zoom",
    )
    fig.update_layout(**layout)
    fig.update_xaxes(
        rangebreaks=[dict(bounds=["sat", "mon"])],
        showspikes=True, spikecolor="#555", spikethickness=1,
    )
    return fig


# ── Score gauge ───────────────────────────────────────────────────────────────

def create_score_gauge(score: float, title: str = "Breakout Score") -> go.Figure:
    """Gauge chart for composite score [-100, +100]."""
    clipped = max(-100, min(100, score))
    color = (
        "#00C853" if clipped >= 60 else
        "#69F0AE" if clipped >= 30 else
        "#B9F6CA" if clipped >= 10 else
        "#D50000" if clipped <= -60 else
        "#FF7043" if clipped <= -30 else
        "#FFAB91" if clipped <= -10 else
        "#9E9E9E"
    )

    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=clipped,
        number=dict(font=dict(size=36, color=color), suffix=""),
        delta=dict(reference=0, relative=False, font=dict(size=14)),
        gauge=dict(
            axis=dict(range=[-100, 100], tickwidth=1, tickcolor="#cccccc",
                      nticks=11, tickfont=dict(size=9)),
            bar=dict(color=color, thickness=0.35),
            bgcolor="#1a1a2e",
            borderwidth=1,
            bordercolor="#333",
            steps=[
                dict(range=[-100, -60], color="#3B0000"),
                dict(range=[-60, -30], color="#5D2222"),
                dict(range=[-30, 30], color="#1a2a1a"),
                dict(range=[30, 60], color="#1E3A1E"),
                dict(range=[60, 100], color="#003300"),
            ],
            threshold=dict(line=dict(color=color, width=3), thickness=0.8, value=clipped),
        ),
        title=dict(text=title, font=dict(size=13, color="#cccccc")),
        domain=dict(x=[0, 1], y=[0, 1]),
    ))
    fig.update_layout(
        paper_bgcolor="#0e1117",
        plot_bgcolor="#0e1117",
        height=260,
        margin=dict(l=20, r=20, t=30, b=10),
        font=dict(color="#cccccc"),
    )
    return fig


# ── Mini sparkline ────────────────────────────────────────────────────────────

def create_sparkline(prices: list[float], color: str = "#69F0AE") -> go.Figure:
    """Small inline price trend chart for scanner tables."""
    fig = go.Figure(go.Scatter(
        y=prices, mode="lines",
        line=dict(color=color, width=1.5),
        fill="tozeroy", fillcolor=color.replace(")", ",0.1)").replace("rgb", "rgba"),
    ))
    fig.update_layout(
        height=60, width=120,
        margin=dict(l=0, r=0, t=0, b=0),
        xaxis=dict(visible=False), yaxis=dict(visible=False),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
    )
    return fig


# ── OBV chart ─────────────────────────────────────────────────────────────────

def create_obv_chart(df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    if "obv" in df.columns:
        fig.add_trace(go.Scatter(
            x=df.index, y=df["obv"], name="OBV",
            line=dict(color="#7C4DFF", width=1.5),
        ))
    if "obv_ema" in df.columns:
        fig.add_trace(go.Scatter(
            x=df.index, y=df["obv_ema"], name="OBV EMA",
            line=dict(color=C_EMA50, width=1, dash="dash"),
        ))
    fig.update_layout(**_base_layout("On-Balance Volume (OBV)", height=250))
    return fig


# ── Category score radar ──────────────────────────────────────────────────────

def create_category_radar(breakdown: dict) -> go.Figure:
    """Radar / spider chart for category score breakdown."""
    categories = list(breakdown.keys())
    values = [breakdown[c] for c in categories]
    # close the polygon
    categories.append(categories[0])
    values.append(values[0])

    fig = go.Figure(go.Scatterpolar(
        r=values,
        theta=categories,
        fill="toself",
        fillcolor="rgba(33,150,243,0.2)",
        line=dict(color="#2196F3", width=2),
        name="Score",
    ))
    fig.update_layout(
        polar=dict(
            bgcolor="#1a1a2e",
            radialaxis=dict(visible=True, range=[-100, 100], tickfont=dict(size=8)),
            angularaxis=dict(tickfont=dict(size=10, color="#cccccc")),
        ),
        paper_bgcolor="#0e1117",
        plot_bgcolor="#0e1117",
        font=dict(color="#cccccc"),
        height=280,
        margin=dict(l=50, r=50, t=30, b=30),
        showlegend=False,
    )
    return fig


# ── FII/DII bar chart ─────────────────────────────────────────────────────────

def create_fii_dii_chart(detail: dict) -> go.Figure | None:
    """Simple bar chart for FII/DII net flow if data is available."""
    if not detail or not detail.get("source") == "nsepython":
        return None
    fii = detail.get("fii_net", 0)
    dii = detail.get("dii_net", 0)

    fig = go.Figure(go.Bar(
        x=["FII Net", "DII Net"],
        y=[fii, dii],
        marker_color=[C_UP if fii > 0 else C_DOWN, C_UP if dii > 0 else C_DOWN],
        text=[f"{fii:+.0f} Cr", f"{dii:+.0f} Cr"],
        textposition="outside",
    ))
    fig.update_layout(
        **_base_layout("FII / DII Net Flow (Aggregate)", height=220),
        yaxis_title="₹ Crores",
    )
    return fig
