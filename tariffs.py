from decimal import Decimal


def gross(value, vat):
    return None if value is None else value * (1 + (vat or Decimal(0)) / 100)


def effective(rows, day):
    return next((r for r in reversed(rows) if r.start <= day), None)
