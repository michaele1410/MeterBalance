from datetime import date
from decimal import Decimal

def annual_projection(year, days, total, missing, today):
    """Simple extrapolation, not a tariff or seasonal forecast."""
    if year != today.year or missing or days < 30:
        return None
    length = (date(year+1,1,1)-date(year,1,1)).days
    return total * Decimal(length) / Decimal(days)


def tariff_projection(year, today, usage, actual_costs, price, curve=None, start=None, end=None):
    """Use complete prior-year months as a seasonal profile, scaled to observed usage.

    Without a complete profile use the observed daily mean. Never fill historical
    gaps or silently assume a tariff after a contract ends.
    """
    from datetime import timedelta
    import calendar
    if year != today.year or len(actual_costs) < 30:
        return None, None
    start = start or date(year, 1, 1)
    end = end or date(year + 1, 1, 1)
    observed = sorted(actual_costs)
    cutoff = observed[-1] + timedelta(days=1)
    if cutoff > today or cutoff > end or observed != [start + timedelta(days=i) for i in range((cutoff-start).days)]:
        return None, None
    if any(d not in usage for d in observed):
        return None, None
    profile = {}
    for month in range(1, 13):
        ds = [date(year-1, month, i) for i in range(1, calendar.monthrange(year-1,month)[1]+1)]
        if all(d in usage for d in ds):
            profile[month] = sum(usage[d] for d in ds)/Decimal(len(ds))
    actual = sum(usage[d] for d in observed)
    baseline = sum(profile.get(d.month, Decimal(0)) for d in observed)
    seasonal = len(profile)==12 and baseline>0
    scale = actual/baseline if seasonal else actual/Decimal(len(observed))
    total = sum(actual_costs.values())
    months = {}
    d = cutoff
    while d < end:
        v = profile[d.month]*scale if seasonal else scale
        amount = price(d, v)
        if amount is None:
            return None, None
        total += amount
        months[d.month]=months.get(d.month,Decimal(0))+amount
        d += timedelta(days=1)
    if curve is not None: curve.update(months)
    return total, 'Saisonal (Vorjahr)' if seasonal else 'Linearer Verbrauch'
