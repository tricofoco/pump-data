"""Number parsing / formatting helpers for the UI."""

from __future__ import annotations

import math


def fmt(value: float | None, sig: int = 4) -> str:
    """Format with ~``sig`` significant digits, never in exponent notation."""
    if value is None:
        return ""
    if value == 0 or not math.isfinite(value):
        return "0" if value == 0 else str(value)
    decimals = max(0, sig - 1 - math.floor(math.log10(abs(value))))
    text = f"{value:.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def parse_number(text: str) -> float | None:
    """Parse user input, accepting ``,`` or ``.`` as decimal separator.

    Returns ``None`` for empty input; raises ``ValueError`` for garbage.
    """
    text = text.strip().replace(",", ".")
    if not text:
        return None
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"'{text}' is not a number") from None
    if not math.isfinite(value):
        raise ValueError(f"'{text}' is not a finite number")
    return value
