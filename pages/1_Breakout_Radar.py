"""
Breakout Radar — auto-scan page.
Scans all stocks in a selected index and surfaces the highest-probability
breakout and breakdown candidates in ranked tables.
"""

import time
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

from data.index_stocks import INDEX_MAP, get_tickers
from analysis.breakout import scan_index
from utils.scoring import (
    get_verdict_config, format_score_badge, confidence_label,
    format_price, signal_label,
)
from utils.charts import create_sparkline, create_score_gauge

st.set_page_config(
    page_title="Breakout Radar | Breakout Analyser",
    page_icon="🔭",
    layout="wide",
)

# ── CSS ───────────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  .block-container { padding-top: 1.5rem; }
  .candidate-card {
      border-radius:8px; padding:14px 16px; margin:6px 0;
      border-left: 4px solid; background: #111827;
  }
  .score-pill {
      display:inline-block; border-radius:20px; padding:3px 12px;
      font-weight:700; font-size:0.9em;
  }
  th { background:#1f2937 !important; color:#9ca3af !important; font-size:0.82em; }
  td { font-size:0.88em; }
</style>
""", unsafe_allow_html=True)

# ── Header ────────────────────────────────────────────────────────────────────
st.title("🔭 Breakout Radar")
st.caption("Scans an entire index and ranks stocks by breakout probability using 25+ technical indicators.")

# ── Controls ──────────────────────────────────────────────────────────────────
col_idx, col_top, col_min_rr, col_scan = st.columns([2, 1, 1, 1])
with col_idx:
    selected_index = st.selectbox("Select Index", list(INDEX_MAP.keys()), key="radar_index")
with col_top:
    top_n = st.number_input("Top N candidates", min_value=5, max_value=30, value=10, step=5)
with col_min_rr:
    min_rr = st.number_input("Min R:R (T2)", min_value=0.5, max_value=5.0, value=1.5, step=0.5)
with col_scan:
    st.markdown("<br>", unsafe_allow_html=True)
    run_scan = st.button("🚀 Scan Now", type="primary", use_container_width=True)

# ── Session state ─────────────────────────────────────────────────────────────
if "radar_results" not in st.session_state:
    st.session_state.radar_results = {}
if "radar_scan_time" not in st.session_state:
    st.session_state.radar_scan_time = {}
if "radar_index_used" not in st.session_state:
    st.session_state.radar_index_used = {}

CACHE_SECS = 1800   # 30-minute result cache

cache_key = selected_index
cached_results = st.session_state.radar_results.get(cache_key)
scan_time = st.session_state.radar_scan_time.get(cache_key, 0)
is_stale = (time.time() - scan_time) > CACHE_SECS

if cached_results and not is_stale and not run_scan:
    results = cached_results
    scanned_ago = int((time.time() - scan_time) / 60)
    st.success(f"Showing cached scan ({scanned_ago} min ago). Click **Scan Now** to refresh.")
else:
    if run_scan or (not cached_results):
        tickers = get_tickers(selected_index)
        total = len(tickers)

        with st.status(f"Scanning {total} stocks in {selected_index}…", expanded=True) as status:
            progress = st.progress(0)
            log = st.empty()

            def cb(i, n, ticker):
                pct = int(i / n * 100) if n > 0 else 0
                progress.progress(pct / 100)
                log.caption(f"[{i}/{n}] Processing {ticker}…")

            t0 = time.time()
            results = scan_index(tickers, period="1y", progress_callback=cb)
            elapsed = time.time() - t0

            st.session_state.radar_results[cache_key] = results
            st.session_state.radar_scan_time[cache_key] = time.time()
            status.update(label=f"✅ Scan complete — {total} stocks in {elapsed:.1f}s", state="complete")
    else:
        results = []

if not results:
    st.info("Click **Scan Now** to begin scanning.")
    st.stop()

# ── Split into bullish / bearish ──────────────────────────────────────────────
valid = [r for r in results if "error" not in r]
bullish = sorted(
    [r for r in valid if r.get("final_score", 0) > 0],
    key=lambda r: r["final_score"], reverse=True,
)[:int(top_n)]
bearish = sorted(
    [r for r in valid if r.get("final_score", 0) < 0],
    key=lambda r: r["final_score"],
)[:int(top_n)]

# Apply min R:R filter
bullish = [r for r in bullish if r.get("rr_t2", 0) >= min_rr]
bearish = [r for r in bearish if r.get("rr_t2", 0) >= min_rr]

st.markdown("---")


# ── Helper: render a candidate table ─────────────────────────────────────────

def render_candidate_table(candidates: list[dict], label: str, positive: bool):
    accent = "#00C853" if positive else "#D50000"
    st.markdown(
        f"<h3 style='color:{accent}'>"
        f"{'🚀' if positive else '📉'} {label} ({len(candidates)})</h3>",
        unsafe_allow_html=True,
    )
    if not candidates:
        st.warning("No candidates above minimum R:R threshold.")
        return

    rows = []
    for r in candidates:
        verdict_cfg = get_verdict_config(r.get("verdict", "Neutral"))
        score_badge = format_score_badge(r.get("final_score", 0))
        conf = r.get("confidence", 0)
        rows.append({
            "Stock": r.get("name", r.get("ticker", "—")),
            "Ticker": r.get("ticker", "—").replace(".NS", ""),
            "CMP (₹)": f"₹{r.get('cmp', 0):,.2f}",
            "Score": score_badge,
            "Confidence": f"{conf:.0f}%",
            "Verdict": r.get("verdict", "—"),
            "SL (₹)": f"₹{r.get('stop_loss', 0):,.2f}",
            "T1 (₹)": f"₹{r.get('target_1', 0):,.2f}",
            "T2 (₹)": f"₹{r.get('target_2', 0):,.2f}",
            "T3 (₹)": f"₹{r.get('target_3', 0):,.2f}",
            "R:R (T2)": f"{r.get('rr_t2', 0):.1f}x",
            "Trend": format_score_badge(r.get("trend_score", 0)),
            "Mom.": format_score_badge(r.get("momentum_score", 0)),
            "Vol.": format_score_badge(r.get("volume_score", 0)),
        })

    df_show = pd.DataFrame(rows)

    # Style the Score and Confidence columns
    def style_score(val):
        try:
            v = float(val)
        except (ValueError, TypeError):
            return ""
        if v > 0:
            return "color: #00C853; font-weight: bold"
        if v < 0:
            return "color: #ef5350; font-weight: bold"
        return ""

    def style_verdict(val):
        cfg = get_verdict_config(str(val))
        return f"color: {cfg['color']}; font-weight: bold"

    styled = (
        df_show.style
        .applymap(style_score, subset=["Score", "Trend", "Mom.", "Vol."])
        .applymap(style_verdict, subset=["Verdict"])
        .set_properties(**{"text-align": "center"}, subset=["Score", "Confidence", "R:R (T2)"])
    )
    st.dataframe(styled, use_container_width=True, hide_index=True)

    # Quick detail cards for top 3
    st.markdown(f"**Top 3 {label.split()[0]} picks — detail view**")
    card_cols = st.columns(min(3, len(candidates)))
    for ci, r in enumerate(candidates[:3]):
        verdict_cfg = get_verdict_config(r.get("verdict", "Neutral"))
        with card_cols[ci]:
            score_v = r.get("final_score", 0)
            conf_v = r.get("confidence", 0)
            st.markdown(
                f"""
                <div class="candidate-card" style="border-color:{verdict_cfg['color']};">
                  <div style="font-size:1.1em;font-weight:700;color:#f1f5f9;">
                    {verdict_cfg['icon']} {r.get('name', r.get('ticker',''))}
                    <span style="font-size:0.75em;color:#94a3b8;"> ({r.get('ticker','').replace('.NS','')})</span>
                  </div>
                  <div style="margin:6px 0;">
                    <span class="score-pill" style="background:{verdict_cfg['bg']};color:{verdict_cfg['color']};">
                      Score: {format_score_badge(score_v)} | {conf_v:.0f}% confidence
                    </span>
                  </div>
                  <table style="width:100%;font-size:0.82em;color:#cbd5e1;">
                    <tr><td>CMP</td><td style="text-align:right;font-weight:600;">₹{r.get('cmp',0):,.2f}</td></tr>
                    <tr><td>Stop Loss</td><td style="text-align:right;color:#ef5350;">₹{r.get('stop_loss',0):,.2f} ({r.get('sl_pct',0):.1f}%)</td></tr>
                    <tr><td>Target 1</td><td style="text-align:right;color:#69F0AE;">₹{r.get('target_1',0):,.2f} (+{r.get('t1_pct',0):.1f}%)</td></tr>
                    <tr><td>Target 2</td><td style="text-align:right;color:#00C853;">₹{r.get('target_2',0):,.2f} (+{r.get('t2_pct',0):.1f}%)</td></tr>
                    <tr><td>Target 3</td><td style="text-align:right;color:#00C853;">₹{r.get('target_3',0):,.2f}</td></tr>
                    <tr><td>R:R (T2)</td><td style="text-align:right;font-weight:600;">{r.get('rr_t2',0):.1f}x</td></tr>
                    <tr><td>ATR</td><td style="text-align:right;">₹{r.get('atr',0):,.2f}</td></tr>
                  </table>
                  <div style="margin-top:8px;font-size:0.78em;color:#64748b;">
                    Trend {format_score_badge(r.get('trend_score',0))} |
                    Mom {format_score_badge(r.get('momentum_score',0))} |
                    Vol {format_score_badge(r.get('volume_score',0))}
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            # Mini sparkline
            ph = r.get("price_history", [])
            if ph:
                spark_color = verdict_cfg["color"]
                fig_spark = create_sparkline(ph, color=spark_color)
                st.plotly_chart(fig_spark, use_container_width=True,
                                config={"displayModeBar": False})


# ── Render both panels ────────────────────────────────────────────────────────
col_bull, col_bear = st.columns(2)
with col_bull:
    render_candidate_table(bullish, "Bullish Breakout Candidates", positive=True)
with col_bear:
    render_candidate_table(bearish, "Bearish Breakdown Candidates", positive=False)

# ── Summary stats ─────────────────────────────────────────────────────────────
st.markdown("---")
st.markdown("#### Scan Summary")
total_valid = len(valid)
bull_count = len([r for r in valid if r.get("final_score", 0) > 30])
bear_count = len([r for r in valid if r.get("final_score", 0) < -30])
neutral_count = total_valid - bull_count - bear_count
avg_score = sum(r.get("final_score", 0) for r in valid) / max(total_valid, 1)

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Stocks Scanned", total_valid)
m2.metric("Strong Bullish (>30)", bull_count)
m3.metric("Strong Bearish (<-30)", bear_count)
m4.metric("Neutral", neutral_count)
m5.metric("Avg Score", f"{avg_score:+.1f}")

st.caption(
    "🟢 Bullish score > 30 | 🔴 Bearish score < -30 | "
    "Minimum R:R filter applied to candidates shown above."
)
