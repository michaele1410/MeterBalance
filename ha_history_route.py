from datetime import date, datetime, timezone
from decimal import Decimal
from flask import request, render_template, flash, redirect
from itsdangerous import URLSafeTimedSerializer
from ha_history import fetch, samples, plan, SOURCE, convert_statistic, expected_dates


def register(app, db, Meter, Reading, auth, history, kind, record):
    @app.route("/integration/history", methods=["GET", "POST"])
    @auth
    def ha_history():
        today = date.today()
        start = today.replace(month=1, day=1)
        end = today
        period = "day"
        replace = False
        temperature_mode = "boundary"
        summaries = []
        energy_dates = {}
        meters = (
            Meter.query.filter_by(archived=False)
            .filter(Meter.entity.isnot(None), Meter.entity != "")
            .order_by(Meter.name)
            .all()
        )
        selected = [m.id for m in meters]
        preview = None
        messages = []
        count = 0
        token = None
        signer = URLSafeTimedSerializer(app.secret_key, salt="ha-history-rc6")

        def snapshot(m):
            return [
                m.entity,
                m.unit,
                m.number,
                kind(m),
                [
                    [r.id, str(r.day), str(r.value), r.number, r.source, bool(r.reset)]
                    for r in history(m)
                ],
            ]

        committing = request.method == "POST" and request.form.get("action") == "commit"
        started = datetime.now(timezone.utc).isoformat()
        results = []

        def log_run(failed=False):
            try:
                record(started, "Historienimport", results if not failed else [], failed)
            except Exception:
                db.session.rollback()
                app.logger.exception("HA-Historienstatus konnte nicht gespeichert werden")

        try:
            if request.method == "POST" and request.form.get("action") == "commit":
                from audit import set_origin

                set_origin(db.session.connection(), "HA: Historienimport")
                payload = signer.loads(request.form["token"], max_age=1800)
                for item in sorted(payload, key=lambda x: x["id"]):
                    m = db.session.get(Meter, item["id"])
                    if not m:
                        raise ValueError("Zähler fehlt")
                    db.session.refresh(m, with_for_update=True)
                    if m.archived or snapshot(m) != item["snapshot"]:
                        raise ValueError("Vorschau veraltet – erneut abrufen")
                    for d, v, rid in item["rows"]:
                        if rid is not None:
                            db.session.get(Reading, rid).value = Decimal(v)
                        else:
                            db.session.add(
                                Reading(
                                    meter_id=m.id,
                                    day=date.fromisoformat(d),
                                    value=Decimal(v),
                                    number=m.number,
                                    source=SOURCE,
                                    reset=False,
                                )
                            )
                        count += 1
                    results.append((m.name, "Gespeichert" if item["rows"] else "Übersprungen"))
                db.session.commit()
                log_run()
                flash(f"{count} historische Ablesungen gespeichert")
                return redirect("/integration/history")
            if request.method == "POST":
                start = date.fromisoformat(request.form["start"])
                end = date.fromisoformat(request.form["end"])
                period = request.form["period"]
                replace = "replace" in request.form
                temperature_mode = request.form.get("temperature_mode", "boundary")
                if temperature_mode not in ("boundary", "daily"):
                    raise ValueError("Temperaturmodus prüfen")
                selected = [int(x) for x in request.form.getlist("meters")]
                chosen = [m for m in meters if m.id in selected]
                if (
                    not chosen
                    or not start <= end <= today
                    or (end - start).days > 366 * 5
                    or period not in ("day", "week", "month")
                ):
                    raise ValueError("Zähler, Intervall und Zeitraum (maximal fünf Jahre) prüfen")
                units, data = fetch(list(dict.fromkeys(m.entity for m in chosen)), start, end)
                preview = []
                payload = []
                for m in chosen:
                    summary = dict(
                        name=m.name,
                        first=None,
                        last=None,
                        missing=[],
                        hours=0,
                        rows=[],
                        error=None,
                        unit=units.get(m.entity),
                        target=m.unit,
                    )
                    summaries.append(summary)
                    try:
                        temp = kind(m) == "temperature"
                        raw = samples(
                            data.get(m.entity, []), start, end, period, temp, temperature_mode
                        )
                        messages.append(
                            f"{m.name}: {len(data.get(m.entity, []))} Statistikstunden, {len(raw)} passende Zeitgrenzen; HA-Einheit: {units.get(m.entity) or 'nicht geliefert'}, Zählereinheit: {m.unit}."
                        )
                        missing = sorted(
                            set(expected_dates(start, end, period)) - {d for d, v in raw}
                        )
                        summary.update(
                            first=raw[0][0] if raw else None,
                            last=raw[-1][0] if raw else None,
                            missing=missing,
                            hours=len(data.get(m.entity, [])),
                        )
                        if not raw:
                            continue
                        values = [
                            (d, convert_statistic(v, units.get(m.entity), m.unit)) for d, v in raw
                        ]
                        diagnostics = {}
                        result = plan(history(m), values, m.number, temp, replace, diagnostics)
                        accepted = []
                        for d, v, status, r in result:
                            preview.append((m.name, d, v, m.unit, status))
                            summary["rows"].append((d, v, m.unit, status, diagnostics.get(d, "")))
                            if r:
                                accepted.append([str(d), str(v), r.id])
                                count += 1
                        if kind(m) in ("pv", "bkw", "charge", "discharge", "import", "export"):
                            energy_dates.setdefault(kind(m), []).append(
                                {r.day for r in history(m)}
                                | {date.fromisoformat(x[0]) for x in accepted}
                            )
                        if accepted:
                            payload.append(dict(id=m.id, snapshot=snapshot(m), rows=accepted))
                        messages.append(
                            f"{m.name}: {len(raw)} verfügbare Zeitgrenzen; fehlende Zeitgrenzen werden ausgelassen."
                        )
                    except (ValueError, ArithmeticError) as e:
                        messages.append(f"{m.name}: {e}")
                        summary["error"] = str(e)
                token = signer.dumps(payload)
        except Exception as e:
            db.session.rollback()
            if committing:
                log_run(True)
            app.logger.warning("HA-Historie fehlgeschlagen: %s", type(e).__name__)
            flash(
                str(e)
                if isinstance(e, ValueError)
                else "Historienabfrage fehlgeschlagen oder Vorschau abgelaufen. HA-Verbindung prüfen."
            )
            preview = None
        roles = ("pv", "bkw", "charge", "discharge", "import", "export")
        common = (
            set.intersection(*(set.intersection(*energy_dates[k]) for k in roles))
            if all(k in energy_dates for k in roles)
            else set()
        )
        common = {d for d in common if start <= d <= end}
        return render_template(
            "ha_history.html",
            meters=meters,
            selected=selected,
            start=start,
            end=end,
            period=period,
            replace=replace,
            preview=preview,
            messages=messages,
            count=count,
            token=token,
            summaries=summaries,
            temperature_mode=temperature_mode,
            energy_dates=energy_dates,
            common=common,
        )
