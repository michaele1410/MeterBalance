from models import Preference

"""Validated single-house preferences, stored in the application database."""
from datetime import date
import json


def parse_date(value):
    if not value:
        return None
    d = date.fromisoformat(value)
    if not 1900 <= d.year <= 2100:
        raise ValueError("Datum außerhalb des gültigen Bereichs")
    return d


def heating_settings(room=20, limit=15):
    from decimal import Decimal, InvalidOperation

    try:
        r, l = Decimal(str(room)), Decimal(str(limit))
        if (
            not r.is_finite()
            or not l.is_finite()
            or not (10 <= r <= 30 and 0 <= l <= 25 and l <= r)
        ):
            raise ValueError()
    except (InvalidOperation, ValueError):
        raise ValueError(
            "Raumtemperatur 10–30 °C, Heizgrenze 0–25 °C und höchstens Raumtemperatur."
        )
    return r, l


def meter_order(value, allowed):
    ids = [int(x.strip()) for x in value.split(",") if x.strip()]
    if len(ids) != len(set(ids)) or not set(ids) <= set(allowed):
        raise ValueError("Ungültige oder doppelte Zähler-ID")
    return ids


def register(app, db, auth):
    from flask import request, render_template, redirect, flash

    def get(key, default=None):
        row = db.session.get(Preference, key)
        return json.loads(row.value) if row else default

    def put(key, value):
        db.session.merge(Preference(key=key, value=json.dumps(value)))

    app.extensions["preference_get"] = get
    app.extensions["preference_put"] = put

    @app.route("/settings/general", methods=["GET", "POST"])
    @auth
    def general():
        if request.method == "POST":
            try:
                move = parse_date(request.form.get("move_in"))
                room, limit = heating_settings(
                    request.form.get("room", 20), request.form.get("limit", 15)
                )
                from ranges import billing_anchor

                billing = {}
                for key in request.form:
                    if key.startswith("billing_"):
                        anchor = billing_anchor(request.form[key])
                        if anchor:
                            billing[key[8:]] = anchor
                put("billing_anchors", billing)
                put("heating", [str(room), str(limit)])
                put("move_in", move.isoformat() if move else None)
                put(
                    "meter_order",
                    meter_order(
                        request.form.get("meter_order", ""),
                        [
                            r[0]
                            for r in db.session.execute(
                                db.metadata.tables["meter"]
                                .select()
                                .with_only_columns(db.metadata.tables["meter"].c.id)
                            )
                        ],
                    ),
                )
                if request.form.get("clear_filters"):
                    put("analytics_filter", None)
                db.session.commit()
                flash("Einstellungen gespeichert")
            except ValueError as e:
                db.session.rollback()
                flash(str(e))
            return redirect("/settings/general")
        return render_template(
            "general.html",
            move_in=get("move_in", ""),
            heating=get("heating", ["20", "15"]),
            meters=db.session.execute(
                db.metadata.tables["meter"].select().order_by(db.metadata.tables["meter"].c.name)
            )
            .mappings()
            .all(),
            meter_order=get("meter_order", []),
            billing=get("billing_anchors", {}),
        )
