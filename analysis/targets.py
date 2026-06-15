"""
Price target and stop-loss calculation engine.
Uses ATR, Fibonacci extensions, and nearest S/R levels to compute
multi-level targets and risk/reward ratios.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _safe(val, fallback=0.0) -> float:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return fallback
    return float(val)


def calculate_targets(
    df: pd.DataFrame,
    direction: int,          # +1 bullish, -1 bearish, 0 neutral
    sr_levels: dict,
    atr_sl_mult: float = 1.0,
    atr_t1_mult: float = 1.5,
    atr_t2_mult: float = 2.5,
) -> dict:
    """
    Calculate SL, T1, T2, T3 based on direction.

    Strategy:
    - Stop Loss: ATR-based OR nearest S/R level (whichever is tighter)
    - T1 (conservative): ATR × 1.5 extension
    - T2 (moderate): nearest S/R above/below
    - T3 (aggressive): Fibonacci 1.272× extension of swing range

    Returns a dict with all levels and risk:reward ratios.
    """
    cmp = _safe(sr_levels.get("cmp"), float(df["Close"].iloc[-1]))

    atr_series = df["atr"].dropna() if "atr" in df.columns else pd.Series(dtype=float)
    atr = _safe(atr_series.iloc[-1] if not atr_series.empty else np.nan, cmp * 0.02)

    fib = sr_levels.get("fibonacci", {})
    swing_high = _safe(fib.get("swing_high"), cmp * 1.10)
    swing_low = _safe(fib.get("swing_low"), cmp * 0.90)
    swing_range = swing_high - swing_low

    nearest_support = _safe(sr_levels.get("nearest_support"), cmp - 2 * atr)
    nearest_resistance = _safe(sr_levels.get("nearest_resistance"), cmp + 2 * atr)

    if direction == 1:  # Bullish
        # Stop loss: just below nearest support or ATR-based, whichever is higher (tighter)
        sl_atr = cmp - atr_sl_mult * atr
        sl_support = nearest_support * 0.995   # 0.5% below nearest support
        stop_loss = max(sl_atr, sl_support)

        # Risk per unit
        risk = max(cmp - stop_loss, atr * 0.5)

        # Targets
        t1 = cmp + atr_t1_mult * atr
        t2 = nearest_resistance if nearest_resistance > t1 else cmp + atr_t2_mult * atr
        t3 = cmp + 1.272 * swing_range  # Fib extension

        # Ensure targets are ascending and above CMP
        t1 = max(t1, cmp * 1.01)
        t2 = max(t2, t1 * 1.01)
        t3 = max(t3, t2 * 1.01)

        direction_label = "Bullish"

    elif direction == -1:  # Bearish
        sl_atr = cmp + atr_sl_mult * atr
        sl_resistance = nearest_resistance * 1.005
        stop_loss = min(sl_atr, sl_resistance)

        risk = max(stop_loss - cmp, atr * 0.5)

        t1 = cmp - atr_t1_mult * atr
        t2 = nearest_support if nearest_support < t1 else cmp - atr_t2_mult * atr
        t3 = cmp - 1.272 * swing_range

        t1 = min(t1, cmp * 0.99)
        t2 = min(t2, t1 * 0.99)
        t3 = min(t3, t2 * 0.99)

        direction_label = "Bearish"

    else:
        # Neutral — provide symmetric levels
        stop_loss = cmp - atr
        t1 = cmp + atr
        t2 = cmp + 2 * atr
        t3 = cmp + 3 * atr
        risk = atr
        direction_label = "Neutral"

    # Risk:reward
    def rr(target: float) -> float:
        reward = abs(target - cmp)
        return round(reward / risk, 2) if risk > 0 else 0.0

    return {
        "direction": direction_label,
        "cmp": round(cmp, 2),
        "stop_loss": round(stop_loss, 2),
        "target_1": round(t1, 2),
        "target_2": round(t2, 2),
        "target_3": round(t3, 2),
        "risk_per_unit": round(risk, 2),
        "rr_t1": rr(t1),
        "rr_t2": rr(t2),
        "rr_t3": rr(t3),
        "atr": round(atr, 2),
        "sl_pct": round(abs(cmp - stop_loss) / cmp * 100, 2),
        "t1_pct": round(abs(t1 - cmp) / cmp * 100, 2),
        "t2_pct": round(abs(t2 - cmp) / cmp * 100, 2),
        "t3_pct": round(abs(t3 - cmp) / cmp * 100, 2),
    }
