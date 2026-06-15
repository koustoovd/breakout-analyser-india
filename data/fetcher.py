"""
Data fetching layer — wraps yfinance with caching and error handling.
All cache TTLs use Streamlit's @st.cache_data decorator.
"""

from __future__ import annotations

import time
import warnings
from typing import Optional

import pandas as pd
import yfinance as yf
import streamlit as st

warnings.filterwarnings("ignore", category=FutureWarning)


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_ohlcv(ticker: str, period: str = "1y") -> Optional[pd.DataFrame]:
    """Fetch daily OHLCV for a single ticker. Returns None on failure."""
    try:
        df = yf.download(ticker, period=period, interval="1d",
                         auto_adjust=True, progress=False, timeout=15)
        if df is None or df.empty or len(df) < 50:
            return None
        df.index = pd.to_datetime(df.index)
        df = df.dropna()
        # Flatten MultiIndex columns if present (happens with single ticker downloads)
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        return df
    except Exception:
        return None


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_multiple(tickers: tuple[str, ...], period: str = "1y") -> dict[str, pd.DataFrame]:
    """
    Batch-download OHLCV for multiple tickers in one yfinance call.
    Returns dict of ticker → DataFrame (skips failed tickers).
    """
    result: dict[str, pd.DataFrame] = {}
    if not tickers:
        return result

    try:
        raw = yf.download(
            list(tickers),
            period=period,
            interval="1d",
            auto_adjust=True,
            progress=False,
            timeout=30,
            group_by="ticker",
        )
        if raw is None or raw.empty:
            return result

        for ticker in tickers:
            try:
                if len(tickers) == 1:
                    df = raw.copy()
                    if isinstance(df.columns, pd.MultiIndex):
                        df.columns = df.columns.get_level_values(0)
                else:
                    if ticker not in raw.columns.get_level_values(0):
                        continue
                    df = raw[ticker].copy()

                df = df.dropna(how="all")
                if len(df) >= 50:
                    df.index = pd.to_datetime(df.index)
                    result[ticker] = df
            except Exception:
                continue
    except Exception:
        # Fall back to individual downloads
        for ticker in tickers:
            df = fetch_ohlcv(ticker, period)
            if df is not None:
                result[ticker] = df
            time.sleep(0.1)

    return result


@st.cache_data(ttl=3600, show_spinner=False)
def get_stock_info(ticker: str) -> dict:
    """Fetch basic metadata: name, sector, industry, market cap."""
    defaults = {"name": ticker.replace(".NS", ""), "sector": "—",
                "industry": "—", "market_cap": 0, "currency": "INR"}
    try:
        info = yf.Ticker(ticker).info
        return {
            "name": info.get("longName") or info.get("shortName") or defaults["name"],
            "sector": info.get("sector") or "—",
            "industry": info.get("industry") or "—",
            "market_cap": info.get("marketCap") or 0,
            "currency": info.get("currency") or "INR",
            "pe_ratio": info.get("trailingPE"),
            "pb_ratio": info.get("priceToBook"),
            "dividend_yield": info.get("dividendYield"),
            "52w_high": info.get("fiftyTwoWeekHigh"),
            "52w_low": info.get("fiftyTwoWeekLow"),
            "avg_volume": info.get("averageVolume"),
        }
    except Exception:
        return defaults


@st.cache_data(ttl=3600, show_spinner=False)
def get_analyst_recommendations(ticker: str) -> Optional[pd.DataFrame]:
    """Return raw recommendations DataFrame from yfinance (may be None)."""
    try:
        recs = yf.Ticker(ticker).recommendations
        if recs is None or (hasattr(recs, "empty") and recs.empty):
            return None
        return recs
    except Exception:
        return None


@st.cache_data(ttl=86400, show_spinner=False)
def get_major_holders(ticker: str) -> Optional[pd.DataFrame]:
    """Return major holders (insider %, institution %) from yfinance."""
    try:
        holders = yf.Ticker(ticker).major_holders
        return holders
    except Exception:
        return None


@st.cache_data(ttl=86400, show_spinner=False)
def get_institutional_holders(ticker: str) -> Optional[pd.DataFrame]:
    """Return list of top institutional holders from yfinance."""
    try:
        inst = yf.Ticker(ticker).institutional_holders
        return inst
    except Exception:
        return None
