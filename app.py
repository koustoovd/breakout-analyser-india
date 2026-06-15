"""
Breakout Analysis — Indian Equity Markets
Main Streamlit entry point. Houses the Breakout Radar (home page).
Multi-page navigation is handled via the pages/ directory.
"""

import streamlit as st

st.set_page_config(
    page_title="Breakout Analyser — Indian Markets",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Dark-mode polish ──────────────────────────────────────────────────────────
st.markdown("""
<style>
  .block-container { padding-top: 1.5rem; }
  [data-testid="stMetricValue"] { font-size: 1.3rem; }
  .verdict-card {
      border-radius: 8px; padding: 16px 20px; margin: 4px 0;
      font-weight: 700; text-align: center; font-size: 1.05em;
  }
  .score-bar {
      height: 10px; border-radius: 5px; margin: 4px 0;
  }
  div[data-testid="stHorizontalBlock"] > div { gap: 0.5rem; }
</style>
""", unsafe_allow_html=True)

# ── Sidebar brand ─────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 📊 Breakout Analyser")
    st.markdown("**Indian Equity Markets**")
    st.markdown("---")
    st.markdown("""
    **Navigation**
    - 🏠 **Breakout Radar** ← Home
    - 🔍 **Index Scanner** — Full index table
    - 📈 **Stock Deep Dive** — Per-stock analysis
    """)
    st.markdown("---")
    st.caption("Data: NSE via yfinance | Technical analysis engine v1.0")
    st.caption("⚠️ For educational use only. Not financial advice.")

# ── Redirect to radar page ────────────────────────────────────────────────────
# The actual Breakout Radar content lives in pages/1_Breakout_Radar.py
# This home page provides orientation and then prompts navigation.

st.title("📊 Breakout Analyser — Indian Equity Markets")
st.markdown(
    "A technical + institutional signal aggregator for Indian stocks across "
    "**NIFTY 50**, **NIFTY BANK**, **SENSEX**, **NIFTY MIDCAP 100**, and **NIFTY SMALLCAP 100**."
)

col1, col2, col3 = st.columns(3)
with col1:
    st.info("🔭 **Breakout Radar**\nAuto-scans an entire index and ranks stocks by breakout probability. Start here.")
with col2:
    st.info("🔍 **Index Scanner**\nFull sortable table of all stocks in a selected index with scores and signals.")
with col3:
    st.info("📈 **Stock Deep Dive**\nComplete technical chart, indicator panel, institutional data, and targets for any stock.")

st.markdown("---")
st.markdown(
    "**Use the sidebar** (left) or the navigation above to get started. "
    "The **Breakout Radar** page is the recommended starting point — "
    "it scans your chosen index and surfaces the highest-probability candidates automatically."
)

st.markdown("""
### How the Scoring Works
| Layer | Weight | What it measures |
|---|---|---|
| **Trend** | 30% | EMA crossovers, MACD, SuperTrend, ADX, Ichimoku, Parabolic SAR |
| **Momentum** | 25% | RSI, Stochastic, Williams %R, CCI, ROC, MFI |
| **Volume** | 25% | OBV trend, Chaikin Money Flow, VWAP, Volume spikes |
| **Volatility** | 10% | Bollinger Squeeze, ATR expansion, Keltner break |
| **S/R** | 10% | 52-week proximity, Pivot point position |
| **Institutional** *(boost)* | ±30% | Analyst ratings, FII/DII flows, Promoter holding |

Technical indicators drive **70%** of the final score. Institutional data provides a **±30% confidence boost**.
""")
