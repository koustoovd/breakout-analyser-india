# Breakout Analyser — Indian Equity Markets
**Version**: 1.0.0  
**Last Updated**: June 2026  
**Stack**: Python 3.11+ · Streamlit · yfinance · ta · Plotly

---

## Table of Contents
1. [Problem Statement](#1-problem-statement)
2. [Architecture Overview](#2-architecture-overview)
3. [Indicator Engine](#3-indicator-engine)
4. [Scoring Methodology](#4-scoring-methodology)
5. [Price Target & Stop Loss Engine](#5-price-target--stop-loss-engine)
6. [Institutional Data Layer](#6-institutional-data-layer)
7. [File Map](#7-file-map)
8. [Supported Indices & Stock Lists](#8-supported-indices--stock-lists)
9. [What Has Been Built](#9-what-has-been-built)
10. [Known Limitations & Caveats](#10-known-limitations--caveats)
11. [Future Roadmap](#11-future-roadmap)
12. [Running the App](#12-running-the-app)
13. [Dependencies](#13-dependencies)

---

## 1. Problem Statement

Indian retail and professional traders need a single tool that can:
- Automatically surface **breakout candidates** from major NSE/BSE indices without manually reviewing each stock
- Quantify **breakout probability** using multiple independent technical indicators
- Provide **actionable price levels**: entry, stop-loss, and three-tier targets
- Augment technical confidence with **institutional signals** (brokerage upgrades, FII/DII flows, promoter holding trends)

The app covers five major Indian equity indices:
- **NIFTY 50** (large-cap)
- **NIFTY BANK** (banking sector)
- **SENSEX** (BSE 30)
- **NIFTY MIDCAP 100** (mid-cap)
- **NIFTY SMALLCAP 100** (small-cap)

---

## 2. Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│                      Streamlit UI Layer                      │
│  app.py (Home)  │  Breakout Radar  │  Scanner  │  Deep Dive │
└──────────────────────────┬──────────────────────────────────┘
                           │
          ┌────────────────▼────────────────┐
          │         analysis/breakout.py     │  ← Orchestrator
          └──┬──────────────┬───────────────┘
             │              │
   ┌─────────▼──────┐  ┌────▼──────────────────┐
   │ Technical Engine│  │ Institutional Layer    │
   │                │  │                        │
   │ indicators.py  │  │ analyst.py             │
   │ signals.py     │  │ fii_dii.py             │
   │ sr.py          │  │ promoter.py            │
   │ targets.py     │  └────────────────────────┘
   └────────┬───────┘
            │
   ┌────────▼───────┐
   │   Data Layer   │
   │ fetcher.py     │  ← yfinance API
   │ index_stocks.py│  ← Constituent lists
   └────────────────┘
```

**Data Flow per stock:**
1. Fetch daily OHLCV (1 year) → yfinance batch download
2. Compute 40+ indicator columns → `analysis/indicators.py`
3. Convert each indicator to -1/0/+1 signal → `analysis/signals.py`
4. Weighted category scores → `analysis/breakout.py`
5. Compute S/R levels → `analysis/support_resistance.py`
6. Calculate TP/SL → `analysis/targets.py`
7. Fetch institutional data → `institutional/`
8. Combine into final score → `breakout.compute_breakout_score()`

---

## 3. Indicator Engine

All indicators are computed via the `ta` Python library (pure Python, no C dependency) plus a custom SuperTrend implementation.

### Trend Indicators (30% weight)
| Indicator | Implementation | Signal Logic |
|---|---|---|
| EMA 20, 50, 100, 200 | `ta.trend.EMAIndicator` | Cross: 20>50=+1, 50<200=-1 |
| MACD (12,26,9) | `ta.trend.MACD` | MACD>Signal=+1; Hist>0=+1 |
| SuperTrend (10,3) | Custom (ATR-based bands) | Direction bit: +1=bullish |
| ADX (14) + DI+/DI- | `ta.trend.ADXIndicator` | ADX>25 + DI+>DI-=+1 |
| Parabolic SAR | `ta.trend.PSARIndicator` | Price>SAR=+1 |
| Ichimoku | `ta.trend.IchimokuIndicator` | Price above cloud=+1 |

### Momentum Indicators (25% weight)
| Indicator | Parameters | Signal Logic |
|---|---|---|
| RSI | 14-period | 50-70=+1; <30=+1 (oversold bounce); >70=-1 |
| Stochastic | 14,3 | K<20+K>D=+1; K>80+K<D=-1 |
| Williams %R | 14 | <-80=+1; >-20=-1 |
| CCI | 20 | >100=+1; <-100=-1 |
| ROC | 12 | >0=+1 |
| MFI | 14 | <20=+1; >80=-1 |

### Volume Indicators (25% weight)
| Indicator | Parameters | Signal Logic |
|---|---|---|
| OBV | — | OBV>OBV EMA=+1 |
| Chaikin Money Flow | 20 | CMF>0.05=+1; <-0.05=-1 |
| Volume vs SMA | 20 | Vol>1.5x avg + price up=+1 |
| Rolling VWAP | 20-day | Price>VWAP=+1 |

### Volatility Indicators (10% weight)
| Indicator | Signal Logic |
|---|---|
| Bollinger Bands (20,2) | %B>1=breakout+1; squeeze fire=directional |
| BB Squeeze (BB inside KC) | Squeeze→fire: direction from price vs BB mid |
| ATR (14) | ATR>20-day avg=expanding=+1 |
| Keltner Channels (20,10) | Context for BB squeeze detection |

### Support/Resistance Signals (10% weight)
| Signal | Logic |
|---|---|
| 52-week proximity | Within 3% of 52W high=+1; within 10% of 52W low=-1 |
| Pivot point position | Price above Classic Pivot=+1 |
| Swing high/low distance | Distance to nearest S/R determines SL and targets |

---

## 4. Scoring Methodology

### Technical Score (−100 to +100)

Each indicator emits a directional signal: **+1** (bullish), **0** (neutral), **−1** (bearish).

```
Category Score = mean(signals_in_category) × 100

Technical Score = Σ (Category_Weight × Category_Score)

Weights:
  Trend:       30%
  Momentum:    25%
  Volume:      25%
  Volatility:  10%
  S/R:         10%
```

### Institutional Score (−100 to +100)
```
Institutional Score = Σ (Sub_Weight × Signal × 100)

Sub-weights:
  Analyst Consensus:   40%  ← yfinance recommendations, recency-weighted
  FII Net Flow:        30%  ← NSE FII data via nsepython
  DII Net Flow:        15%  ← NSE DII data via nsepython
  Promoter Holding:    15%  ← yfinance major_holders insider %
```

### Final Composite Score
```
Final Score = 0.70 × Technical Score + 0.30 × Institutional Score
Confidence  = |Final Score|   (0–100%)
```

### Verdict Thresholds
| Score Range | Verdict |
|---|---|
| ≥ 60 | **Strong Bullish** |
| 30 to 60 | **Mild Bullish** |
| 10 to 30 | **Weak Bullish** |
| −10 to 10 | **Neutral** |
| −30 to −10 | **Weak Bearish** |
| −60 to −30 | **Mild Bearish** |
| ≤ −60 | **Strong Bearish** |

---

## 5. Price Target & Stop Loss Engine

### Bullish Breakout
```
Stop Loss = max(CMP − 1.0×ATR,  nearest_support × 0.995)
Target 1  = CMP + 1.5×ATR                       (conservative)
Target 2  = nearest_resistance above CMP         (moderate)
Target 3  = CMP + 1.272 × swing_range            (Fib 127.2% extension, aggressive)
```

### Bearish Breakdown (mirror)
```
Stop Loss = min(CMP + 1.0×ATR,  nearest_resistance × 1.005)
Target 1  = CMP − 1.5×ATR
Target 2  = nearest_support below CMP
Target 3  = CMP − 1.272 × swing_range
```

**Swing Range** = (60-day High) − (60-day Low)

**Risk:Reward** is computed for each target:  
`R:R = |Target − CMP| / |Stop Loss − CMP|`

---

## 6. Institutional Data Layer

### Analyst Recommendations (`institutional/analyst.py`)
- **Source**: `yfinance.Ticker.recommendations` (live NSE/BSE data)
- **Coverage**: All major brokerages that publish on Yahoo Finance: Jefferies, UBS, HSBC, Morgan Stanley, Goldman Sachs, Citi, JP Morgan, Nomura, Macquarie, CLSA, Kotak, Motilal Oswal, Edelweiss, Emkay
- **Logic**: Grade strings normalised to +1/0/-1; recency-weighted (last 180 days); target brokerage subset extracted separately
- **Signal**: `int(sign(weighted_mean_grade))`

### FII / DII Flows (`institutional/fii_dii.py`)
- **Primary source**: `nsepython.fii_dii_data()` — NSE India aggregate market FII/DII net buy/sell data
- **Fallback**: `yfinance.major_holders` institutional % as proxy if nsepython unavailable
- **Signal**: `sign(fii_net_last_10_sessions)`
- **Note**: NSE FII/DII is market-level (not stock-specific). Stock-specific FII data requires paid data providers.

### Promoter Holdings (`institutional/promoter.py`)
- **Source**: `yfinance.major_holders` — % held by insiders (maps to promoters for Indian stocks)
- **Logic**: Holding >55% → +1; <25% → -1; else 0
- **Caveat**: yfinance provides a snapshot; quarterly change requires BSE shareholding scraping (future roadmap)

---

## 7. File Map

```
BreakOut Analysis Across stocks/
│
├── app.py                          ← Streamlit home page (orientation + navigation)
├── requirements.txt                ← Python dependencies
├── PROJECT.md                      ← This file
│
├── pages/
│   ├── 1_Breakout_Radar.py         ← Auto-scan: top bullish/bearish candidates
│   ├── 2_Index_Scanner.py          ← Full index table, sortable, CSV export
│   └── 3_Stock_Deep_Dive.py        ← Per-stock deep analysis page
│
├── data/
│   ├── __init__.py
│   ├── index_stocks.py             ← Constituent lists for all 5 indices (~350 stocks)
│   └── fetcher.py                  ← yfinance OHLCV + metadata + recommendations fetcher
│
├── analysis/
│   ├── __init__.py
│   ├── indicators.py               ← 40+ technical indicator computation (ta library)
│   ├── signals.py                  ← Per-indicator signal generation (-1/0/+1)
│   ├── support_resistance.py       ← Pivot points, Fibonacci, swing level detection
│   ├── targets.py                  ← TP/SL calculator (ATR + Fib + S/R)
│   └── breakout.py                 ← Orchestrator: composite score + scan_index()
│
├── institutional/
│   ├── __init__.py
│   ├── analyst.py                  ← Brokerage recommendations parser
│   ├── fii_dii.py                  ← FII/DII flow fetcher (nsepython + fallback)
│   └── promoter.py                 ← Promoter holding % from yfinance
│
└── utils/
    ├── __init__.py
    ├── charts.py                   ← Plotly chart builders (main, gauge, radar, sparkline)
    └── scoring.py                  ← Score formatting, verdict config, HTML badges
```

---

## 8. Supported Indices & Stock Lists

| Index | Stocks | Notes |
|---|---|---|
| NIFTY 50 | 50 | Full constituent list as of H1 2025 |
| NIFTY BANK | 12 | All 12 banking stocks |
| SENSEX | 30 | Full BSE 30 list |
| NIFTY MIDCAP 100 | ~95 | Near-complete; quarterly rebalancing may differ |
| NIFTY SMALLCAP 100 | ~85 | Representative set; some tickers may be inactive |

**Ticker format**: All tickers use NSE suffix `.NS` for yfinance (e.g., `RELIANCE.NS`).

**Quarterly rebalancing**: NSE rebalances these indices quarterly. Update `data/index_stocks.py` to reflect additions/deletions.

---

## 9. What Has Been Built

### Completed ✅
- [x] Multi-indicator TA engine: 40+ indicators across trend, momentum, volume, volatility, S/R
- [x] Custom SuperTrend implementation (ATR-based, vectorised with numpy)
- [x] Composite scoring system: technical (70%) + institutional (30%)
- [x] Multi-level TP/SL engine: SL, T1 (ATR), T2 (S/R), T3 (Fibonacci 1.272x)
- [x] Breakout Radar page: auto-scans entire index, surfaces top candidates
- [x] Index Scanner page: full sortable table, CSV export
- [x] Stock Deep Dive page: candlestick + MACD/RSI/Volume + gauge + radar
- [x] Institutional panel: analyst recs, FII/DII flows, promoter holdings
- [x] Caching: 30-minute result cache to avoid repeat API calls
- [x] Graceful degradation: institutional data failures don't break the app
- [x] S/R level detection using scipy `argrelextrema` with clustering
- [x] Fibonacci retracement + extension levels
- [x] Classic Pivot Points (with R1/R2/R3/S1/S2/S3)
- [x] Support for 5 major Indian indices (~350 stocks total)
- [x] Progress callbacks for scan operations

---

## 10. Known Limitations & Caveats

| Limitation | Impact | Workaround |
|---|---|---|
| yfinance data lag | 15–60 min delay on intraday | Use for swing trading only (daily candles) |
| NSE index lists are hard-coded | Quarterly rebalancing can make lists stale | Update `data/index_stocks.py` quarterly |
| FII/DII data is market-aggregate | Not stock-specific | Treat as broad sentiment, not stock signal |
| Promoter holding is a snapshot | No quarterly delta trend | Subscribe to BSE/NSE shareholding feeds for trends |
| Analyst recs via Yahoo Finance | Not all Indian brokerages publish here | Supplement with MoneyControl or Tickertape |
| Technical signals are lagging | All TA is backward-looking | Combine with forward-looking catalysts |
| No fundamental screening | P/E, EPS growth not part of score | Future roadmap |
| NIFTY MICROCAP 250 excluded | Scope decision | Add `index_stocks.py` entry to include |
| No backtesting | Can't validate historical accuracy | Future roadmap |

**Important disclaimer**: This tool is for educational and decision-support purposes only. It does not constitute financial advice. Past technical patterns do not guarantee future price movements. Always consult a SEBI-registered investment adviser before trading.

---

## 11. Future Roadmap

### Near-term
- [ ] **Quarterly promoter holding delta**: Scrape BSE shareholding filings for QoQ change
- [ ] **Stock-specific FII/DII**: Use NSE's bulk/block deal data as a proxy
- [ ] **Screener.in integration**: Pull fundamental ratios (P/E, ROE, ROCE, debt) for a hybrid score
- [ ] **Email/WhatsApp alerts**: Notify when a stock crosses a score threshold
- [ ] **NIFTY MICROCAP 250**: Add the full constituent list

### Medium-term
- [ ] **Backtesting engine**: Replay signals on historical data; compute accuracy % per verdict
- [ ] **Pattern recognition**: Detect chart patterns (Head & Shoulders, Cup & Handle, Flags, Triangles)
- [ ] **News sentiment**: Integrate Google Finance RSS / MoneyControl headlines via NLP
- [ ] **Earnings calendar overlay**: Flag upcoming results that could invalidate signals
- [ ] **Sector rotation view**: Score sector indices to identify leading / lagging sectors
- [ ] **Multi-timeframe analysis**: 15-min + daily signal confluence

### Long-term
- [ ] **ML model**: Train a gradient boosting classifier on historical TA signals → actual breakouts
- [ ] **Watchlist + portfolio view**: User-defined stock lists with aggregated score dashboard
- [ ] **Real-time mode**: WebSocket price feed integration for intraday signals
- [ ] **Options flow integration**: Put/Call ratio and IV percentile as additional signal layer

---

## 12. Running the App

### Prerequisites
```bash
Python 3.11+
pip install -r requirements.txt
```

### Optional: For FII/DII live data
```bash
pip install nsepython
```

### Launch
```bash
cd "BreakOut Analysis Across stocks"
streamlit run app.py
```

The app runs on `http://localhost:8501` by default. Navigate using the sidebar:
- **Home** → Orientation
- **Breakout Radar** → Auto-scan (recommended start)
- **Index Scanner** → Full table view
- **Stock Deep Dive** → Per-stock analysis

### Caching
- OHLCV data: cached 30 minutes (Streamlit cache)
- Scan results: cached 30 minutes (session state)
- Stock info / institutional data: cached 60 minutes

---

## 13. Dependencies

| Package | Version | Purpose |
|---|---|---|
| `streamlit` | ≥1.32 | Web UI framework |
| `yfinance` | ≥0.2.36 | NSE/BSE OHLCV + analyst recommendations |
| `ta` | ≥0.11 | Technical analysis indicators |
| `plotly` | ≥5.20 | Interactive charts |
| `pandas` | ≥2.1 | Data manipulation |
| `numpy` | ≥1.26 | Numerical computations |
| `scipy` | ≥1.12 | Local extrema detection (S/R levels) |
| `requests` | ≥2.31 | HTTP requests fallback |
| `nsepython` | ≥2.9 | NSE India FII/DII data *(optional)* |

---

*This document is maintained for LLM-readability. Future AI sessions should start here to understand the project structure, methodology, and design decisions before modifying code.*
