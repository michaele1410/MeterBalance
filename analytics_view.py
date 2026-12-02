"""Presentation helpers for analytics, independent of Flask and database access."""

from ranges import buckets, prior, range_profile
from reading_rules import counter_delta

PERIODS = ("day", "week", "month", "quarter", "year")
ROLE_ORDER = (
    "import",
    "heat",
    "water",
    "garden",
    "pv",
    "bkw",
    "export",
    "charge",
    "discharge",
    "temperature",
)
TABS = ("finance", "energy", "weather", "tariffs")


def chart_labels(start, end, period):
    keys, _ = buckets(start, end, period)
    if period in ("day", "week"):
        return [year.isoformat() for year, _ in keys]
    if period == "month":
        return [f"{number:02d}/{str(year)[-2:]}" for year, number in keys]
    if period == "quarter":
        return [f"{year} Q{number}" for year, number in keys]
    return [str(year) for year, _ in keys]


def reading_points(rows, start, end, temperature):
    points = []
    for index, row in enumerate(rows):
        if not start <= row.day <= end:
            continue
        previous = rows[index - 1] if index else None
        reset = bool(row.reset or (previous is not None and counter_delta(previous, row) is None))
        points.append(
            dict(label=row.day.isoformat(), value=float(row.value), reset=reset and not temperature)
        )
    return points


def meter_card(meter, rows, kind, start, end, period):
    temperature = kind == "temperature"
    return dict(
        id=meter.id,
        name=meter.name,
        unit=meter.unit,
        role=kind,
        current=range_profile(rows, start, end, period, temperature),
        previous=range_profile(rows, prior(start), prior(end), period, temperature),
        points=reading_points(rows, start, end, temperature),
        last=rows[-1].day if rows else None,
        last_value=float(rows[-1].value) if rows else None,
    )


def sort_cards(cards, custom_order):
    def key(card):
        meter_id, role = card["id"], card["role"]
        return (
            custom_order.index(meter_id) if meter_id in custom_order else len(custom_order),
            ROLE_ORDER.index(role) if role in ROLE_ORDER else len(ROLE_ORDER),
            card["name"],
        )

    cards.sort(key=key)
