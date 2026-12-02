"""Read-only checks; never silently change measurements."""

from datetime import timedelta
from statistics import median


def inspect_readings(rows, today, automatic=False, temperature=False):
    issues = []
    if not rows:
        return [("Keine Messwerte", None)]
    if automatic and today - rows[-1].day > timedelta(days=2):
        issues.append(("Automatische Ablesung älter als zwei Tage", rows[-1].day))
    for r in rows:
        if r.day > today:
            issues.append(("Messwert liegt in der Zukunft", r.day))
        if not temperature and r.value < 0:
            issues.append(("Negativer Zählerstand", r.day))
    rates = []
    for a, b in zip(rows, rows[1:]):
        days = (b.day - a.day).days
        if days > 31:
            issues.append(
                (
                    f"Messintervall von {days} Tagen: Tageswerte nur geschätzt bzw. nicht verfügbar",
                    b.day,
                )
            )
        if (
            not temperature
            and not b.reset
            and a.number == b.number
            and days > 0
            and b.value >= a.value
        ):
            rate = (b.value - a.value) / days
            baseline = median(rates[-30:]) if len(rates) >= 7 else 0
            if baseline > 0 and rate > 5 * baseline:
                issues.append(
                    (
                        "Ungewöhnlicher Verbrauch: mehr als fünfmal der Median der vorherigen Intervalle",
                        b.day,
                    )
                )
            rates.append(rate)
        elif b.reset or a.number != b.number:
            rates = []
        if not temperature and not b.reset and a.number == b.number and b.value < a.value:
            issues.append(("Rückläufiger Stand ohne Zählerwechsel", b.day))
        if not temperature and not b.reset and a.number != b.number:
            issues.append(("Geänderte Zählernummer ohne Wechselmarkierung", b.day))
    return issues


def inspect_contracts(contracts, start, end, tariff_at):
    """Check inclusive billing dates; aggregate consecutive issues."""
    if start > end:
        return []
    valid = [c for c in contracts if c.start and (not c.end or c.end >= c.start)]
    issues = [("Ungültige Vertragslaufzeit", c.start) for c in contracts if c not in valid]
    if not valid:
        return issues
    start = max(start, min(c.start for c in valid))
    previous = None
    day = start
    while day <= end:
        active = [c for c in valid if c.start <= day and (not c.end or c.end >= day)]
        message = None
        if len(active) > 1:
            message = "Überlappende Verträge"
        elif not active:
            message = "Lücke in der Vertragslaufzeit"
        else:
            tariff = tariff_at(active[0], day)
            if tariff is None or tariff.rate is None:
                message = "Historischer Arbeitspreis fehlt"
        if message and message != previous:
            issues.append((message, day))
        previous = message
        day += timedelta(days=1)
    return issues


def register(app, auth, Meter, history, Contract):
    from flask import render_template
    from datetime import date

    @app.get("/settings/quality")
    @auth
    def quality():
        results = []
        for m in Meter.query.filter_by(archived=False).order_by(Meter.name).all():
            kind = app.extensions["meter_kind"](m)
            cfg = app.extensions["ha_config"](m)
            rows = history(m)
            today = date.today()
            issues = inspect_readings(
                rows, today, bool(cfg and cfg.automatic), kind == "temperature"
            )
            if cfg and cfg.automatic and not m.entity:
                issues.append(("Automatik ohne HA-Entität", None))
            if cfg and cfg.automatic and m.entity:
                last = next((r for r in reversed(rows) if r.source == "HA"), None)
                if last is None or today - last.day > timedelta(days=2):
                    issues.append(
                        ("Keine aktuelle automatische HA-Ablesung", last.day if last else None)
                    )
            if kind in ("import", "export", "water", "heat"):
                contracts = Contract.query.filter_by(meter_id=m.id).all()
                if rows:
                    from tariffs import effective

                    histories = {c.id: app.extensions["quality_tariffs"](c) for c in contracts}
                    issues.extend(
                        inspect_contracts(
                            contracts,
                            max(rows[0].day, today - timedelta(days=3650)),
                            min(today, rows[-1].day),
                            lambda c, d: effective(histories[c.id], d),
                        )
                    )
                active = [
                    c
                    for c in contracts
                    if c.start and c.start <= today and (not c.end or c.end >= today)
                ]
                if not active:
                    issues.append(("Kein aktuell gültiger Vertrag", today))
                for c in active:
                    tariff = app.extensions["quality_tariff"](c, today)
                    if tariff is None or tariff.rate is None:
                        issues.append(("Aktueller Arbeitspreis fehlt", today))
            for message, day in issues:
                results.append(dict(id=m.id, name=m.name, message=message, day=day))
        return render_template("quality.html", results=results)
