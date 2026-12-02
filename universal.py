import csv, io
from datetime import date, datetime
from reading_rules import convert_reading, counter_delta

HEAD = ["Datum", "Zähler", "Zählernummer", "Zählerstand", "Einheit", "Zählerwechsel", "Bemerkung"]


def convert(value, source, target):
    return convert_reading(value, source, target, signed=target == "°C")


def parse(file):
    if file.filename.lower().endswith(".csv"):
        s = file.read().decode("utf-8-sig")
        rows = csv.reader(io.StringIO(s), delimiter=";")
    else:
        from openpyxl import load_workbook

        wb = load_workbook(file, data_only=True, read_only=True)
        try:
            return parse_rows(wb["Ablesungen"].values)
        finally:
            wb.close()
    return parse_rows(rows)


def parse_rows(rows):
    rows = iter(rows)
    header = list(next(rows))
    required = HEAD[:6]
    if not all(x in header for x in required):
        raise ValueError("Spalten fehlen: " + ", ".join(required))
    out = []
    seen = set()
    for i, row in enumerate(rows, 2):
        if not any(x is not None and x != "" for x in row):
            continue
        x = dict(zip(header, row))
        d = x["Datum"]
        d = (
            d.date()
            if isinstance(d, datetime)
            else d
            if isinstance(d, date)
            else date.fromisoformat(str(d))
        )
        name = str(x["Zähler"] or "").strip()
        number = x["Zählernummer"]
        unit = str(x["Einheit"] or "").strip()
        flag = str(x["Zählerwechsel"]).lower()
        if (
            not name
            or not isinstance(number, str)
            or not number.strip()
            or not unit
            or d > date.today()
            or flag not in ("ja", "nein", "true", "false", "1", "0")
        ):
            raise ValueError(f"Zeile {i}: Angaben prüfen; Nummer als Text speichern")
        reset = flag in ("ja", "true", "1")
        key = (name, d, number)
        if key in seen:
            raise ValueError(f"Zeile {i}: doppelte Ablesung")
        seen.add(key)
        out.append(
            dict(
                name=name,
                day=d.isoformat(),
                number=number,
                unit=unit,
                value=str(convert(x["Zählerstand"], unit, unit)),
                reset=reset,
                note=str(x.get("Bemerkung") or ""),
            )
        )
    return out


def validate(rows, temperature=False):
    for a, b in zip(rows, rows[1:]):
        if a.day == b.day and (a.number == b.number or not b.reset):
            raise ValueError("Doppeltes Datum ohne eindeutigen Wechsel")
        if not temperature and not b.reset and counter_delta(a, b) is None:
            raise ValueError(f"{b.day}: Zählerwechsel oder rückläufigen Stand prüfen")
