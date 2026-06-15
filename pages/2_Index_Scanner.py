"""
Index Scanner — full sortable table view of all stocks in a selected index.
"""

import time
import streamlit as st
import pandas as pd

from data.index_stocks import INDEX_MAP, get_tickers
from analysis.breakout import scan_index
from utils.scoring import get_verdict_config, format_score_badge, format_price

st.set_page_config(
    page_title="Index Scanner | Breakout Analyser",
    page_icon="🔍",
    layout="wide",
)

st.markdown("""
<style>
  .block-container { padding-top: 1.5rem; }
  th { background:#1f2937 !important; color:#9ca3af !important; }
</style>
""", unsafe_allow_html=True)

st.title("🔍 Index Scanner")
st.caption("Full sortable view of all stocks in the selected index with breakout scores and key levels.")

# ── Controls ──────────────────────────────────────────────────────────────────
col_idx, col_filter, col_btn = st.columns([2, 2, 1])
with col_idx:
    selected_index = st.selectbox("Index", list(INDEX_MAP.keys()), key="scanner_index")
with col_filter:
    filter_verdict = st.multiselect(
        "Filter by Verdict",
        ["Strong Bullish", "Mild Bullish", "Weak Bullish",
         "Neutral", "Weak Bearish", "Mild Bearish", "Strong Bearish"],
        default=[],
    )
with col_btn:
    st.markdown("<br>", unsafe_allow_html=True)
    scan_btn = st.button("🔍 Scan Index", type="primary", use_container_width=True)

# ── Session state ─────────────────────────────────────────────────────────────
CACHE_KEY = f"scanner_{selected_index}"
CACHE_SECS = 1800

if CACHE_KEY not in st.session_state:
    st.session_state[CACHE_KEY] = None
if f"{CACHE_KEY}_time" not in st.session_state:
    st.session_state[f"{CACHE_KEY}_time"] = 0

cached = st.session_state[CACHE_KEY]
scan_ts = st.session_state[f"{CACHE_KEY}_time"]
is_stale = (time.time() - scan_ts) > CACHE_SECS

if scan_btn or (cached is None):
    tickers = get_tickers(selected_index)
    with st.status(f"Scanning {len(tickers)} stocks…", expanded=True) as status:
        progress = st.progress(0)
        info = st.empty()

        def cb(i, n, ticker):
            if n > 0:
                progress.progress(i / n)
            info.caption(f"[{i}/{n}] {ticker}")

        results = scan_index(tickers, period="1y", progress_callback=cb)
        st.session_state[CACHE_KEY] = results
        st.session_state[f"{CACHE_KEY}_time"] = time.time()
        status.update(label=f"✅ Scanned {len(results)} stocks", state="complete")
elif cached and not is_stale:
    results = cached
    mins = int((time.time() - scan_ts) / 60)
    st.info(f"Showing cached scan ({mins} min ago). Click **Scan Index** to refresh.")
else:
    results = cached or []

if not results:
    st.info("Click **Scan Index** to begin.")
    st.stop()

# ── Build display DataFrame ────────────────────────────────────────────────────
valid = [r for r in results if "error" not in r]
if filter_verdict:
    valid = [r for r in valid if r.get("verdict") in filter_verdict]

rows = []
for r in valid:
    rows.append({
        "Stock": r.get("name", "—"),
        "Ticker": r.get("ticker", "—").replace(".NS", ""),
        "CMP": r.get("cmp", 0),
        "Final Score": r.get("final_score", 0),
        "Confidence": r.get("confidence", 0),
        "Verdict": r.get("verdict", "Neutral"),
        "Tech Score": r.get("technical_score", 0),
        "Trend": r.get("trend_score", 0),
        "Momentum": r.get("momentum_score", 0),
        "Volume": r.get("volume_score", 0),
        "SL": r.get("stop_loss", 0),
        "T1": r.get("target_1", 0),
        "T2": r.get("target_2", 0),
        "T3": r.get("target_3", 0),
        "R:R (T2)": r.get("rr_t2", 0),
        "ATR": r.get("atr", 0),
    })

df_display = pd.DataFrame(rows)
if df_display.empty:
    st.warning("No stocks match the selected filters.")
    st.stop()

# Sort by final score descending by default
sort_col = st.selectbox("Sort by", df_display.columns.tolist(), index=3)
sort_asc = st.checkbox("Ascending", value=False)
df_display = df_display.sort_values(sort_col, ascending=sort_asc).reset_index(drop=True)

# ── Styling ────────────────────────────────────────────────────────────────────

def color_score(val):
    try:
        v = float(val)
    except (TypeError, ValueError):
        return ""
    if v >= 60:
        return "background-color: #003300; color: #00C853; font-weight: bold"
    if v >= 30:
        return "background-color: #1E3A1E; color: #69F0AE; font-weight: bold"
    if v >= 10:
        return "background-color: #1a2a1a; color: #B9F6CA"
    if v <= -60:
        return "background-color: #3B0000; color: #FF5252; font-weight: bold"
    if v <= -30:
        return "background-color: #5D1A1A; color: #FF7043; font-weight: bold"
    if v <= -10:
        return "background-color: #2a1a1a; color: #FFAB91"
    return ""


def color_verdict(val):
    cfg = get_verdict_config(str(val))
    return f"color: {cfg['color']}; font-weight: bold"


score_cols = ["Final Score", "Tech Score", "Trend", "Momentum", "Volume"]
styled_df = (
    df_display.style
    .applymap(color_score, subset=score_cols)
    .applymap(color_verdict, subset=["Verdict"])
    .format({
        "CMP": "₹{:.2f}", "SL": "₹{:.2f}", "T1": "₹{:.2f}",
        "T2": "₹{:.2f}", "T3": "₹{:.2f}", "ATR": "₹{:.2f}",
        "Final Score": "{:+.1f}", "Tech Score": "{:+.1f}",
        "Trend": "{:+.1f}", "Momentum": "{:+.1f}", "Volume": "{:+.1f}",
        "Confidence": "{:.0f}%", "R:R (T2)": "{:.1f}x",
    })
)

st.dataframe(styled_df, use_container_width=True, hide_index=True, height=600)

# ── Summary bar ───────────────────────────────────────────────────────────────
st.markdown("---")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Stocks", len(valid))
c2.metric("Bullish (score > 0)", len([r for r in valid if r.get("final_score", 0) > 0]))
c3.metric("Bearish (score < 0)", len([r for r in valid if r.get("final_score", 0) < 0]))
c4.metric("Avg Score", f"{sum(r.get('final_score',0) for r in valid)/max(len(valid),1):+.1f}")

# ── CSV export ────────────────────────────────────────────────────────────────
csv = df_display.to_csv(index=False).encode("utf-8")
st.download_button(
    "⬇️ Export to CSV",
    data=csv,
    file_name=f"{selected_index}_scan_{pd.Timestamp.now().strftime('%Y%m%d_%H%M')}.csv",
    mime="text/csv",
)
