"""Read HA hourly long-term statistics; never use accumulated `sum` as a meter reading."""

import json
from ha_client import endpoint
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from types import SimpleNamespace
from universal import validate, convert
from decimal import Decimal

ZONE = ZoneInfo("Europe/Berlin")
SOURCE = "HA-Historie"


def statistic_units(metadata):
    # The statistics API returns values in the statistics unit, not necessarily
    # the live entity unit. Never guess a unit from the meter configuration.
    result = {}
    for item in metadata:
        key = item.get("statistic_id")
        unit = next(
            (
                item.get(field)
                for field in ("statistics_unit_of_measurement", "unit_of_measurement", "unit")
                if isinstance(item.get(field), str) and item[field].strip()
            ),
            None,
        )
        if key and (unit or key not in result):
            result[key] = unit
    return result


def convert_statistic(value, source, target):
    aliases = {
        "m3": "m³",
        "m^3": "m³",
        "°c": "°C",
        "wh": "Wh",
        "kwh": "kWh",
        "mwh": "MWh",
        "l": "L",
        "liter": "L",
        "litre": "L",
        "°f": "°F",
        "k": "K",
    }

    def norm(u):
        u = u.strip() if isinstance(u, str) else ""
        return aliases.get(u.lower(), u)

    a, b = norm(source), norm(target)
    try:
        if not a or not b:
            raise ValueError("Einheit fehlt")
        if a == "L" and b == "m³":
            return convert(Decimal(str(value)) / 1000, b, b)
        if a == "m³" and b == "L":
            return convert(Decimal(str(value)) * 1000, b, b)
        if b == "°C" and a in ("°F", "K"):
            v = Decimal(str(value))
            return convert((v - 32) * 5 / 9 if a == "°F" else v - Decimal("273.15"), b, b)
        return convert(value, a, b)
    except ValueError as exc:
        raise ValueError(
            f"{exc}: HA-Statistikeinheit {source or 'nicht geliefert'!r}, Zählereinheit {target!r}"
        ) from exc


def fetch(entities, start, end):
    import websocket

    url, token = endpoint("/api/websocket", websocket=True)
    ws = websocket.create_connection(url, timeout=20, redirect_limit=0)
    try:
        if ws.getstatus() != 101:
            raise ValueError("HA WebSocket: Weiterleitung nicht erlaubt")

        def receive():
            return json.loads(ws.recv())

        if receive().get("type") != "auth_required":
            raise ValueError("HA WebSocket: Anmeldung nicht möglich")
        ws.send(json.dumps(dict(type="auth", access_token=token)))
        if receive().get("type") != "auth_ok":
            raise ValueError("HA WebSocket: Anmeldung fehlgeschlagen")

        def call(i, **kw):
            ws.send(json.dumps(dict(id=i, **kw)))
            while True:
                r = receive()
                if r.get("id") == i:
                    if not r.get("success"):
                        raise ValueError("HA Statistikabfrage fehlgeschlagen")
                    return r["result"]

        meta = call(1, type="recorder/list_statistic_ids", statistic_type="sum")
        meta2 = call(2, type="recorder/list_statistic_ids", statistic_type="mean")
        units = statistic_units(meta + meta2)
        a = datetime.combine(start, time.min, ZONE) - timedelta(hours=1)
        b = datetime.combine(end + timedelta(days=1), time.min, ZONE)
        data = {}
        i = 3
        while a < b:
            stop = min(b, a + timedelta(days=31))
            chunk = call(
                i,
                type="recorder/statistics_during_period",
                start_time=a.isoformat(),
                end_time=stop.isoformat(),
                statistic_ids=entities,
                period="hour",
                types=["state", "mean"],
            )
            for key, rows in chunk.items():
                data.setdefault(key, []).extend(rows)
            a = stop
            i += 1
        return units, data
    finally:
        ws.close()


def parse_stamp(stamp):
    return (
        datetime.fromtimestamp(stamp / 1000, timezone.utc)
        if isinstance(stamp, (int, float))
        else datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(timezone.utc)
    )


def day_hours(d):
    a = datetime.combine(d, time.min, ZONE).astimezone(timezone.utc)
    b = datetime.combine(d + timedelta(days=1), time.min, ZONE).astimezone(timezone.utc)
    return int((b - a).total_seconds() / 3600)


def expected_dates(start, end, period):
    return [
        d
        for i in range((end - start).days + 1)
        if (d := start + timedelta(days=i))
        and (
            period == "day"
            or period == "week"
            and d.weekday() == 0
            or period == "month"
            and d.day == 1
        )
    ]


def samples(rows, start, end, period, temperature=False, temperature_mode="boundary"):
    if temperature and temperature_mode == "daily":
        from collections import defaultdict

        hours = defaultdict(dict)
        for r in rows:
            stamp = r.get("end")
            value = r.get("mean")
            if stamp is None or value is None:
                continue
            dt = parse_stamp(stamp)
            d = (dt - timedelta(microseconds=1)).astimezone(ZONE).date()
            hours[d][dt] = Decimal(str(value))
        return [
            (d, sum(hours[d].values()) / len(hours[d]))
            for d in expected_dates(start, end, period)
            if len(hours[d]) == day_hours(d)
        ]
    # Hour ending at local midnight gives the boundary reading for that date.
    result = {}
    for r in rows:
        stamp = r.get("end")
        value = r.get("mean" if temperature else "state")
        if stamp is None or value is None:
            continue
        dt = parse_stamp(stamp)
        dt = dt.astimezone(ZONE)
        d = dt.date()
        if dt.time() != time.min or not start <= d <= end:
            continue
        if period == "week" and d.weekday() != 0 or period == "month" and d.day != 1:
            continue
        result[d] = value
    return sorted(result.items())


def plan(existing, candidates, number, temperature=False, replace=False, diagnostics=None):
    # Never infer a historic meter number across a known change or before a known old segment.
    rows = list(existing)
    output = []
    for d, v in candidates:
        same = [r for r in rows if r.day == d]
        prev = next((r for r in reversed(rows) if r.day < d), None)
        nxt = next((r for r in rows if r.day > d), None)

        def explain(reason):
            if diagnostics is not None:
                diagnostics[d] = (
                    reason
                    + " | "
                    + " · ".join(
                        f"{label}: {r.day:%d.%m.%Y}, {r.value}, Nr. {r.number}, {r.source}"
                        for label, r in [
                            ("Vorher", prev),
                            *[("Vorhanden", x) for x in same],
                            ("Nachher", nxt),
                        ]
                        if r
                    )
                )

        if same and (not replace or len(same) != 1 or same[0].reset or same[0].source != SOURCE):
            explain("Bestehende Ablesung bleibt unverändert")
            output.append((d, v, "Vorhanden – geschützt", None))
            continue
        if (
            not number
            or any(r and r.number != number for r in (prev, nxt, *same))
            or (nxt and nxt.reset)
        ):
            explain("Aktuelle Zählernummer fehlt oder benachbarte Messreihe / Wechsel passt nicht")
            output.append((d, v, "Zählerwechsel / Nummer prüfen", None))
            continue
        candidate = SimpleNamespace(
            day=d,
            value=v,
            number=number,
            reset=False,
            source=SOURCE,
            id=same[0].id if same else None,
        )
        trial = sorted([r for r in rows if r not in same] + [candidate], key=lambda r: r.day)
        try:
            validate(trial, temperature)
        except ValueError as exc:
            explain(str(exc))
            output.append((d, v, "Messreihe prüfen", None))
            continue
        rows = trial
        output.append((d, v, "Ersetzen" if same else "Neu", candidate))
    return output
