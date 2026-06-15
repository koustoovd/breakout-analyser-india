"""
Score formatting helpers and verdict utilities.
"""

from __future__ import annotations


VERDICT_CONFIG = {
    "Strong Bullish":  {"color": "#00C853", "bg": "#E8F5E9", "icon": "🚀", "short": "BULL+"},
    "Mild Bullish":    {"color": "#69F0AE", "bg": "#F1F8E9", "icon": "📈", "short": "BULL"},
    "Weak Bullish":    {"color": "#B9F6CA", "bg": "#F9FBE7", "icon": "🔼", "short": "BULL~"},
    "Neutral":         {"color": "#9E9E9E", "bg": "#F5F5F5", "icon": "➡️", "short": "NEUT"},
    "Weak Bearish":    {"color": "#FFAB91", "bg": "#FBE9E7", "icon": "🔽", "short": "BEAR~"},
    "Mild Bearish":    {"color": "#FF7043", "bg": "#FBE9E7", "icon": "📉", "short": "BEAR"},
    "Strong Bearish":  {"color": "#D50000", "bg": "#FFEBEE", "icon": "💣", "short": "BEAR+"},
    "Error":           {"color": "#757575", "bg": "#EEEEEE", "icon": "⚠️", "short": "ERR"},
}


def get_verdict_config(verdict: str) -> dict:
    return VERDICT_CONFIG.get(verdict, VERDICT_CONFIG["Neutral"])


def score_to_color(score: float) -> str:
    """Map a -100..+100 score to a hex colour."""
    if score >= 60:
        return "#00C853"
    if score >= 30:
        return "#69F0AE"
    if score >= 10:
        return "#B9F6CA"
    if score <= -60:
        return "#D50000"
    if score <= -30:
        return "#FF7043"
    if score <= -10:
        return "#FFAB91"
    return "#9E9E9E"


def format_score_badge(score: float) -> str:
    """Return a short formatted string like '+72.5' or '-45.0'."""
    sign = "+" if score > 0 else ""
    return f"{sign}{score:.1f}"


def confidence_label(confidence: float, verdict: str) -> str:
    """Return e.g. '78% Bullish' or '55% Bearish'."""
    direction = "Bullish" if "Bullish" in verdict else ("Bearish" if "Bearish" in verdict else "Neutral")
    return f"{confidence:.0f}% {direction}"


def signal_label(signal: int) -> tuple[str, str]:
    """Return (label, colour) for a +1/0/-1 signal."""
    if signal == 1:
        return "Bullish", "#00C853"
    if signal == -1:
        return "Bearish", "#D50000"
    return "Neutral", "#9E9E9E"


def pct_change_label(pct: float) -> str:
    sign = "+" if pct >= 0 else ""
    return f"{sign}{pct:.2f}%"


def format_price(price: float | None) -> str:
    if price is None:
        return "—"
    return f"₹{price:,.2f}"


def format_market_cap(cap: float | None) -> str:
    if not cap:
        return "—"
    if cap >= 1e12:
        return f"₹{cap/1e12:.2f}T"
    if cap >= 1e9:
        return f"₹{cap/1e9:.2f}B"
    if cap >= 1e7:
        return f"₹{cap/1e7:.2f}Cr"
    return f"₹{cap:,.0f}"


def indicator_badge_html(name: str, signal: int, value: str = "") -> str:
    """Generate an HTML badge string for a single indicator signal."""
    label, color = signal_label(signal)
    bg = "#E8F5E9" if signal == 1 else ("#FFEBEE" if signal == -1 else "#F5F5F5")
    val_str = f" ({value})" if value else ""
    return (
        f'<span style="background:{bg};color:{color};border:1px solid {color};'
        f'border-radius:4px;padding:2px 8px;margin:2px;font-size:0.82em;'
        f'display:inline-block;font-weight:600;">'
        f'{name}{val_str}</span>'
    )
