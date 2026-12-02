from datetime import date
from flask import flash, redirect, render_template, request
from models import db, Meter, Contract
from readings import insert_reading, lock_meter


def register(app, auth, history, usage, is_temperature):
    @app.post("/meter")
    @auth
    def meter():
        f = request.form
        try:
            name = f["name"].strip()
            unit = f["unit"].strip()
            number = f["number"].strip()
            if not name or not unit or not number:
                raise ValueError("Name, Einheit und Nummer erforderlich")
            db.session.add(
                Meter(name=name, unit=unit, number=number, entity=f.get("entity", "").strip())
            )
            db.session.commit()
            flash("Zähler angelegt")
        except Exception:
            db.session.rollback()
            flash("Zähler nicht angelegt: Angaben oder doppelten Namen prüfen")
        return redirect("/manage")

    @app.post("/reading")
    @auth
    def reading():
        f = request.form
        try:
            m = lock_meter(int(f["meter_id"]))
            insert_reading(
                m,
                history(m),
                date.fromisoformat(f["day"]),
                f["value"],
                f["number"].strip(),
                f.get("note"),
                "reset" in f,
                is_temperature(m),
            )
            db.session.commit()
            flash("Ablesung gespeichert")
        except Exception:
            db.session.rollback()
            flash("Nicht gespeichert: Datum, Zahl, Zählerwechsel oder doppelte Ablesung prüfen.")
        return redirect("/")

    @app.get("/history/<int:id>")
    @auth
    def detail(id):
        m = db.get_or_404(Meter, id)
        return render_template(
            "history.html",
            m=m,
            attachments=db.session.execute(
                db.metadata.tables["attachment"]
                .select()
                .where(db.metadata.tables["attachment"].c.meter_id == id)
            )
            .mappings()
            .all(),
            contract_attachments=db.session.execute(
                db.metadata.tables["contract_attachment"].select()
            )
            .mappings()
            .all(),
            rows=usage(history(m)),
            contracts=Contract.query.filter_by(meter_id=id).order_by(Contract.start.desc()).all(),
        )
