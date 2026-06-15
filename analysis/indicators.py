"""
Technical indicator computation engine.
Adds all indicator columns to the OHLCV DataFrame in-place and returns it.
Uses the `ta` library for standard indicators + custom SuperTrend implementation.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import ta
from ta.momentum import (
    RSIIndicator, StochasticOscillator, WilliamsRIndicator,
    ROCIndicator, AwesomeOscillatorIndicator,
)
from ta.trend import (
    EMAIndicator, MACD, ADXIndicator, CCIIndicator, PSARIndicator,
    IchimokuIndicator,
)
from ta.volatility import (
    BollingerBands, AverageTrueRange, KeltnerChannel,
)
from ta.volume import (
    OnBalanceVolumeIndicator, ChaikinMoneyFlowIndicator,
    MFIIndicator,
)


# ─── SuperTrend (not in ta library) ─────────────────────────────────────────

def _supertrend(
    high: pd.Series, low: pd.Series, close: pd.Series,
    period: int = 10, multiplier: float = 3.0
) -> tuple[pd.Series, pd.Series]:
    """
    Returns (supertrend_line, direction) where direction=1 is bullish, -1 bearish.
    Uses ATR-based bands; iterative because each bar depends on prior bar's state.
    """
    atr = AverageTrueRange(high=high, low=low, close=close, window=period).average_true_range()
    hl2 = (high + low) / 2.0

    basic_upper = (hl2 + multiplier * atr).values
    basic_lower = (hl2 - multiplier * atr).values
    close_arr = close.values
    n = len(close_arr)

    final_upper = basic_upper.copy()
    final_lower = basic_lower.copy()

    for i in range(1, n):
        fu_prev = final_upper[i - 1]
        fl_prev = final_lower[i - 1]
        final_upper[i] = basic_upper[i] if (basic_upper[i] < fu_prev or close_arr[i - 1] > fu_prev) else fu_prev
        final_lower[i] = basic_lower[i] if (basic_lower[i] > fl_prev or close_arr[i - 1] < fl_prev) else fl_prev

    direction = np.zeros(n, dtype=int)
    supertrend = np.full(n, np.nan)
    direction[0] = 1

    for i in range(1, n):
        if close_arr[i] > final_upper[i - 1]:
            direction[i] = 1
        elif close_arr[i] < final_lower[i - 1]:
            direction[i] = -1
        else:
            direction[i] = direction[i - 1]
        supertrend[i] = final_lower[i] if direction[i] == 1 else final_upper[i]

    return (
        pd.Series(supertrend, index=close.index, name="supertrend"),
        pd.Series(direction, index=close.index, name="supertrend_dir"),
    )


# ─── Rolling VWAP (daily chart proxy) ────────────────────────────────────────

def _rolling_vwap(df: pd.DataFrame, window: int = 20) -> pd.Series:
    tp = (df["High"] + df["Low"] + df["Close"]) / 3.0
    vol = df["Volume"].replace(0, np.nan)
    return (tp * vol).rolling(window).sum() / vol.rolling(window).sum()


# ─── Main computation function ────────────────────────────────────────────────

def compute_all_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Takes a raw OHLCV DataFrame (High, Low, Close, Open, Volume columns).
    Returns the same DataFrame augmented with all indicator columns.
    Drops rows where all indicators are NaN (warm-up period).
    """
    df = df.copy()
    high = df["High"]
    low = df["Low"]
    close = df["Close"]
    volume = df["Volume"]

    # ── EMAs ─────────────────────────────────────────────────────────────────
    for w in [9, 20, 50, 100, 200]:
        df[f"ema_{w}"] = EMAIndicator(close=close, window=w).ema_indicator()

    # ── MACD ─────────────────────────────────────────────────────────────────
    macd_obj = MACD(close=close, window_slow=26, window_fast=12, window_sign=9)
    df["macd"] = macd_obj.macd()
    df["macd_signal"] = macd_obj.macd_signal()
    df["macd_hist"] = macd_obj.macd_diff()

    # ── RSI ───────────────────────────────────────────────────────────────────
    df["rsi"] = RSIIndicator(close=close, window=14).rsi()

    # ── Stochastic ────────────────────────────────────────────────────────────
    stoch = StochasticOscillator(high=high, low=low, close=close, window=14, smooth_window=3)
    df["stoch_k"] = stoch.stoch()
    df["stoch_d"] = stoch.stoch_signal()

    # ── Williams %R ───────────────────────────────────────────────────────────
    df["williams_r"] = WilliamsRIndicator(high=high, low=low, close=close, lbp=14).williams_r()

    # ── CCI ───────────────────────────────────────────────────────────────────
    df["cci"] = CCIIndicator(high=high, low=low, close=close, window=20).cci()

    # ── ROC ───────────────────────────────────────────────────────────────────
    df["roc"] = ROCIndicator(close=close, window=12).roc()

    # ── Bollinger Bands ───────────────────────────────────────────────────────
    bb = BollingerBands(close=close, window=20, window_dev=2)
    df["bb_upper"] = bb.bollinger_hband()
    df["bb_mid"] = bb.bollinger_mavg()
    df["bb_lower"] = bb.bollinger_lband()
    df["bb_pct_b"] = bb.bollinger_pband()
    df["bb_width"] = bb.bollinger_wband()

    # ── ATR ───────────────────────────────────────────────────────────────────
    df["atr"] = AverageTrueRange(high=high, low=low, close=close, window=14).average_true_range()
    df["atr_pct"] = df["atr"] / close * 100

    # ── Keltner Channels ──────────────────────────────────────────────────────
    kc = KeltnerChannel(high=high, low=low, close=close, window=20, window_atr=10)
    df["kc_upper"] = kc.keltner_channel_hband()
    df["kc_lower"] = kc.keltner_channel_lband()
    df["kc_mid"] = kc.keltner_channel_mband()

    # ── SuperTrend ────────────────────────────────────────────────────────────
    df["supertrend"], df["supertrend_dir"] = _supertrend(high, low, close, period=10, multiplier=3.0)

    # ── ADX + DI ─────────────────────────────────────────────────────────────
    adx_obj = ADXIndicator(high=high, low=low, close=close, window=14)
    df["adx"] = adx_obj.adx()
    df["di_plus"] = adx_obj.adx_pos()
    df["di_minus"] = adx_obj.adx_neg()

    # ── Parabolic SAR ─────────────────────────────────────────────────────────
    psar = PSARIndicator(high=high, low=low, close=close)
    df["psar"] = psar.psar()
    df["psar_up"] = psar.psar_up()
    df["psar_down"] = psar.psar_down()

    # ── OBV ───────────────────────────────────────────────────────────────────
    df["obv"] = OnBalanceVolumeIndicator(close=close, volume=volume).on_balance_volume()
    df["obv_ema"] = EMAIndicator(close=df["obv"], window=20).ema_indicator()

    # ── Chaikin Money Flow ────────────────────────────────────────────────────
    df["cmf"] = ChaikinMoneyFlowIndicator(
        high=high, low=low, close=close, volume=volume, window=20
    ).chaikin_money_flow()

    # ── MFI (Money Flow Index) ────────────────────────────────────────────────
    df["mfi"] = MFIIndicator(
        high=high, low=low, close=close, volume=volume, window=14
    ).money_flow_index()

    # ── Rolling VWAP ─────────────────────────────────────────────────────────
    df["vwap_20"] = _rolling_vwap(df, window=20)

    # ── Volume metrics ────────────────────────────────────────────────────────
    df["vol_sma_20"] = volume.rolling(20).mean()
    df["vol_ratio"] = volume / df["vol_sma_20"]

    # ── BB Squeeze: True when BB is inside Keltner Channel ───────────────────
    df["bb_squeeze"] = (df["bb_upper"] < df["kc_upper"]) & (df["bb_lower"] > df["kc_lower"])

    # ── 52-week high/low ──────────────────────────────────────────────────────
    df["high_52w"] = high.rolling(252, min_periods=50).max()
    df["low_52w"] = low.rolling(252, min_periods=50).min()
    df["pct_from_52w_high"] = (close - df["high_52w"]) / df["high_52w"] * 100
    df["pct_from_52w_low"] = (close - df["low_52w"]) / df["low_52w"] * 100

    # ── Ichimoku (for additional trend context) ───────────────────────────────
    ich = IchimokuIndicator(high=high, low=low, window1=9, window2=26, window3=52)
    df["ichimoku_a"] = ich.ichimoku_a()
    df["ichimoku_b"] = ich.ichimoku_b()
    df["ichimoku_base"] = ich.ichimoku_base_line()
    df["ichimoku_conv"] = ich.ichimoku_conversion_line()

    return df
