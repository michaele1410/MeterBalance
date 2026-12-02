from datetime import date
from decimal import Decimal


def annual_projection(year, days, total, missing, today):
    """Simple extrapolation, not a tariff or seasonal forecast."""
    if year != today.year or missing or days < 30:
        return None
    length = (date(year + 1, 1, 1) - date(year, 1, 1)).days
    return total * Decimal(length) / Decimal(days)


def tariff_projection(
    year,
    today,
    usage,
    actual_costs,
    price,
    curve=None,
    start=None,
    end=None,
    weather=None,
    dated_curve=False,
):
    """Use complete prior-year months as a seasonal profile, scaled to observed usage.

    Without a complete profile use the observed daily mean. Never fill historical
    gaps or silently assume a tariff after a contract ends.
    """
    from datetime import timedelta
    import calendar

    if len(actual_costs) < 30:
        return None, None
    start = start or date(year, 1, 1)
    end = end or date(year + 1, 1, 1)
    if not start <= today <= end:
        return None, None
    observed = sorted(actual_costs)
    cutoff = observed[-1] + timedelta(days=1)
    if (
        cutoff > today
        or cutoff > end
        or observed != [start + timedelta(days=i) for i in range((cutoff - start).days)]
    ):
        return None, None
    if any(d not in usage for d in observed):
        return None, None
    profile = {}
    for month in range(1, 13):
        ds = [
            date(year - 1, month, i) for i in range(1, calendar.monthrange(year - 1, month)[1] + 1)
        ]
        if all(d in usage for d in ds):
            profile[month] = sum(usage[d] for d in ds) / Decimal(len(ds))
    actual = sum(usage[d] for d in observed)
    baseline = sum(profile.get(d.month, Decimal(0)) for d in observed)
    seasonal = len(profile) == 12 and baseline > 0
    scale = actual / baseline if seasonal else actual / Decimal(len(observed))
    weather_values = {}
    if weather is not None:
        d = cutoff
        while d < end:
            v = weather(d)
            if v is None:
                break
            weather_values[d] = v
            d += timedelta(days=1)
        if d != end:
            weather_values = {}
    total = sum(actual_costs.values())
    months = {}
    d = cutoff
    while d < end:
        v = weather_values[d] if weather_values else profile[d.month] * scale if seasonal else scale
        amount = price(d, v)
        if amount is None:
            return None, None
        total += amount
        key = (d.year, d.month) if dated_curve else d.month
        months[key] = months.get(key, Decimal(0)) + amount
        d += timedelta(days=1)
    if curve is not None:
        curve.update(months)
    return (
        total,
        "Witterung (Vorjahrestemperatur, Näherung)"
        if weather_values
        else "Saisonal (Vorjahr)"
        if seasonal
        else "Linearer Verbrauch",
    )


def weather_model(usage, temperatures, observed, today, room=Decimal(20), limit=Decimal(15)):
    """Conservative degree-day model with prior-year daily temperature normals (one year proxy)."""
    from ranges import prior

    days = [d for d in observed if d in temperatures]
    if len(days) < 30:
        return None
    from reporting import heating_degree

    def degree(t):
        return heating_degree(t, room, limit)

    warm = [usage[d] for d in days if degree(temperatures[d]) == 0]
    cold = [d for d in days if degree(temperatures[d]) > 0]
    if len(warm) < 10 or len(cold) < 20:
        return None
    base = sum(warm) / Decimal(len(warm))
    slope = sum(usage[d] - base for d in cold) / sum(degree(temperatures[d]) for d in cold)
    if slope <= 0:
        return None

    def predict(d):
        p = prior(d)
        if p >= today or p not in temperatures:
            return None
        return base + slope * degree(temperatures[p])

    return predict
