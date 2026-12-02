from datetime import date, timedelta
import calendar


def contract_bounds(contracts, today, year):
    eligible = [
        c
        for c in contracts
        if c.start and c.start <= date(year, 12, 31) and (not c.end or c.end >= date(year, 1, 1))
    ]
    if len(eligible) != 1:
        return None
    c = eligible[0]
    end = c.end or today
    if end < c.start or (end - c.start).days > 3660:
        return None
    return c.start, end


def billing_anchor(value):
    if not value:
        return None
    month, day = map(int, value.split("-"))
    date(2000, month, day)
    return f"{month:02d}-{day:02d}"


def billing_bounds(anchor, year):
    if not anchor:
        return None
    month, day = map(int, billing_anchor(anchor).split("-"))

    def start(y):
        return date(y, month, min(day, calendar.monthrange(y, month)[1]))

    return start(year), start(year + 1) - timedelta(days=1)


def bounds(args, year, today, move_in=None, contract_range=None, billing_range=None):
    p = args.get("range", "year")
    a = date(year, 1, 1)
    b = date(year, 12, 31)
    if p == "billing":
        if billing_range:
            a, b = billing_range
        else:
            p = "year"
    elif p == "contract":
        if contract_range:
            a, b = contract_range
        else:
            p = "year"
    elif p == "move_in":
        try:
            a = date.fromisoformat(move_in or "")
            b = today
            if a > b or a.year < 1900 or (b - a).days > 3660:
                raise ValueError()
        except ValueError:
            a, b = date(year, 1, 1), date(year, 12, 31)
            p = "year"
    elif p == "month":
        a = today.replace(day=1)
        b = today
    elif p == "last_month":
        b = today.replace(day=1) - timedelta(days=1)
        a = b.replace(day=1)
    elif p == "rolling":
        b = today
        a = today - timedelta(days=364)
    elif p == "custom":
        try:
            a = date.fromisoformat(args.get("from", ""))
            b = date.fromisoformat(args.get("to", ""))
            if a.year < 1900 or b.year > 2100 or a > b or (b - a).days > 3660:
                raise ValueError()
        except ValueError:
            a, b = date(year, 1, 1), date(year, 12, 31)
            p = "year"
    return a, b, p


def prior(d):
    return d.replace(year=d.year - 1, day=min(d.day, calendar.monthrange(d.year - 1, d.month)[1]))


def buckets(a, b, period):
    def key(d):
        if period == "day":
            return (d, 1)
        if period == "week":
            return (d - timedelta(days=d.weekday()), 1)
        return (
            d.year,
            d.month if period == "month" else (d.month - 1) // 3 + 1 if period == "quarter" else 1,
        )

    keys = list(dict.fromkeys(key(a + timedelta(days=i)) for i in range((b - a).days + 1)))
    return keys, key


def range_profile(rows, a, b, period, temperature=False, today=None):
    from energy import daily

    today = today or date.today()
    keys, key = buckets(a, b, period)
    groups = {k: [] for k in keys}
    covered = set()
    for d, v in ((r.day, r.value) for r in rows) if temperature else daily(rows):
        if a <= d <= b and (d <= today if temperature else d < today):
            groups[key(d)].append(v)
            covered.add(d)
    vals = [
        float(sum(g) / len(g) if temperature else sum(g)) if g else None for g in groups.values()
    ]
    n = sum(map(len, groups.values()))
    from reporting import coverage_detail

    direct, estimated = coverage_detail(rows, a, b, today) if not temperature else (len(covered), 0)
    return dict(
        direct=direct,
        estimated=estimated,
        values=vals,
        total=float(sum(map(sum, groups.values())) / (n if temperature else 1)) if n else None,
        days=len(covered),
        expected=max(0, (min(b, today if temperature else today - timedelta(days=1)) - a).days + 1),
        temperature=temperature,
    )
