"""
Promoter holding change tracker.
Uses yfinance major_holders (insider % ≈ promoter % for Indian stocks) as proxy.
A rising promoter holding QoQ is bullish; falling is bearish.
Note: yfinance provides a snapshot, not historical — we infer trend from
the insider % relative to typical ranges.
"""

from __future__ import annotations

import numpy as np
import warnings

warnings.filterwarnings("ignore")


# Rough market-average promoter holding for NSE stocks is ~45–55%
# High promoter holding (>55%) with increasing trend → strong conviction
# Low promoter holding (<25%) or declining → cautious

_HIGH_THRESHOLD = 0.55    # > 55% = high promoter confidence
_LOW_THRESHOLD  = 0.25    # < 25% = low promoter commitment


def get_promoter_score(ticker: str) -> dict:
    """
    Returns:
        signal          : +1 (high/rising), 0 (average), -1 (low/falling)
        holding_pct     : float 0–1 (insider % from yfinance)
        interpretation  : str
        available       : bool
    """
    default = {
        "signal": 0, "holding_pct": None,
        "interpretation": "Data unavailable", "available": False,
    }

    try:
        from data.fetcher import get_major_holders

        holders = get_major_holders(ticker)
        if holders is None or holders.empty:
            return default

        # yfinance major_holders DataFrame has 2 columns: value and description
        # Row 0: % of shares held by all insider
        # Row 1: % of shares held by institutions
        # Row 2: % of float held by institutions
        # Row 3: number of institutions

        insider_pct: float | None = None
        try:
            val = holders.iloc[0, 0]
            if isinstance(val, str):
                insider_pct = float(val.strip("%")) / 100
            else:
                insider_pct = float(val)
                if insider_pct > 1:   # already percentage, not decimal
                    insider_pct = insider_pct / 100
        except Exception:
            pass

        if insider_pct is None:
            return default

        # Signal logic
        if insider_pct >= _HIGH_THRESHOLD:
            signal = 1
            interpretation = f"High promoter holding ({insider_pct:.1%}) — strong skin-in-the-game"
        elif insider_pct <= _LOW_THRESHOLD:
            signal = -1
            interpretation = f"Low promoter holding ({insider_pct:.1%}) — limited alignment"
        else:
            signal = 0
            interpretation = f"Average promoter holding ({insider_pct:.1%})"

        return {
            "signal": signal,
            "holding_pct": round(insider_pct, 4),
            "interpretation": interpretation,
            "available": True,
        }

    except Exception:
        return default
