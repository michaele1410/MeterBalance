from models import Config, HaSyncRun
from ha_client import states
from reading_rules import convert_reading
from datetime import date, datetime, timezone
from ha_status import counts, outcome
import json
from flask import request, render_template, flash
from energy import ROLES, role


def register(app, db, Meter, Reading, auth, history):
    def record(started, origin, results, failed=False):
        # Store only fixed outcome labels, never remote exception messages or tokens.
        db.session.add(
            HaSyncRun(
                started=started,
                origin=origin,
                details=json.dumps(
                    [(name, outcome(message)) for name, message in results], ensure_ascii=False
                ),
                failed=failed,
            )
        )
        db.session.commit()
        old = db.session.query(HaSyncRun.id).order_by(HaSyncRun.id.desc()).offset(200).all()
        if old:
            HaSyncRun.query.filter(HaSyncRun.id.in_([r[0] for r in old])).delete(
                synchronize_session=False
            )
            db.session.commit()

    def config(m):
        return db.session.get(Config, m.id)

    app.extensions["ha_config"] = config

    def kind(m):
        settings = config(m)
        return settings.role if settings else role(m.name)

    def measure(m, state):
        if not state:
            raise ValueError("Entität nicht gefunden")
        try:
            return convert_reading(
                state["state"],
                state["attributes"].get("unit_of_measurement"),
                m.unit,
                signed=kind(m) == "temperature",
            )
        except ArithmeticError:
            raise ValueError("Sensorwert nicht numerisch oder nicht verfügbar") from None

    def perform_sync(only=None, update=False, manual=False, origin="Automatisch"):
        from audit import set_origin

        ss = {s["entity_id"]: s for s in states()}
        results = []
        for m in Meter.query.filter_by(archived=False).order_by(Meter.name).all():
            c = config(m)
            if only is not None and m.id != only:
                continue
            if only is None and (not m.entity if manual else (not c or not c.automatic)):
                continue
            try:
                set_origin(db.session.connection(), "HA: " + origin)
                db.session.refresh(m, with_for_update=True)
                rows = history(m)
                d = date.today()
                existing = next((r for r in rows if r.day == d), None)
                if existing and (not update or existing.source != "HA" or existing.reset):
                    results.append((m.name, "Übersprungen: heute bereits erfasst"))
                    db.session.rollback()
                    continue
                v = measure(m, ss.get(m.entity))
                if rows and rows[-1].day > d:
                    raise ValueError("Letzte Ablesung liegt in der Zukunft")
                prev = next((r for r in reversed(rows) if r.day < d), None)
                if kind(m) != "temperature":
                    for ref in (prev, existing):
                        if not ref:
                            continue
                        if ref.number != (m.number or "HA"):
                            raise ValueError("Zählernummer abweichend; Zählerwechsel prüfen")
                        if v < ref.value:
                            raise ValueError(f"Messwert {v} kleiner als letzter Stand {ref.value}")
                if existing:
                    existing.value = v
                else:
                    db.session.add(
                        Reading(
                            meter_id=m.id,
                            day=d,
                            value=v,
                            number=m.number or "HA",
                            source="HA",
                            reset=False,
                        )
                    )
                db.session.commit()
                results.append((m.name, f"Gespeichert: {v} {m.unit}"))
            except Exception as exc:
                db.session.rollback()
                app.logger.exception("HA-Ablesung fehlgeschlagen: %s", m.name)
                results.append(
                    (
                        m.name,
                        "Fehler: "
                        + (str(exc) if isinstance(exc, ValueError) else type(exc).__name__),
                    )
                )
        return results

    def sync(only=None, update=False, manual=False, origin=None):
        started = datetime.now(timezone.utc).isoformat()
        origin = origin or ("Manuell" if manual else "Automatisch")
        try:
            results = perform_sync(only, update, manual, origin)
        except Exception:
            db.session.rollback()
            try:
                record(started, origin, [], True)
            except Exception:
                db.session.rollback()
                app.logger.exception("HA-Status konnte nicht gespeichert werden")
            raise
        try:
            record(started, origin, results)
        except Exception:
            db.session.rollback()
            app.logger.exception("HA-Status konnte nicht gespeichert werden")
        return results

    app.extensions["ha_sync"] = sync

    @app.cli.command("ha-sync")
    def cli():
        print(sync(origin="CLI"))

    def diagnostic(m, s):
        try:
            measure(m, s)
            return None
        except (ValueError, ArithmeticError) as exc:
            return str(exc)

    def preview(m, s):
        try:
            return measure(m, s)
        except (ValueError, ArithmeticError):
            return None

    @app.route("/integration", methods=["GET", "POST"])
    @auth
    def integration():
        entities = []
        if request.method == "POST":
            try:
                if request.form.get("action", "").startswith("test:"):
                    mid = int(request.form["action"].split(":")[1])
                    m = db.get_or_404(Meter, mid)
                    entities = states()
                    entity = request.form.get("entity_" + str(mid), "").strip()
                    value = measure(
                        m, next((e for e in entities if e["entity_id"] == entity), None)
                    )
                    flash(f"{m.name}: Test erfolgreich: {value} {m.unit} (nicht gespeichert)")
                elif request.form.get("action") in ("sync", "update") or request.form.get(
                    "action", ""
                ).startswith("single:"):
                    action = request.form["action"]
                    only = int(action.split(":")[1]) if action.startswith("single:") else None
                    results = sync(only, update=action != "sync", manual=True)
                    flash(
                        " · ".join(f"{name}: {result}" for name, result in results)
                        or "Keine Zähler ausgewählt"
                    )
                elif request.form.get("action") == "save_all":
                    for m in (
                        Meter.query.filter_by(archived=False)
                        .order_by(Meter.id)
                        .with_for_update()
                        .all()
                    ):
                        suffix = str(m.id)
                        r = request.form["role_" + suffix]
                        places = int(request.form["places_" + suffix])
                        if r not in ROLES or not 0 <= places <= 6:
                            raise ValueError("Ungültige Zuordnung")
                        c = config(m) or Config(meter_id=m.id)
                        c.role = r
                        c.places = places
                        c.automatic = "automatic_" + suffix in request.form
                        m.entity = request.form["entity_" + suffix].strip()
                        db.session.add(c)
                    db.session.commit()
                    flash("Alle Zuordnungen gespeichert")
                elif request.form.get("action") == "load":
                    entities = states()
                else:
                    from readings import lock_meter

                    m = lock_meter(int(request.form["meter_id"]))
                    selected_role = request.form["role"]
                    places = int(request.form["places"])
                    if selected_role not in ROLES or not 0 <= places <= 6:
                        raise ValueError("Ungültige Zuordnung")
                    c = config(m) or Config(meter_id=m.id)
                    c.role = selected_role
                    c.automatic = "automatic" in request.form
                    c.places = places
                    m.entity = request.form["entity"].strip()
                    db.session.add(c)
                    db.session.commit()
                    flash("Gespeichert")
            except Exception as exc:
                db.session.rollback()
                app.logger.exception("HA-Aktion fehlgeschlagen")
                if isinstance(exc, ValueError):
                    flash(str(exc))
                else:
                    flash(
                        f"HA-Aktion fehlgeschlagen ({type(exc).__name__}). Details im Container-Log."
                    )
        if not entities:
            try:
                entities = states()
            except Exception as exc:
                app.logger.warning("HA-Livewerte nicht verfügbar: %s", type(exc).__name__)
        return render_template(
            "integration.html",
            runs=[
                (r, json.loads(r.details))
                for r in HaSyncRun.query.order_by(HaSyncRun.id.desc()).limit(30).all()
            ],
            counts=counts,
            meters=Meter.query.filter_by(archived=False).order_by(Meter.name).all(),
            config=config,
            kind=kind,
            roles=ROLES,
            entities=entities,
            live={e["entity_id"]: e for e in entities},
            history=history,
            measure=measure,
            preview=preview,
            diagnostic=diagnostic,
        )

    from ha_history_route import register as register_history

    register_history(app, db, Meter, Reading, auth, history, kind, record)
    return kind
