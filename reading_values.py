"""Normalize readings to the PostgreSQL Numeric(20,6) storage scale."""

from decimal import Decimal, ROUND_HALF_UP


def reading_value(raw, signed=False):
    n = Decimal(str(raw).replace(",", "."))
    if not n.is_finite() or (not signed and n < 0):
        raise ValueError("Ungültiger Messwert")
    n = n.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    if abs(n) >= Decimal("100000000000000"):
        raise ValueError("Messwert zu groß")
    return n
