from datetime import datetime, date
from decimal import Decimal
from math import isfinite

BLOCKS = [
    (4, "Strombezug", "kWh"),
    (18, "Stromeinspeisung", "kWh"),
    (29, "Balkonkraftwerk", "kWh"),
    (36, "Wasser", "m³"),
    (50, "Wasser außen", "m³"),
    (64, "Fernwärme", "MWh"),
]


def valid(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and isfinite(v) and v >= 0


def historical_rows(wb):
    if "OLD" not in wb:
        return []
    out = []
    for col, name, unit in [
        (2, "Balkonkraftwerk", "kWh"),
        (4, "Stromeinspeisung", "kWh"),
        (6, "Strombezug", "kWh"),
        (8, "Wasser", "m³"),
        (10, "Fernwärme", "MWh"),
    ]:
        prev = None
        segment = 1
        for row in wb["OLD"].iter_rows(min_row=2, values_only=True):
            if len(row) <= col:
                continue
            d, v = row[1], row[col]
            if not isinstance(d, datetime) or d.date() > date.today() or not valid(v):
                continue
            reset = prev is not None and v < prev
            if reset:
                segment += 1
            out.append(
                dict(
                    name=name,
                    unit=unit,
                    number=f"Historisch-{segment}",
                    day=d.date().isoformat(),
                    value=str(v),
                    reset=reset,
                )
            )
            prev = v
    return out


def workbook_rows(wb, today=None):
    today = today or date.today()
    rows = historical_rows(wb)
    seen = {(r["name"], r["day"]) for r in rows}
    if "2026" not in wb and "OLD" not in wb:
        raise ValueError("Unbekanntes Format")
    if "2026" in wb:
        s = wb["2026"]
        for b, name, unit in BLOCKS:
            prev = None
            segment = 0
            number = str(s.cell(b + 2, 2).value or "Unbekannt")
            for c in range(4, 16):
                d = s.cell(b + 3, c).value
                v = s.cell(b + 4, c).value
                if (
                    not isinstance(d, datetime)
                    or d.date() > today
                    or not valid(v)
                    or (name, d.date().isoformat()) in seen
                ):
                    continue
                reset = prev is not None and v < prev
                if reset:
                    segment += 1
                rows.append(
                    dict(
                        name=name,
                        unit=unit,
                        number=number if not segment else f"{number}-Wechsel-{segment}",
                        day=d.date().isoformat(),
                        value=str(v),
                        reset=reset,
                    )
                )
                prev = v
    return sorted(rows, key=lambda r: (r["name"], r["day"]))


def convert_value(value, source, target):
    v = Decimal(str(value))
    if not v.is_finite() or v < 0:
        raise ValueError("Ungültiger Stand")
    if source == target:
        return v
    if (source, target) == ("MWh", "kWh"):
        return v * 1000
    if (source, target) == ("kWh", "MWh"):
        return v / 1000
    raise ValueError("Einheiten nicht kompatibel")
