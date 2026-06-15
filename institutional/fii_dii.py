"""
FII / DII flow fetcher.
Primary: nsepython for NSE India FII/DII data.
Fallback: yfinance institutional holders trend as proxy.
Returns directional signals: +1 (net buying), 0 (neutral), -1 (net selling).
"""

from __future__ import annotations

import warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

_NSE_AVAILABLE: bool | None = None   # Cached availability flag


def _check_nse() -> bool:
    global _NSE_AVAILABLE
    if _NSE_AVAILABLE is not None:
        return _NSE_AVAILABLE
    try:
        import nsepython  # noqa: F401
        _NSE_AVAILABLE = True
    except ImportError:
        _NSE_AVAILABLE = False
    return _NSE_AVAILABLE


def _get_fii_dii_from_nse() -> dict | None:
    """Try to fetch aggregate FII/DII data from NSE via nsepython."""
    try:
        import nsepython as nse
        # nsepython exposes fii_dii_data() for aggregate market flows
        data = nse.fii_dii_data()
        if data is None:
            return None

        df = pd.DataFrame(data) if not isinstance(data, pd.DataFrame) else data
        df.columns = [str(c).lower().replace(" ", "_") for c in df.columns]

        # Identify FII and DII net columns
        fii_col = next((c for c in df.columns if "fii" in c and "net" in c), None)
        dii_col = next((c for c in df.columns if "dii" in c and "net" in c), None)

        if fii_col is None:
            fii_col = next((c for c in df.columns if "fii" in c), None)
        if dii_col is None:
            dii_col = next((c for c in df.columns if "dii" in c), None)

        if fii_col is None or dii_col is None:
            return None

        recent = df.head(10)  # Most recent sessions first
        fii_net = pd.to_numeric(recent[fii_col], errors="coerce").sum()
        dii_net = pd.to_numeric(recent[dii_col], errors="coerce").sum()

        return {
            "fii_net": float(fii_net),
            "dii_net": float(dii_net),
            "sessions_used": int(len(recent)),
            "source": "nsepython",
        }
    except Exception:
        return None


def _get_institutional_trend_from_yf(ticker: str) -> dict | None:
    """
    Fallback: use yfinance institutional holders change as DII/FII proxy.
    Positive change in institutional holding → net buying signal.
    """
    try:
        from data.fetcher import get_institutional_holders, get_major_holders

        inst = get_institutional_holders(ticker)
        major = get_major_holders(ticker)

        if inst is None and major is None:
            return None

        # Use % held by institutions as proxy for combined FII+DII
        inst_pct = 0.0
        if major is not None and not major.empty:
            try:
                inst_row = major[major.iloc[:, 1].str.contains("institution", case=False, na=False)]
                if not inst_row.empty:
                    inst_pct = float(str(inst_row.iloc[0, 0]).replace("%", "")) / 100.0
            except Exception:
                pass

        # Without historical data we can't compute trend; return neutral with pct
        fii_signal = 1 if inst_pct > 0.30 else (0 if inst_pct > 0.15 else -1)
        dii_signal = 0  # Cannot distinguish without more data

        return {
            "fii_net": inst_pct,
            "dii_net": 0.0,
            "fii_signal_proxy": fii_signal,
            "source": "yfinance_proxy",
        }
    except Exception:
        return None


def get_fii_dii_score(ticker: str) -> dict:
    """
    Returns:
        fii_signal  : +1 net buying, 0 neutral, -1 net selling
        dii_signal  : same
        available   : bool
        source      : str
        detail      : raw data dict
    """
    default = {
        "fii_signal": 0, "dii_signal": 0,
        "available": False, "source": "unavailable", "detail": {},
    }

    # Try NSE first
    if _check_nse():
        nse_data = _get_fii_dii_from_nse()
        if nse_data:
            fii_signal = int(np.sign(nse_data["fii_net"]))
            dii_signal = int(np.sign(nse_data["dii_net"]))
            return {
                "fii_signal": fii_signal,
                "dii_signal": dii_signal,
                "available": True,
                "source": "nsepython",
                "detail": nse_data,
            }

    # Fallback: yfinance proxy
    yf_data = _get_institutional_trend_from_yf(ticker)
    if yf_data:
        return {
            "fii_signal": yf_data.get("fii_signal_proxy", 0),
            "dii_signal": 0,
            "available": True,
            "source": "yfinance_proxy",
            "detail": yf_data,
        }

    return default
