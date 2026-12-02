from datetime import date
from flask import flash, redirect, render_template, request
from models import db, Meter
from readings import insert_reading
from decimal import InvalidOperation


def register_batch(app, auth, history, is_temperature):
    @app.get("/batch")
    @auth
    def batch():
        return render_template(
            "batch.html",
            meters=Meter.query.filter_by(archived=False).all(),
            today=date.today().isoformat(),
            history=history,
        )

    @app.post("/batch")
    @auth
    def batch_save():
        try:
            d = date.fromisoformat(request.form["day"])
            if d > date.today():
                raise ValueError("Datum liegt in der Zukunft")
            count = 0
            for m in (
                Meter.query.filter_by(archived=False).order_by(Meter.id).with_for_update().all()
            ):
                raw = request.form.get(f"value_{m.id}", "").strip()
                if not raw:
                    continue
                insert_reading(
                    m,
                    history(m),
                    d,
                    raw,
                    request.form.get(f"number_{m.id}", "").strip(),
                    request.form.get(f"note_{m.id}"),
                    f"reset_{m.id}" in request.form,
                    is_temperature(m),
                )
                count += 1
            if not count:
                raise ValueError("Keine Werte eingegeben")
            db.session.commit()
            flash(f"{count} Ablesungen gespeichert")
            return redirect("/")
        except (ValueError, InvalidOperation) as e:
            db.session.rollback()
            flash(str(e) or "Ungültiger Zählerstand")
        except Exception:
            db.session.rollback()
            app.logger.exception("Sammelablesung")
            flash("Speichern fehlgeschlagen; keine Werte übernommen")
        return redirect("/batch")
