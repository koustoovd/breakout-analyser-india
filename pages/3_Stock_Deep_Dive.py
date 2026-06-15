"""
Stock Deep Dive — comprehensive per-stock technical + institutional analysis.
"""

import numpy as np
import streamlit as st
import pandas as pd

from data.index_stocks import INDEX_MAP, get_tickers, ticker_to_name
from data.fetcher import fetch_ohlcv, get_stock_info
from analysis.breakout import compute_breakout_score
from analysis.indicators import compute_all_indicators
from analysis.support_resistance import get_all_levels
from institutional.analyst import get_analyst_score
from institutional.fii_dii import get_fii_dii_score
from institutional.promoter import get_promoter_score
from utils.charts import (
    create_main_chart, create_score_gauge,
    create_category_radar, create_obv_chart, create_fii_dii_chart,
)
from utils.scoring import (
    get_verdict_config, format_score_badge, format_price,
    confidence_label, signal_label, indicator_badge_html,
    format_market_cap, pct_change_label,
)

st.set_page_config(
    page_title="Stock Deep Dive | Breakout Analyser",
    page_icon="📈",
    layout="wide",
)

st.markdown("""
<style>
  .block-container { padding-top: 1.5rem; }
  .signal-section { margin: 8px 0; }
  .level-row { font-size: 0.85em; padding: 2px 0; }
</style>
""", unsafe_allow_html=True)

st.title("📈 Stock Deep Dive")

# ── Stock selector ────────────────────────────────────────────────────────────
col_idx, col_stk, col_analyze = st.columns([2, 3, 1])
with col_idx:
    sel_index = st.selectbox("Index", list(INDEX_MAP.keys()), key="dive_index")
with col_stk:
    tickers_in_index = get_tickers(sel_index)
    name_map = {t: n for t, n in tickers_in_index}
    ticker_options = [t for t, _ in tickers_in_index]
    ticker_labels = {t: f"{n} ({t.replace('.NS','')})" for t, n in tickers_in_index}

    sel_ticker = st.selectbox(
        "Select Stock",
        ticker_options,
        format_func=lambda t: ticker_labels.get(t, t),
        key="dive_ticker",
    )
with col_analyze:
    st.markdown("<br>", unsafe_allow_html=True)
    analyze_btn = st.button("📊 Analyse", type="primary", use_container_width=True)

# ── Load data ─────────────────────────────────────────────────────────────────
cache_key = f"dive_{sel_ticker}"
if analyze_btn or cache_key not in st.session_state:
    with st.spinner(f"Fetching and analysing {sel_ticker}…"):
        df_raw = fetch_ohlcv(sel_ticker, period="1y")
        if df_raw is None or df_raw.empty:
            st.error(f"Could not fetch data for {sel_ticker}. Please try another stock.")
            st.stop()

        info = get_stock_info(sel_ticker)

        # Institutional data
        analyst = get_analyst_score(sel_ticker)
        fii_dii = get_fii_dii_score(sel_ticker)
        promoter = get_promoter_score(sel_ticker)

        inst_data = {
            "analyst_signal": analyst.get("signal", 0),
            "fii_signal": fii_dii.get("fii_signal", 0),
            "dii_signal": fii_dii.get("dii_signal", 0),
            "promoter_signal": promoter.get("signal", 0),
        }

        result = compute_breakout_score(
            df_raw, sel_ticker,
            display_name=name_map.get(sel_ticker, sel_ticker),
            institutional_data=inst_data,
        )
        result["_analyst"] = analyst
        result["_fii_dii"] = fii_dii
        result["_promoter"] = promoter
        result["_info"] = info

        st.session_state[cache_key] = result

result = st.session_state.get(cache_key)
if not result:
    st.info("Select a stock and click **Analyse**.")
    st.stop()

if "error" in result and "verdict" not in result:
    st.error(f"Analysis error: {result.get('error')}")
    st.stop()

# ── Convenience shortcuts ──────────────────────────────────────────────────────
verdict = result.get("verdict", "Neutral")
verdict_cfg = get_verdict_config(verdict)
final_score = result.get("final_score", 0)
confidence = result.get("confidence", 0)
cmp = result.get("cmp", 0)
info = result.get("_info", {})
df_ind = result.get("_df")
sr = result.get("sr_levels", {})
analyst = result.get("_analyst", {})
fii_dii = result.get("_fii_dii", {})
promoter = result.get("_promoter", {})
signals = result.get("signals", {})
raw_vals = result.get("raw_values", {})
targets = {k: result.get(k) for k in [
    "direction", "stop_loss", "target_1", "target_2", "target_3",
    "rr_t1", "rr_t2", "rr_t3", "sl_pct", "t1_pct", "t2_pct",
]}

