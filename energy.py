from reading_rules import counter_delta
from decimal import Decimal as D
from datetime import timedelta

ROLES = {
    "import": "Strombezug",
    "export": "Stromeinspeisung",
    "bkw": "Balkonkraftwerk",
    "pv": "PV-Erzeugung",
    "charge": "Batterie geladen",
    "discharge": "Batterie entladen",
    "water": "Wasser",
    "garden": "Wasser außen",
    "heat": "Fernwärme",
    "temperature": "Außentemperatur",
    "other": "Sonstiger Zähler",
}


def role(name):
    return next((k for k, v in ROLES.items() if v.casefold() == name.casefold()), "other")


def daily(rows):
    for a, b in zip(rows, rows[1:]):
        n = (b.day - a.day).days
        delta = counter_delta(a, b)
        if n <= 0 or delta is None:
            continue
        per_day = delta / D(n)
        for i in range(n):
            yield a.day + timedelta(days=i), per_day


def monthly(rows, year):
    vals = [None] * 12
    for d, v in daily(rows):
        if d.year == year:
            vals[d.month - 1] = (vals[d.month - 1] or D(0)) + v
    return vals


def tariff_at(contracts, tariffs, d):
    cs = [c for c in contracts if c.start and c.start <= d and (not c.end or d <= c.end)]
    if len(cs) != 1:
        return None, None
    c = cs[0]
    ts = [t for t in tariffs if t.contract_id == c.id and t.start <= d]
    return c, max(ts, key=lambda t: t.start) if ts else None


def electricity_balance(v, compatible=False, solar_only=False):
    """AC balance; ratios are net interval estimates, not direct PV flow measurements."""
    gen = v["pv"] + v["bkw"]
    load = gen + v["import"] - v["export"] - v["charge"] + v["discharge"]
    result = dict(
        generation=gen,
        load=load if compatible and load >= 0 else None,
        charge=v["charge"],
        discharge=v["discharge"],
        grid_import=v["import"],
        grid_export=v["export"],
        self_use=None,
        autonomy=None,
    )
    if compatible and solar_only and load >= 0 and 0 <= v["export"] <= gen:
        # Net generation retained on site includes storage losses and changes in SOC.
        if gen > 0:
            result["self_use"] = 100 * (gen - v["export"]) / gen
        if load > 0 and v["import"] <= load:
            result["autonomy"] = 100 * (load - v["import"]) / load
    return result


def coverage(groups, start, end, today):
    status = {}
    sets = []
    for k, g in groups.items():
        ds = set.intersection(*(set(x) for x in g)) if g else set()
        ds = {d for d in ds if start <= d <= end and d < today}
        status[k] = {"meters": len(g), "days": len(ds)}
        sets.append(ds)
    return status, set.intersection(*sets) if sets else set()


def partial_months(groups, keys, start, end, today):
    result = []
    for y, m in keys:
        for k, g in groups.items():
            ds = set.intersection(*(set(x) for x in g)) if g else set()
            ds = {d for d in ds if start <= d <= end and d < today and d.year == y and d.month == m}
            if ds:
                result.append(
                    dict(
                        label=f"{m:02d}/{y}",
                        role=ROLES[k],
                        days=len(ds),
                        value=sum(x[d] for x in g for d in ds),
                    )
                )
    return result
