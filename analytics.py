from reading_rules import counter_delta
from decimal import Decimal
from collections import defaultdict


def summarize(rows, year, period="month"):
    # Allocate only intervals wholly inside one bucket; otherwise show a gap.
    def key(d):
        return (
            d.year
            if period == "year"
            else (d.year, (d.month - 1) // 3 + 1 if period == "quarter" else d.month)
        )

    totals = defaultdict(Decimal)
    gaps = set()
    prev = None
    for r in rows:
        if prev is not None:
            k = key(r.day)
            if r.day.year == year:
                if r.day <= prev.day or counter_delta(prev, r) is None:
                    gaps.add(k)
                else:
                    # Attribute interval to closing reading; not calendar consumption.
                    totals[k] += r.value - prev.value
        prev = r
    keys = (
        [year]
        if period == "year"
        else [(year, i) for i in range(1, 5 if period == "quarter" else 13)]
    )
    return [None if k in gaps or k not in totals else float(totals[k]) for k in keys]
