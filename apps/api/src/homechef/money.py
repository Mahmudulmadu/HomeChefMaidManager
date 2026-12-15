"""Money helpers: integer minor units, round half up."""

from __future__ import annotations

import math
from fractions import Fraction

ZERO_DECIMAL = {"JPY", "KRW", "VND", "CLP", "ISK", "UGX", "XAF", "XOF"}
CURRENCIES = ["USD", "EUR", "GBP", "AED", "SGD", "INR", "BDT", "AUD", "CAD", "JPY"]


def round_half_up(value: Fraction | int | float) -> int:
    """Round to the nearest integer; halves go away from zero."""
    frac = value if isinstance(value, Fraction) else Fraction(value)
    if frac >= 0:
        return math.floor(frac + Fraction(1, 2))
    return -math.floor(-frac + Fraction(1, 2))


def fraction_digits(currency: str) -> int:
    return 0 if currency.upper() in ZERO_DECIMAL else 2


def format_money(amount_minor: int, currency: str) -> str:
    digits = fraction_digits(currency)
    sign = "-" if amount_minor < 0 else ""
    value = abs(amount_minor)
    if digits == 0:
        return f"{currency} {sign}{value:,}"
    major, minor = divmod(value, 10**digits)
    return f"{currency} {sign}{major:,}.{minor:0{digits}d}"