# ── Top header ────────────────────────────────────────────────────────────────
name = result.get("name", sel_ticker)
st.markdown(
    f"## {verdict_cfg['icon']} {name} "
    f"<span style='font-size:0.6em;color:#94a3b8;'>{sel_ticker.replace('.NS','')}</span>",
    unsafe_allow_html=True,
)

col_v, col_s, col_cmp, col_sector, col_cap = st.columns([2, 2, 1.5, 2, 2])
with col_v:
    st.markdown(
        f"<div style='background:{verdict_cfg['bg']};color:{verdict_cfg['color']};"
        f"border-radius:8px;padding:10px 14px;font-weight:700;font-size:1.1em;'>"
        f"{verdict_cfg['icon']} {verdict}</div>",
        unsafe_allow_html=True,
    )
with col_s:
    st.markdown(
        f"<div style='background:#111827;border-radius:8px;padding:10px 14px;'>"
        f"<div style='color:#94a3b8;font-size:0.75em;'>Final Score</div>"
        f"<div style='color:{verdict_cfg['color']};font-size:1.6em;font-weight:700;'>"
        f"{format_score_badge(final_score)}</div>"
        f"<div style='color:#64748b;font-size:0.8em;'>{confidence:.0f}% confidence</div>"
        f"</div>",
        unsafe_allow_html=True,
    )
with col_cmp:
    prev_close = float(df_ind["Close"].iloc[-2]) if df_ind is not None and len(df_ind) > 1 else cmp
    day_chg = (cmp - prev_close) / prev_close * 100
    st.metric("CMP", format_price(cmp), delta=f"{day_chg:+.2f}%")
with col_sector:
    st.metric("Sector", info.get("sector", "—"))
with col_cap:
    st.metric("Market Cap", format_market_cap(info.get("market_cap")))

st.markdown("---")

# ── Main layout: chart left, panel right ─────────────────────────────────────
chart_col, panel_col = st.columns([3, 1])

with chart_col:
    # Chart controls
    ctl1, ctl2, ctl3 = st.columns(3)
    show_ema = ctl1.checkbox("EMAs", value=True)
    show_bb = ctl2.checkbox("Bollinger Bands", value=True)
    show_st = ctl3.checkbox("SuperTrend", value=True)

    if df_ind is not None:
        fig = create_main_chart(
            df_ind, sr_levels=sr, targets=targets,
            show_emas=show_ema, show_bb=show_bb, show_supertrend=show_st,
            ticker=name,
        )
        st.plotly_chart(fig, use_container_width=True, config={"scrollZoom": True})
    else:
        st.warning("Chart data unavailable.")

    # OBV chart
    if df_ind is not None:
        with st.expander("On-Balance Volume (OBV)", expanded=False):
            st.plotly_chart(create_obv_chart(df_ind), use_container_width=True)

with panel_col:
    # ── Score gauge ───────────────────────────────────────────────────────────
    gauge = create_score_gauge(final_score, title="Breakout Score")
    st.plotly_chart(gauge, use_container_width=True, config={"displayModeBar": False})

    # ── Category radar ────────────────────────────────────────────────────────
    breakdown = {
        "Trend": result.get("trend_score", 0),
        "Momentum": result.get("momentum_score", 0),
        "Volume": result.get("volume_score", 0),
        "Volatility": result.get("volatility_score", 0),
        "S/R": result.get("sr_score", 0),
    }
    radar = create_category_radar(breakdown)
    st.plotly_chart(radar, use_container_width=True, config={"displayModeBar": False})

    # ── Price levels ladder ───────────────────────────────────────────────────
    st.markdown("**Key Price Levels**")
    levels_data = {
        "🔴 T3": result.get("target_3"),
        "🟢 T2": result.get("target_2"),
        "🟡 T1": result.get("target_1"),
        "⚪ CMP": cmp,
        "🔵 Stop Loss": result.get("stop_loss"),
        "📍 Pivot": sr.get("pivot_points", {}).get("pivot"),
        "🟠 R1": sr.get("pivot_points", {}).get("r1"),
        "🟣 S1": sr.get("pivot_points", {}).get("s1"),
        "📈 52W High": sr.get("52w_high"),
        "📉 52W Low": sr.get("52w_low"),
    }
    for label, val in levels_data.items():
        if val is not None:
            is_current = "CMP" in label
            style = "font-weight:700;color:#f1f5f9;" if is_current else "color:#94a3b8;"
            st.markdown(
                f"<div class='level-row' style='{style}'>"
                f"{label}: <span style='float:right;'>{format_price(val)}</span></div>",
                unsafe_allow_html=True,
            )

