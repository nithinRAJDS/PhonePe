"""
Indian number-system formatting for every currency and count in the app.

Every ₹ value shown anywhere — KPI cards, tables, tooltips, chart axes and
labels — goes through these helpers so the lakh/crore grouping is consistent.
"""

from __future__ import annotations

import math


def _indian_group(s: str) -> str:
    """Group a digit string the Indian way: 1,23,45,678."""
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts) + "," + tail


def inr_full(v: float) -> str:
    """Full Indian grouping with the rupee sign: ₹1,23,45,678."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if math.isnan(v) or math.isinf(v):
        return "—"
    neg = v < 0
    s = _indian_group(f"{abs(v):.0f}")
    return ("-" if neg else "") + "₹" + s


def inr(v: float, decimals: int = 2) -> str:
    """Compact Indian currency: ₹12.34 Cr / ₹4.56 L / ₹1,234."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if math.isnan(v) or math.isinf(v):
        return "—"
    neg = v < 0
    a = abs(v)
    if a >= 1e12:
        s = f"₹{a / 1e12:,.{decimals}f} L Cr"
    elif a >= 1e7:
        s = f"₹{a / 1e7:,.{decimals}f} Cr"
    elif a >= 1e5:
        s = f"₹{a / 1e5:,.{decimals}f} L"
    elif a >= 1e3:
        s = f"₹{a / 1e3:,.1f} K"
    else:
        s = f"₹{a:,.0f}"
    return ("-" if neg else "") + s


def count(v: float, decimals: int = 2) -> str:
    """Compact Indian count: 12.34 Cr / 4.56 L / 1,234."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if math.isnan(v) or math.isinf(v):
        return "—"
    neg = v < 0
    a = abs(v)
    if a >= 1e7:
        s = f"{a / 1e7:,.{decimals}f} Cr"
    elif a >= 1e5:
        s = f"{a / 1e5:,.{decimals}f} L"
    elif a >= 1e3:
        s = f"{a / 1e3:,.1f} K"
    else:
        s = f"{a:,.0f}"
    return ("-" if neg else "") + s


def count_full(v: float) -> str:
    """Full Indian grouping for a count: 1,23,45,678."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if math.isnan(v) or math.isinf(v):
        return "—"
    return _indian_group(f"{abs(v):.0f}")


def pct(v: float, decimals: int = 1) -> str:
    try:
        return f"{float(v):.{decimals}f}%"
    except (TypeError, ValueError):
        return str(v)


# --------------------------------------------------------------------------
# Plotly axis helpers
# --------------------------------------------------------------------------
def axis_currency(values, unit: str = "auto"):
    """Return (divisor, tick_suffix) so a ₹ axis reads in Cr / L / K.

    Usage:
        div, suffix = axis_currency(df['amount'])
        fig.update_yaxes(tickformat=f".0f", ticksuffix=suffix)
        # plot df['amount'] / div
    """
    try:
        peak = max(abs(float(v)) for v in values if v is not None)
    except (TypeError, ValueError):
        peak = 0
    if unit == "cr":
        return 1e7, " Cr"
    if unit == "l":
        return 1e5, " L"
    if peak >= 1e7:
        return 1e7, " Cr"
    if peak >= 1e5:
        return 1e5, " L"
    if peak >= 1e3:
        return 1e3, " K"
    return 1, ""


def axis_count(values):
    """Return (divisor, tick_suffix) for a count axis in Cr / L / K."""
    try:
        peak = max(abs(float(v)) for v in values if v is not None)
    except (TypeError, ValueError):
        peak = 0
    if peak >= 1e7:
        return 1e7, " Cr"
    if peak >= 1e5:
        return 1e5, " L"
    if peak >= 1e3:
        return 1e3, " K"
    return 1, ""


def hover_currency(v: float) -> str:
    """Tooltip text: compact plus the full Indian figure."""
    return f"{inr(v)}  ({inr_full(v)})"
