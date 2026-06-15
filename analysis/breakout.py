"""
Composite breakout scoring engine.
Orchestrates indicators → signals → technical score → targets → institutional boost.
Returns a single comprehensive result dict per ticker.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from analysis.indicators import compute_all_indicators
from analysis.signals import generate_all_signals
from analysis.support_resistance import get_all_levels
from analysis.targets import calculate_targets


# ── Category weights (must sum to 1.0) ───────────────────────────────────────
CATEGORY_WEIGHTS = {
    "trend":      0.30,
    "momentum":   0.25,
    "volume":     0.25,
    "volatility": 0.10,
    "sr":         0.10,
}

# ── Final score split ─────────────────────────────────────────────────────────
TECH_WEIGHT = 0.70         # Technical score contribution
INST_WEIGHT = 0.30         # Institutional score contribution


def _category_score(signals: dict[str, int]) -> float:
    """Average signal value for a category → scaled to -100..+100."""
    if not signals:
        return 0.0
    vals = [v for v in signals.values() if v in (-1, 0, 1)]
    return (sum(vals) / len(vals)) * 100 if vals else 0.0


def compute_technical_score(signal_result: dict) -> tuple[float, dict]:
    """
    Returns (composite_score, category_breakdown) where composite_score ∈ [-100, +100].
    """
    by_cat = signal_result["by_category"]
    breakdown: dict[str, float] = {}
    composite = 0.0

    for cat, weight in CATEGORY_WEIGHTS.items():
        cat_signals = by_cat.get(cat, {})
        score = _category_score(cat_signals)
        breakdown[cat] = round(score, 1)
        composite += weight * score

    return round(composite, 2), breakdown


def institutional_boost(inst_score: dict | None) -> tuple[float, dict]:
    """
    Converts institutional signals to a score in [-100, +100].
    Returns (score, detail_dict).
    Gracefully returns (0, {}) if data unavailable.
    """
    if not inst_score:
        return 0.0, {"available": False}

    # Weights within institutional score
    weights = {"analyst": 0.40, "fii": 0.30, "dii": 0.15, "promoter": 0.15}
    signals_map = {
        "analyst":  inst_score.get("analyst_signal", 0),
        "fii":      inst_score.get("fii_signal", 0),
        "dii":      inst_score.get("dii_signal", 0),
        "promoter": inst_score.get("promoter_signal", 0),
    }
    score = sum(weights[k] * signals_map[k] * 100 for k in weights)
    return round(score, 2), {**signals_map, "available": True, "raw_score": round(score, 2)}


def derive_direction(tech_score: float) -> int:
    """Map technical score to a direction integer for target calculation."""
    if tech_score > 20:
        return 1
    if tech_score < -20:
        return -1
    return 0


def get_verdict(final_score: float) -> str:
    if final_score >= 60:
        return "Strong Bullish"
    if final_score >= 30:
        return "Mild Bullish"
    if final_score >= 10:
        return "Weak Bullish"
    if final_score <= -60:
        return "Strong Bearish"
    if final_score <= -30:
        return "Mild Bearish"
    if final_score <= -10:
        return "Weak Bearish"
    return "Neutral"


def compute_breakout_score(
    df: pd.DataFrame,
    ticker: str,
    display_name: str = "",
    institutional_data: dict | None = None,
) -> dict:
    """
    Full pipeline: raw OHLCV → comprehensive breakout result dict.

    Parameters
    ----------
    df                  : Raw OHLCV DataFrame (yfinance output)
    ticker              : e.g. "RELIANCE.NS"
    display_name        : Human-readable name
    institutional_data  : Optional dict from institutional layer

    Returns
    -------
    Comprehensive dict with scores, signals, targets, and metadata.
    """
    if df is None or df.empty or len(df) < 50:
        return {"ticker": ticker, "error": "Insufficient data", "final_score": 0}

    try:
        # 1. Compute indicators
        df_ind = compute_all_indicators(df)

        # 2. Generate signals
        sig_result = generate_all_signals(df_ind)

        # 3. Technical score
        tech_score, cat_breakdown = compute_technical_score(sig_result)

        # 4. Institutional boost
        inst_score, inst_detail = institutional_boost(institutional_data)

        # 5. Final composite score
        final_score = round(TECH_WEIGHT * tech_score + INST_WEIGHT * inst_score, 2)

        # 6. Confidence (0–100): absolute value of final score
        confidence = round(min(abs(final_score), 100), 1)

        # 7. S/R levels
        sr = get_all_levels(df_ind)

        # 8. Targets
        direction = derive_direction(tech_score)
        targets = calculate_targets(df_ind, direction, sr)

        # 9. CMP and recent prices for sparkline
        cmp = float(df["Close"].iloc[-1])
        price_history = df["Close"].tail(30).tolist()
        raw_vals = sig_result["raw_values"]

        return {
            # Identity
            "ticker": ticker,
            "name": display_name or ticker.replace(".NS", ""),
            "cmp": round(cmp, 2),

            # Scores
            "technical_score": tech_score,
            "trend_score": cat_breakdown.get("trend", 0),
            "momentum_score": cat_breakdown.get("momentum", 0),
            "volume_score": cat_breakdown.get("volume", 0),
            "volatility_score": cat_breakdown.get("volatility", 0),
            "sr_score": cat_breakdown.get("sr", 0),
            "institutional_score": inst_score,
            "institutional_detail": inst_detail,
            "final_score": final_score,
            "confidence": confidence,
            "verdict": get_verdict(final_score),

            # Signals
            "signals": sig_result["all_signals"],
            "signals_by_category": sig_result["by_category"],
            "raw_values": raw_vals,

            # Targets
            "direction": targets["direction"],
            "stop_loss": targets["stop_loss"],
            "target_1": targets["target_1"],
            "target_2": targets["target_2"],
            "target_3": targets["target_3"],
            "rr_t1": targets["rr_t1"],
            "rr_t2": targets["rr_t2"],
            "rr_t3": targets["rr_t3"],
            "sl_pct": targets["sl_pct"],
            "t1_pct": targets["t1_pct"],
            "t2_pct": targets["t2_pct"],
            "atr": targets["atr"],

            # S/R
            "sr_levels": sr,

            # Sparkline
            "price_history": price_history,

            # Indicator DataFrame (for charts — callers may use or discard)
            "_df": df_ind,
        }

    except Exception as e:
        return {
            "ticker": ticker,
            "name": display_name or ticker.replace(".NS", ""),
            "error": str(e),
            "final_score": 0,
            "confidence": 0,
            "verdict": "Error",
        }


def scan_index(
    ticker_name_pairs: list[tuple[str, str]],
    period: str = "1y",
    progress_callback=None,
) -> list[dict]:
    """
    Scan all tickers in an index. Returns list of result dicts sorted by final_score.
    progress_callback(i, total, ticker) is called after each ticker if provided.
    """
    from data.fetcher import fetch_multiple
    from institutional.analyst import get_analyst_score
    from institutional.fii_dii import get_fii_dii_score
    from institutional.promoter import get_promoter_score

    tickers = tuple(t for t, _ in ticker_name_pairs)
    name_map = {t: n for t, n in ticker_name_pairs}

    # Batch-fetch all OHLCV
    ohlcv_map = fetch_multiple(tickers, period=period)

    results: list[dict] = []
    total = len(ticker_name_pairs)

    for i, (ticker, name) in enumerate(ticker_name_pairs):
        if progress_callback:
            progress_callback(i, total, ticker)

        df = ohlcv_map.get(ticker)
        if df is None or df.empty:
            continue

        # Institutional data (fetched per-ticker; fail gracefully)
        inst_data: dict | None = None
        try:
            analyst = get_analyst_score(ticker)
            fii_dii = get_fii_dii_score(ticker)
            promoter = get_promoter_score(ticker)
            inst_data = {
                "analyst_signal": analyst.get("signal", 0),
                "fii_signal": fii_dii.get("fii_signal", 0),
                "dii_signal": fii_dii.get("dii_signal", 0),
                "promoter_signal": promoter.get("signal", 0),
                "analyst_detail": analyst,
                "fii_dii_detail": fii_dii,
                "promoter_detail": promoter,
            }
        except Exception:
            pass

        result = compute_breakout_score(df, ticker, name, inst_data)
        results.append(result)

    if progress_callback:
        progress_callback(total, total, "Done")

    # Sort by absolute final score descending (strongest signals first)
    results.sort(key=lambda r: abs(r.get("final_score", 0)), reverse=True)
    return results