# ── Target summary ────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown("### 🎯 Targets & Stop Loss")
tc1, tc2, tc3, tc4 = st.columns(4)
with tc1:
    st.metric(
        "Stop Loss",
        format_price(result.get("stop_loss")),
        delta=f"-{result.get('sl_pct', 0):.1f}%",
        delta_color="inverse",
    )
with tc2:
    st.metric(
        "Target 1 (Conservative)",
        format_price(result.get("target_1")),
        delta=f"+{result.get('t1_pct', 0):.1f}% | R:R {result.get('rr_t1', 0):.1f}x",
    )
with tc3:
    st.metric(
        "Target 2 (Moderate)",
        format_price(result.get("target_2")),
        delta=f"+{result.get('t2_pct', 0):.1f}% | R:R {result.get('rr_t2', 0):.1f}x",
    )
with tc4:
    st.metric(
        "Target 3 (Aggressive — Fib 1.272x)",
        format_price(result.get("target_3")),
        delta=f"R:R {result.get('rr_t3', 0):.1f}x",
    )

# ── Signal Cards ─────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown("### 📡 Indicator Signals")

_SIGNAL_LABELS = {
    "ema_20_vs_50":      "EMA 20/50",
    "ema_50_vs_200":     "EMA 50/200",
    "price_vs_ema_200":  "Price/EMA200",
    "golden_cross":      "Golden Cross",
    "macd_vs_signal":    "MACD/Signal",
    "macd_histogram":    "MACD Hist",
    "supertrend":        "SuperTrend",
    "adx_strength":      "ADX",
    "di_cross":          "DI+/DI-",
    "psar":              "Parabolic SAR",
    "ichimoku_cloud":    "Ichimoku Cloud",
    "rsi":               "RSI",
    "stochastic":        "Stochastic",
    "williams_r":        "Williams %R",
    "cci":               "CCI",
    "roc":               "ROC",
    "mfi":               "MFI",
    "obv_vs_ema":        "OBV/EMA",
    "cmf":               "CMF",
    "volume_spike":      "Volume Spike",
    "price_vs_vwap":     "VWAP",
    "bb_position":       "BB Position",
    "bb_squeeze_break":  "BB Squeeze",
    "atr_expansion":     "ATR Expand",
    "near_52w_high":     "52W High",
}

_RAW_LABELS = {
    "rsi": ("RSI", ".1f"),
    "macd_hist": ("MACD Hist", ".2f"),
    "adx": ("ADX", ".1f"),
    "stoch_k": ("Stoch %K", ".1f"),
    "cci": ("CCI", ".0f"),
    "williams_r": ("W%R", ".1f"),
    "cmf": ("CMF", ".3f"),
    "vol_ratio": ("Vol Ratio", ".1f"),
    "atr": ("ATR ₹", ".2f"),
    "bb_pct_b": ("BB %B", ".2f"),
    "pct_from_52w_high": ("vs 52W Hi", ".1f"),
}

tabs = st.tabs(["Trend", "Momentum", "Volume", "Volatility", "S&R", "Raw Values"])
signal_categories = result.get("signals_by_category", {})

cat_map = {
    "Trend": "trend", "Momentum": "momentum",
    "Volume": "volume", "Volatility": "volatility", "S&R": "sr",
}
for ti, tab_name in enumerate(["Trend", "Momentum", "Volume", "Volatility", "S&R"]):
    with tabs[ti]:
        cat_key = cat_map[tab_name]
        cat_sigs = signal_categories.get(cat_key, {})
        if cat_sigs:
            html_badges = " ".join(
                indicator_badge_html(_SIGNAL_LABELS.get(k, k), v)
                for k, v in cat_sigs.items()
            )
            st.markdown(f"<div class='signal-section'>{html_badges}</div>", unsafe_allow_html=True)
            # Score bar
            score_v = breakdown.get(tab_name, breakdown.get("S/R" if tab_name == "S&R" else tab_name, 0))
            bar_color = "#00C853" if score_v > 0 else "#D50000"
            bar_pct = int(abs(score_v) / 2)
            st.markdown(
                f"<div style='color:#94a3b8;font-size:0.8em;margin-top:8px;'>"
                f"Category score: <b style='color:{bar_color};'>{score_v:+.1f}</b></div>",
                unsafe_allow_html=True,
            )
        else:
            st.caption("No signals in this category.")

with tabs[5]:
    rv = raw_vals
    rows_rv = []
    for key, (label, fmt) in _RAW_LABELS.items():
        val = rv.get(key)
        if val is not None and not (isinstance(val, float) and np.isnan(val)):
            rows_rv.append({"Indicator": label, "Value": f"{val:{fmt}}"})
    if rows_rv:
        st.dataframe(pd.DataFrame(rows_rv), use_container_width=True, hide_index=True)

