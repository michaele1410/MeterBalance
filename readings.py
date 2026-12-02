"""Transactional operations for manual readings."""

from datetime import date

from models import Meter, Reading, db
from reading_rules import counter_delta
from reading_values import reading_value


def lock_meter(meter_id):
    return Meter.query.filter_by(id=meter_id).with_for_update().populate_existing().first_or_404()


def insert_reading(meter, rows, day, value, number, note, reset, temperature):
    if day > date.today():
        raise ValueError("Datum liegt in der Zukunft")
    if not number:
        raise ValueError(f"{meter.name}: Zählernummer fehlt")
    if any(row.day == day for row in rows):
        raise ValueError(f"{meter.name}: Datum bereits vorhanden")

    candidate = Reading(
        meter_id=meter.id,
        day=day,
        value=reading_value(value, temperature),
        number=number,
        note=note,
        reset=reset,
        source="manuell",
    )
    previous = next((row for row in reversed(rows) if row.day < day), None)
    following = next((row for row in rows if row.day > day), None)
    if not temperature:
        if previous and not reset and counter_delta(previous, candidate) is None:
            raise ValueError(f"{meter.name}: Zählerwechsel oder Stand prüfen")
        if following and not following.reset and counter_delta(candidate, following) is None:
            raise ValueError(f"{meter.name}: Folgeablesung prüfen")
    db.session.add(candidate)
    if following is None:
        meter.number = number
