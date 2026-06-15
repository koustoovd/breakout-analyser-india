"""
Support and Resistance level engine.
Combines Pivot Points, Fibonacci retracements, and swing high/low detection.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.signal import argrelextrema


# ─── Pivot Points ─────────────────────────────────────────────────────────────

def calculate_pivot_points(df: pd.DataFrame) -> dict:
    """Classic daily pivot points from the most recent completed session."""
    last = df.iloc[-2] if len(df) > 1 else df.iloc[-1]
    h, l, c = float(last["High"]), float(last["Low"]), float(last["Close"])
    p = (h + l + c) / 3.0
    return {
        "pivot": round(p, 2),
        "r1": round(2 * p - l, 2),
        "r2": round(p + (h - l), 2),
        "r3": round(h + 2 * (p - l), 2),
        "s1": round(2 * p - h, 2),
        "s2": round(p - (h - l), 2),
        "s3": round(l - 2 * (h - p), 2),
    }


# ─── Fibonacci Levels ─────────────────────────────────────────────────────────

def calculate_fibonacci_levels(df: pd.DataFrame, lookback: int = 60) -> dict:
    """
    Fibonacci retracement from the dominant swing (high/low) over `lookback` bars.
    Returns both retracement and extension levels.
    """
    recent = df.tail(lookback)
    swing_high = float(recent["High"].max())
    swing_low = float(recent["Low"].min())
    diff = swing_high - swing_low

    current_close = float(df["Close"].iloc[-1])
    # Determine trend direction for retracement labelling
    is_uptrend = current_close > (swing_high + swing_low) / 2

    levels: dict[str, float] = {}
    fib_ratios = {
        "0.0": 0.0, "23.6%": 0.236, "38.2%": 0.382,
        "50.0%": 0.500, "61.8%": 0.618, "78.6%": 0.786, "100%": 1.0,
    }
    ext_ratios = {"127.2%": 1.272, "161.8%": 1.618, "261.8%": 2.618}

    for label, ratio in fib_ratios.items():
        if is_uptrend:
            levels[f"fib_ret_{label}"] = round(swing_high - ratio * diff, 2)
        else:
            levels[f"fib_ret_{label}"] = round(swing_low + ratio * diff, 2)

    for label, ratio in ext_ratios.items():
        if is_uptrend:
            levels[f"fib_ext_{label}"] = round(swing_high + (ratio - 1.0) * diff, 2)
        else:
            levels[f"fib_ext_{label}"] = round(swing_low - (ratio - 1.0) * diff, 2)

    return {
        "swing_high": round(swing_high, 2),
        "swing_low": round(swing_low, 2),
        "is_uptrend": is_uptrend,
        **levels,
    }


# ─── Swing High / Low Detection ───────────────────────────────────────────────

def find_swing_levels(
    df: pd.DataFrame, order: int = 5, min_levels: int = 3
) -> tuple[list[float], list[float]]:
    """
    Detects local swing highs (resistance) and lows (support) using scipy.
    `order` = number of bars on each side required to qualify as a local extremum.
    Returns (supports, resistances) sorted ascending.
    """
    high_arr = df["High"].values
    low_arr = df["Low"].values

    high_idx = argrelextrema(high_arr, np.greater_equal, order=order)[0]
    low_idx = argrelextrema(low_arr, np.less_equal, order=order)[0]

    resistances = sorted(set(round(float(high_arr[i]), 2) for i in high_idx))
    supports = sorted(set(round(float(low_arr[i]), 2) for i in low_idx))

    # Keep only the most recent significant levels (last 40 bars get priority)
    recent_cutoff = len(df) - 40
    def recency_weight(idx_list, arr):
        vals = [(arr[i], i) for i in idx_list]
        vals.sort(key=lambda x: -x[1])  # most recent first
        return [v for v, _ in vals]

    resistances_weighted = recency_weight(list(high_idx), high_arr)
    supports_weighted = recency_weight(list(low_idx), low_arr)

    # Cluster nearby levels (within 0.5% of each other → keep strongest)
    def cluster(levels: list[float], pct: float = 0.005) -> list[float]:
        if not levels:
            return []
        clustered: list[float] = [levels[0]]
        for lvl in levels[1:]:
            if abs(lvl - clustered[-1]) / max(clustered[-1], 1) > pct:
                clustered.append(lvl)
        return clustered

    supports_final = cluster(sorted(supports_weighted))[:10]
    resistances_final = cluster(sorted(resistances_weighted, reverse=True))[:10]

    return sorted(supports_final), sorted(resistances_final)


# ─── Combined S/R Aggregator ──────────────────────────────────────────────────

def get_all_levels(df: pd.DataFrame) -> dict:
    """
    Returns a unified dict of all support/resistance levels:
    - Pivot points (classic)
    - Fibonacci retracement/extension
    - Swing highs/lows
    - 52-week high/low
    """
    pivot = calculate_pivot_points(df)
    fib = calculate_fibonacci_levels(df)
    supports, resistances = find_swing_levels(df)

    close = float(df["Close"].iloc[-1])
    high_52w = float(df["High"].rolling(252, min_periods=50).max().iloc[-1])
    low_52w = float(df["Low"].rolling(252, min_periods=50).min().iloc[-1])

    # Nearest support below CMP and nearest resistance above CMP
    supports_below = [s for s in supports if s < close]
    resistances_above = [r for r in resistances if r > close]

    nearest_support = max(supports_below) if supports_below else low_52w
    nearest_resistance = min(resistances_above) if resistances_above else high_52w

    return {
        "cmp": round(close, 2),
        "pivot_points": pivot,
        "fibonacci": fib,
        "swing_supports": supports,
        "swing_resistances": resistances,
        "nearest_support": round(nearest_support, 2),
        "nearest_resistance": round(nearest_resistance, 2),
        "52w_high": round(high_52w, 2),
        "52w_low": round(low_52w, 2),
        "pct_from_52w_high": round((close - high_52w) / high_52w * 100, 2),
        "pct_from_52w_low": round((close - low_52w) / low_52w * 100, 2),
    }


def nearest_levels_from_price(price: float, sr: dict) -> tuple[float, float]:
    """Return (nearest_support_below, nearest_resistance_above) from a full sr dict."""
    all_supports = sr.get("swing_supports", []) + [
        sr["pivot_points"].get("s1", price * 0.97),
        sr["pivot_points"].get("s2", price * 0.94),
        sr.get("52w_low", price * 0.85),
    ]
    all_resistances = sr.get("swing_resistances", []) + [
        sr["pivot_points"].get("r1", price * 1.03),
        sr["pivot_points"].get("r2", price * 1.06),
        sr.get("52w_high", price * 1.15),
    ]

    supports_below = [s for s in all_supports if s < price]
    resistances_above = [r for r in all_resistances if r > price]

    support = max(supports_below) if supports_below else price * 0.95
    resistance = min(resistances_above) if resistances_above else price * 1.05

    return round(support, 2), round(resistance, 2)
