"""
Analyst recommendation parser.
Uses yfinance's recommendations data to produce a net signal
from major brokerages (Jefferies, UBS, HSBC, Morgan Stanley, Goldman Sachs, Citi, etc.)
"""

from __future__ import annotations

from datetime import datetime, timedelta
import pandas as pd
import numpy as np

from data.fetcher import get_analyst_recommendations
from data.index_stocks import TARGET_BROKERAGES


# Grade normalisation map
_BULLISH_GRADES = {
    "buy", "strong buy", "outperform", "overweight", "accumulate",
    "add", "positive", "conviction buy", "top pick", "sector outperform",
}
_BEARISH_GRADES = {
    "sell", "strong sell", "underperform", "underweight", "reduce",
    "negative", "sector underperform", "avoid",
}
_NEUTRAL_GRADES = {
    "hold", "neutral", "market perform", "equal-weight", "equal weight",
    "sector perform", "fair value", "in-line", "inline",
}


def _normalise_grade(grade: str) -> int:
    """Map a grade string to +1, 0, or -1."""
    if not grade or not isinstance(grade, str):
        return 0
    g = grade.strip().lower()
    if g in _BULLISH_GRADES:
        return 1
    if g in _BEARISH_GRADES:
        return -1
    return 0


def _is_target_brokerage(firm: str) -> bool:
    if not firm or not isinstance(firm, str):
        return False
    firm_lower = firm.strip().lower()
    return any(t in firm_lower for t in TARGET_BROKERAGES)


def get_analyst_score(ticker: str, lookback_days: int = 180) -> dict:
    """
    Returns:
        signal     : +1 bullish, 0 neutral, -1 bearish
        score      : float in [-1, +1]
        buy_count  : int
        hold_count : int
        sell_count : int
        total      : int
        target_brokerage_signal : int (only from key firms)
        recent_actions : list of dicts
        available  : bool
    """
    default = {
        "signal": 0, "score": 0.0,
        "buy_count": 0, "hold_count": 0, "sell_count": 0, "total": 0,
        "target_brokerage_signal": 0, "recent_actions": [], "available": False,
    }

    recs = get_analyst_recommendations(ticker)
    if recs is None or (hasattr(recs, "empty") and recs.empty):
        return default

    try:
        df = recs.copy()

        # Normalise column names (yfinance versions differ)
        df.columns = [c.lower().replace(" ", "_") for c in df.columns]

        # Work with the "to_grade" column (target rating)
        grade_col = next((c for c in df.columns if "grade" in c or "to" in c), None)
        firm_col = next((c for c in df.columns if "firm" in c), None)

        if grade_col is None:
            return default

        # Filter to lookback window
        cutoff = datetime.now() - timedelta(days=lookback_days)
        if hasattr(df.index, "tz"):
            try:
                df.index = df.index.tz_localize(None)
            except Exception:
                df.index = df.index.tz_convert(None)
        df = df[df.index >= pd.Timestamp(cutoff)]

        if df.empty:
            return default

        # Score all recommendations
        df["_grade_signal"] = df[grade_col].apply(_normalise_grade)

        buy_count = int((df["_grade_signal"] == 1).sum())
        hold_count = int((df["_grade_signal"] == 0).sum())
        sell_count = int((df["_grade_signal"] == -1).sum())
        total = len(df)

        # Weighted score: recency matters (more recent = higher weight)
        weights = np.linspace(0.5, 1.0, len(df))
        weighted_signal = float(np.dot(df["_grade_signal"].values, weights) / weights.sum()) if total > 0 else 0.0

        # Target brokerage signal (only key firms)
        target_signal = 0
        if firm_col:
            target_df = df[df[firm_col].apply(_is_target_brokerage)]
            if not target_df.empty:
                target_signal = int(np.sign(target_df["_grade_signal"].mean()))

        # Derive final signal
        overall_signal = int(np.sign(weighted_signal))

        # Recent actions (last 5)
        recent = []
        for idx, row in df.tail(5).iterrows():
            action = {
                "date": str(idx)[:10],
                "firm": str(row.get(firm_col, "—")) if firm_col else "—",
                "grade": str(row.get(grade_col, "—")),
                "signal": int(row["_grade_signal"]),
            }
            recent.append(action)

        return {
            "signal": overall_signal,
            "score": round(weighted_signal, 3),
            "buy_count": buy_count,
            "hold_count": hold_count,
            "sell_count": sell_count,
            "total": total,
            "target_brokerage_signal": target_signal,
            "recent_actions": list(reversed(recent)),
            "available": True,
        }

    except Exception:
        return default
