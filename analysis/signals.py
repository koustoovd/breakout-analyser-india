"""
Signal generation layer.
Takes the indicator-enriched DataFrame and converts each indicator into
a directional signal: +1 (bullish), 0 (neutral), -1 (bearish).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def _last(series: pd.Series) -> float:
    """Return last non-NaN value from a series, or NaN if all NaN."""
    vals = series.dropna()
    return float(vals.iloc[-1]) if not vals.empty else np.nan


def _prev(series: pd.Series) -> float:
    """Return second-to-last non-NaN value from a series."""
    vals = series.dropna()
    return float(vals.iloc[-2]) if len(vals) >= 2 else np.nan


def _sig(condition) -> int:
    """Convert boolean or comparison to +1/0/-1."""
    try:
        if condition is True or condition == 1:
            return 1
        if condition is False or condition == -1:
            return -1
        return 0
    except Exception:
        return 0


def generate_all_signals(df: pd.DataFrame) -> dict:
    """
    Returns a flat dict of signal_name → int (+1, 0, -1).
    Also returns breakdown by category for scoring.
    Requires df to have been processed by indicators.compute_all_indicators().
    """
    close = df["Close"]
    cmp = _last(close)

    signals: dict[str, int] = {}

    # ── TREND SIGNALS (weight 30%) ────────────────────────────────────────────

    # EMA crossovers
    ema_20 = _last(df["ema_20"])
    ema_50 = _last(df["ema_50"])
    ema_100 = _last(df["ema_100"])
    ema_200 = _last(df["ema_200"])

    signals["ema_20_vs_50"] = _sig(ema_20 > ema_50)
    signals["ema_50_vs_200"] = _sig(ema_50 > ema_200)
    signals["price_vs_ema_200"] = _sig(cmp > ema_200)
    signals["price_vs_ema_50"] = _sig(cmp > ema_50)
    signals["price_vs_ema_20"] = _sig(cmp > ema_20)

    # Golden/Death cross (EMA 50 crossing EMA 200)
    ema_50_prev = _prev(df["ema_50"])
    ema_200_prev = _prev(df["ema_200"])
    if not (np.isnan(ema_50_prev) or np.isnan(ema_200_prev)):
        if ema_50 > ema_200 and ema_50_prev <= ema_200_prev:
            signals["golden_cross"] = 1
        elif ema_50 < ema_200 and ema_50_prev >= ema_200_prev:
            signals["golden_cross"] = -1
        else:
            signals["golden_cross"] = _sig(ema_50 > ema_200)
    else:
        signals["golden_cross"] = 0

    # MACD
    macd = _last(df["macd"])
    macd_sig = _last(df["macd_signal"])
    macd_hist = _last(df["macd_hist"])
    macd_hist_prev = _prev(df["macd_hist"])
    signals["macd_vs_signal"] = _sig(macd > macd_sig)
    signals["macd_histogram"] = _sig(macd_hist > 0)
    signals["macd_hist_momentum"] = _sig(macd_hist > macd_hist_prev) if not np.isnan(macd_hist_prev) else 0
    signals["macd_zero_line"] = _sig(macd > 0)

    # SuperTrend
    st_dir = _last(df["supertrend_dir"])
    signals["supertrend"] = int(st_dir) if not np.isnan(st_dir) else 0

    # ADX & DI
    adx = _last(df["adx"])
    di_plus = _last(df["di_plus"])
    di_minus = _last(df["di_minus"])
    # ADX > 25 = strong trend; signal direction from DI cross
    if not np.isnan(adx) and not np.isnan(di_plus) and not np.isnan(di_minus):
        if adx > 25:
            signals["adx_strength"] = _sig(di_plus > di_minus)
        else:
            signals["adx_strength"] = 0  # weak trend, neutral
        signals["di_cross"] = _sig(di_plus > di_minus)
    else:
        signals["adx_strength"] = 0
        signals["di_cross"] = 0

    # Parabolic SAR
    psar = _last(df["psar"])
    signals["psar"] = _sig(cmp > psar) if not np.isnan(psar) else 0

    # Ichimoku
    ich_a = _last(df["ichimoku_a"])
    ich_b = _last(df["ichimoku_b"])
    ich_base = _last(df["ichimoku_base"])
    ich_conv = _last(df["ichimoku_conv"])
    cloud_top = max(ich_a, ich_b) if not (np.isnan(ich_a) or np.isnan(ich_b)) else np.nan
    cloud_bot = min(ich_a, ich_b) if not (np.isnan(ich_a) or np.isnan(ich_b)) else np.nan
    if not np.isnan(cloud_top):
        signals["ichimoku_cloud"] = 1 if cmp > cloud_top else (-1 if cmp < cloud_bot else 0)
        signals["ichimoku_tk_cross"] = _sig(ich_conv > ich_base) if not (np.isnan(ich_conv) or np.isnan(ich_base)) else 0
    else:
        signals["ichimoku_cloud"] = 0
        signals["ichimoku_tk_cross"] = 0

    # ── MOMENTUM SIGNALS (weight 25%) ─────────────────────────────────────────

    # RSI (14)
    rsi = _last(df["rsi"])
    if not np.isnan(rsi):
        if 50 < rsi < 70:
            signals["rsi"] = 1       # bullish momentum, not overbought
        elif rsi >= 70:
            signals["rsi"] = -1      # overbought
        elif rsi <= 30:
            signals["rsi"] = 1       # oversold → potential bounce
        elif rsi < 50:
            signals["rsi"] = -1      # below midline → bearish
        else:
            signals["rsi"] = 0
        signals["rsi_trend"] = _sig(rsi > 50)
    else:
        signals["rsi"] = 0
        signals["rsi_trend"] = 0

    # Stochastic
    stoch_k = _last(df["stoch_k"])
    stoch_d = _last(df["stoch_d"])
    if not (np.isnan(stoch_k) or np.isnan(stoch_d)):
        k_above_d = stoch_k > stoch_d
        if stoch_k < 20 and k_above_d:
            signals["stochastic"] = 1    # oversold + bullish cross
        elif stoch_k > 80 and not k_above_d:
            signals["stochastic"] = -1   # overbought + bearish cross
        else:
            signals["stochastic"] = _sig(k_above_d and stoch_k > 50)
    else:
        signals["stochastic"] = 0

    # Williams %R
    wr = _last(df["williams_r"])
    if not np.isnan(wr):
        if wr > -20:
            signals["williams_r"] = -1   # overbought
        elif wr < -80:
            signals["williams_r"] = 1    # oversold
        else:
            signals["williams_r"] = _sig(wr > -50)
    else:
        signals["williams_r"] = 0

    # CCI
    cci = _last(df["cci"])
    if not np.isnan(cci):
        if cci > 100:
            signals["cci"] = 1
        elif cci < -100:
            signals["cci"] = -1
        else:
            signals["cci"] = _sig(cci > 0)
    else:
        signals["cci"] = 0

    # ROC
    roc = _last(df["roc"])
    signals["roc"] = _sig(roc > 0) if not np.isnan(roc) else 0

    # MFI
    mfi = _last(df["mfi"])
    if not np.isnan(mfi):
        if mfi > 80:
            signals["mfi"] = -1
        elif mfi < 20:
            signals["mfi"] = 1
        else:
            signals["mfi"] = _sig(mfi > 50)
    else:
        signals["mfi"] = 0

    # ── VOLUME SIGNALS (weight 25%) ───────────────────────────────────────────

    # OBV trend (compare to its EMA)
    obv = _last(df["obv"])
    obv_ema = _last(df["obv_ema"])
    signals["obv_vs_ema"] = _sig(obv > obv_ema) if not (np.isnan(obv) or np.isnan(obv_ema)) else 0

    # OBV momentum (rising vs falling)
    obv_prev = _prev(df["obv"])
    signals["obv_momentum"] = _sig(obv > obv_prev) if not np.isnan(obv_prev) else 0

    # Chaikin Money Flow
    cmf = _last(df["cmf"])
    if not np.isnan(cmf):
        if cmf > 0.05:
            signals["cmf"] = 1
        elif cmf < -0.05:
            signals["cmf"] = -1
        else:
            signals["cmf"] = 0
    else:
        signals["cmf"] = 0

    # Volume spike vs 20-day average
    vol_ratio = _last(df["vol_ratio"])
    price_up = cmp > _prev(close)
    if not np.isnan(vol_ratio):
        if vol_ratio > 1.5 and price_up:
            signals["volume_spike"] = 1
        elif vol_ratio > 1.5 and not price_up:
            signals["volume_spike"] = -1
        elif vol_ratio > 1.2:
            signals["volume_spike"] = _sig(price_up)
        else:
            signals["volume_spike"] = 0
    else:
        signals["volume_spike"] = 0

    # Price vs rolling VWAP
    vwap = _last(df["vwap_20"])
    signals["price_vs_vwap"] = _sig(cmp > vwap) if not np.isnan(vwap) else 0

    # ── VOLATILITY SIGNALS (weight 10%) ───────────────────────────────────────

    # Bollinger Band position
    bb_upper = _last(df["bb_upper"])
    bb_lower = _last(df["bb_lower"])
    bb_mid = _last(df["bb_mid"])
    bb_pct_b = _last(df["bb_pct_b"])
    bb_width = _last(df["bb_width"])
    bb_width_prev = df["bb_width"].dropna()
    bb_width_avg = float(bb_width_prev.tail(20).mean()) if len(bb_width_prev) >= 20 else np.nan

    signals["bb_position"] = _sig(cmp > bb_mid) if not np.isnan(bb_mid) else 0
    if not np.isnan(bb_pct_b):
        if bb_pct_b > 1.0:
            signals["bb_breakout"] = 1   # price above upper band = breakout
        elif bb_pct_b < 0.0:
            signals["bb_breakout"] = -1  # price below lower band = breakdown
        else:
            signals["bb_breakout"] = _sig(bb_pct_b > 0.5)
    else:
        signals["bb_breakout"] = 0

    # BB Squeeze firing
    is_squeeze = bool(_last(df["bb_squeeze"].astype(float)) == 1)
    squeeze_prev = df["bb_squeeze"].astype(float)
    was_squeeze = len(squeeze_prev) > 5 and squeeze_prev.iloc[-6:-1].mean() > 0.6
    if was_squeeze and not is_squeeze:
        # Squeeze just fired — direction determined by price vs BB mid
        signals["bb_squeeze_break"] = _sig(cmp > bb_mid) if not np.isnan(bb_mid) else 0
    elif is_squeeze:
        signals["bb_squeeze_break"] = 0  # building, no directional signal yet
    else:
        signals["bb_squeeze_break"] = 0

    # ATR expansion (expanding volatility = potential breakout)
    atr = _last(df["atr"])
    atr_series = df["atr"].dropna()
    atr_avg = float(atr_series.tail(20).mean()) if len(atr_series) >= 20 else np.nan
    signals["atr_expansion"] = _sig(atr > atr_avg) if not np.isnan(atr_avg) else 0

    # ── SUPPORT / RESISTANCE SIGNALS (weight 10%) ────────────────────────────

    # 52-week proximity
    pct_from_52h = _last(df["pct_from_52w_high"])
    pct_from_52l = _last(df["pct_from_52w_low"])
    if not np.isnan(pct_from_52h):
        if pct_from_52h > -3:          # within 3% of 52w high
            signals["near_52w_high"] = 1
        elif pct_from_52l < 10:         # within 10% of 52w low
            signals["near_52w_high"] = -1
        else:
            signals["near_52w_high"] = 0
    else:
        signals["near_52w_high"] = 0

    # All signals packaged with category labels
    category_signals = {
        "trend": {
            "ema_20_vs_50": signals["ema_20_vs_50"],
            "ema_50_vs_200": signals["ema_50_vs_200"],
            "price_vs_ema_200": signals["price_vs_ema_200"],
            "price_vs_ema_50": signals["price_vs_ema_50"],
            "golden_cross": signals["golden_cross"],
            "macd_vs_signal": signals["macd_vs_signal"],
            "macd_histogram": signals["macd_histogram"],
            "macd_hist_momentum": signals["macd_hist_momentum"],
            "supertrend": signals["supertrend"],
            "adx_strength": signals["adx_strength"],
            "di_cross": signals["di_cross"],
            "psar": signals["psar"],
            "ichimoku_cloud": signals["ichimoku_cloud"],
        },
        "momentum": {
            "rsi": signals["rsi"],
            "rsi_trend": signals["rsi_trend"],
            "stochastic": signals["stochastic"],
            "williams_r": signals["williams_r"],
            "cci": signals["cci"],
            "roc": signals["roc"],
            "mfi": signals["mfi"],
        },
        "volume": {
            "obv_vs_ema": signals["obv_vs_ema"],
            "obv_momentum": signals["obv_momentum"],
            "cmf": signals["cmf"],
            "volume_spike": signals["volume_spike"],
            "price_vs_vwap": signals["price_vs_vwap"],
        },
        "volatility": {
            "bb_position": signals["bb_position"],
            "bb_breakout": signals["bb_breakout"],
            "bb_squeeze_break": signals["bb_squeeze_break"],
            "atr_expansion": signals["atr_expansion"],
        },
        "sr": {
            "near_52w_high": signals["near_52w_high"],
        },
    }

    return {
        "all_signals": signals,
        "by_category": category_signals,
        "raw_values": {
            "rsi": rsi, "macd": macd, "macd_hist": macd_hist,
            "adx": adx, "di_plus": di_plus, "di_minus": di_minus,
            "stoch_k": stoch_k, "stoch_d": stoch_d,
            "cci": cci, "roc": roc, "mfi": mfi,
            "williams_r": wr, "cmf": cmf, "obv": obv,
            "vol_ratio": vol_ratio, "atr": atr,
            "bb_pct_b": bb_pct_b, "bb_width": bb_width,
            "pct_from_52w_high": pct_from_52h,
            "pct_from_52w_low": pct_from_52l,
            "supertrend_dir": int(st_dir) if not np.isnan(st_dir) else 0,
            "ema_20": ema_20, "ema_50": ema_50, "ema_200": ema_200,
        },
    }