# ── Institutional Panel ───────────────────────────────────────────────────────
st.markdown("---")
st.markdown("### 🏛️ Institutional & Fundamental Data")
inst_col1, inst_col2, inst_col3 = st.columns(3)

with inst_col1:
    st.markdown("**Analyst Recommendations**")
    if analyst.get("available"):
        buy = analyst.get("buy_count", 0)
        hold = analyst.get("hold_count", 0)
        sell = analyst.get("sell_count", 0)
        total_recs = analyst.get("total", 0)
        sig_lbl, sig_clr = signal_label(analyst.get("signal", 0))
        st.markdown(
            f"<div style='background:#111827;border-radius:6px;padding:10px;'>"
            f"<div style='color:{sig_clr};font-weight:700;'>{sig_lbl}</div>"
            f"<div style='color:#94a3b8;font-size:0.82em;margin-top:4px;'>"
            f"🟢 Buy: {buy} | ⚪ Hold: {hold} | 🔴 Sell: {sell} (last 6 months)</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
        recent = analyst.get("recent_actions", [])
        if recent:
            st.markdown("*Recent analyst actions:*")
            for action in recent[:5]:
                clr = "#00C853" if action["signal"] == 1 else ("#D50000" if action["signal"] == -1 else "#9E9E9E")
                st.markdown(
                    f"<div style='font-size:0.8em;color:{clr};padding:1px 0;'>"
                    f"[{action['date']}] **{action['firm']}** → {action['grade']}</div>",
                    unsafe_allow_html=True,
                )
    else:
        st.caption("Analyst data unavailable for this ticker.")

with inst_col2:
    st.markdown("**FII / DII Flows**")
    fii_sig = fii_dii.get("fii_signal", 0)
    dii_sig = fii_dii.get("dii_signal", 0)
    source = fii_dii.get("source", "—")

    if fii_dii.get("available"):
        for label_text, sig in [("FII", fii_sig), ("DII", dii_sig)]:
            l, c = signal_label(sig)
            st.markdown(
                f"<div style='background:#111827;border-radius:4px;padding:6px 10px;"
                f"margin:3px 0;color:{c};font-weight:600;'>"
                f"{label_text}: {l}</div>",
                unsafe_allow_html=True,
            )
        st.caption(f"Source: {source}")

        detail = fii_dii.get("detail", {})
        fig_fii = create_fii_dii_chart(detail)
        if fig_fii:
            st.plotly_chart(fig_fii, use_container_width=True, config={"displayModeBar": False})
    else:
        st.caption("FII/DII data unavailable. Install nsepython for live flows.")
        st.code("pip install nsepython", language="bash")

with inst_col3:
    st.markdown("**Promoter Holdings**")
    if promoter.get("available"):
        pct = promoter.get("holding_pct", 0)
        sig_l, sig_c = signal_label(promoter.get("signal", 0))
        st.markdown(
            f"<div style='background:#111827;border-radius:6px;padding:10px;'>"
            f"<div style='color:{sig_c};font-size:1.4em;font-weight:700;'>"
            f"{pct:.1%}</div>"
            f"<div style='color:#94a3b8;font-size:0.82em;'>Insider / Promoter holding</div>"
            f"<div style='color:{sig_c};margin-top:4px;font-weight:600;'>Signal: {sig_l}</div>"
            f"<div style='color:#64748b;font-size:0.78em;margin-top:4px;'>"
            f"{promoter.get('interpretation','')}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
    else:
        st.caption("Promoter data unavailable for this ticker.")

    # Additional fundamental ratios
    st.markdown("**Fundamentals**")
    fund_rows = {
        "P/E Ratio": info.get("pe_ratio"),
        "P/B Ratio": info.get("pb_ratio"),
        "Dividend Yield": info.get("dividend_yield"),
        "52W High": format_price(info.get("52w_high")),
        "52W Low": format_price(info.get("52w_low")),
    }
    for label_text, val in fund_rows.items():
        if val is not None:
            disp = f"{val:.2f}" if isinstance(val, float) else str(val)
            st.markdown(
                f"<div style='font-size:0.82em;color:#94a3b8;padding:1px 0;'>"
                f"{label_text}: <b style='color:#f1f5f9;'>{disp}</b></div>",
                unsafe_allow_html=True,
            )

# ── Disclaimer ────────────────────────────────────────────────────────────────
st.markdown("---")
st.caption(
    "⚠️ **Disclaimer**: This analysis is for educational and informational purposes only. "
    "Technical and institutional signals do not guarantee future price performance. "
    "Always conduct your own research and consult a SEBI-registered investment adviser before trading."
)
