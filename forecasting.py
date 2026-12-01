from datetime import date
from decimal import Decimal

def annual_projection(year, days, total, missing, today):
    """Simple extrapolation, not a tariff or seasonal forecast."""
    if year != today.year or missing or days < 30:
        return None
    length = (date(year+1,1,1)-date(year,1,1)).days
    return total * Decimal(length) / Decimal(days)
