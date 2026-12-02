from datetime import date
from energy import daily


def profile(rows, year, period="month", temperature=False, today=None):
    today = today or date.today()
    count = {"month": 12, "quarter": 4, "year": 1}[period]
    buckets = [[] for _ in range(count)]

    def idx(d):
        return (
            d.month - 1 if period == "month" else (d.month - 1) // 3 if period == "quarter" else 0
        )

    source = ((r.day, r.value) for r in rows) if temperature else daily(rows)
    covered = set()
    for d, v in source:
        if d.year == year and d <= today and (temperature or d < today):
            buckets[idx(d)].append(v)
            covered.add(d)
    values = [float(sum(b) / len(b) if temperature else sum(b)) if b else None for b in buckets]
    total = (
        float(sum(sum(b) for b in buckets) / (sum(map(len, buckets)) if temperature else 1))
        if covered
        else None
    )
    end = min(date(year, 12, 31), today if temperature else date.fromordinal(today.toordinal() - 1))
    expected = max(0, (end - date(year, 1, 1)).days + 1)
    return dict(
        values=values, total=total, days=len(covered), expected=expected, temperature=temperature
    )


def monthly_money(measured, costs, advances, year, start=None, end=None):
    """Only report months whose measured days all have a price/advance."""
    result = []
    from ranges import buckets

    start = start or date(year, 1, 1)
    end = end or date(year, 12, 31)
    keys, _ = buckets(start, end, "month")
    for y, month in keys:
        days = [
            d
            for d in measured
            if d.year == y and d.month == month and start <= d <= end and d < date.today()
        ]

        def total(values):
            return (
                float(sum(values[d] for d in days))
                if days and all(d in values for d in days)
                else None
            )

        result.append(
            dict(
                label=f"{month:02d}/{y}", cost=total(costs), advance=total(advances), days=len(days)
            )
        )
    return result


def energy_overview(months):
    """Aggregate identical covered intervals; never replace unknown load with zero."""
    if not months:
        return None
    keys = ("generation", "load", "grid_import", "grid_export", "charge", "discharge")
    result = {
        k: sum(m[k] for m in months) if all(m.get(k) is not None for m in months) else None
        for k in keys
    }
    result["days"] = sum(m["days"] for m in months)
    return result
