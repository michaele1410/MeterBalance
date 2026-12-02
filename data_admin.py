from flask import request, render_template, redirect, flash
from sqlalchemy import delete, select
from datetime import date
from itsdangerous import URLSafeSerializer
from universal import convert, validate


def register(app, db, Meter, Reading, auth, history):
    @app.route("/data", methods=["GET", "POST"])
    @auth
    def data_admin():
        preview = None
        token = None
        if request.method == "POST":
            try:
                f = request.form
                action = f["action"]
                mid = f.get("meter_id", type=int)
                meters = Meter.query.filter(Meter.id == mid).all() if mid else Meter.query.all()
                if not meters or (action in ("meter", "convert") and not mid):
                    raise ValueError("Zähler auswählen")
                if action == "meter" and not mid:
                    raise ValueError("Einzelnen Zähler auswählen")
                start = date.fromisoformat(f["start"]) if f.get("start") else date.min
                end = date.fromisoformat(f["end"]) if f.get("end") else date.max
                if start > end:
                    raise ValueError("Zeitraum prüfen")
                if f.get("confirm") == "BESTÄTIGEN":
                    from sqlalchemy import text

                    conn = db.session.connection()
                    for t in db.metadata.sorted_tables:
                        if t.name not in ("user", "security", "audit_event"):
                            conn.execute(
                                text(
                                    "LOCK TABLE "
                                    + conn.dialect.identifier_preparer.quote(t.name)
                                    + " IN SHARE ROW EXCLUSIVE MODE"
                                )
                            )
                for m in meters:
                    db.session.refresh(m, with_for_update=True)
                selected = [
                    r
                    for m in meters
                    for r in history(m)
                    if action == "meter"
                    or (start <= r.day <= end and (not f.get("source") or r.source == f["source"]))
                ]
                if action not in ("meter", "convert", "delete"):
                    raise ValueError("Aktion unbekannt")
                preview = [
                    (
                        r,
                        convert(r.value, f["unit"], meters[0].unit)
                        if action == "convert"
                        else None,
                    )
                    for r in selected
                ]
                signer = URLSafeSerializer(app.secret_key, salt="data-preview")
                snapshot = [
                    action,
                    mid,
                    str(start),
                    str(end),
                    f.get("source"),
                    f.get("unit"),
                    [
                        [r.id, str(r.value), r.number, str(r.day), r.source, bool(r.reset)]
                        for r in selected
                    ],
                ]
                token = signer.dumps(snapshot)
                if f.get("confirm") == "BESTÄTIGEN":
                    if signer.loads(f.get("token", "")) != snapshot:
                        raise ValueError("Vorschau veraltet; erneut prüfen")
                    if action in ("meter", "delete", "convert"):
                        app.extensions["before_delete"](
                            f"{action}: {len(selected)} Ablesungen; Zähler {mid or 'alle'}"
                        )
                    if action == "meter":
                        # Delete dependent records in reverse foreign-key order.
                        ids = {"meter": [mid]}
                        for t in db.metadata.sorted_tables:
                            if t.name == "meter":
                                continue
                            clauses = [
                                fk.parent.in_(ids[fk.column.table.name])
                                for fk in t.foreign_keys
                                if fk.column.table.name in ids
                            ]
                            if clauses:
                                from sqlalchemy import or_

                                ids[t.name] = list(
                                    db.session.execute(
                                        select(t.primary_key.columns.values()[0]).where(
                                            or_(*clauses)
                                        )
                                    ).scalars()
                                )
                        for t in reversed(db.metadata.sorted_tables):
                            if t.name in ids:
                                db.session.execute(
                                    delete(t).where(
                                        t.primary_key.columns.values()[0].in_(ids[t.name])
                                    )
                                )
                    else:
                        for r, v in preview:
                            if action == "delete":
                                db.session.delete(r)
                            else:
                                r.value = v
                        db.session.flush()
                        for m in meters:
                            rows = history(m)
                            validate(rows, app.extensions["meter_kind"](m) == "temperature")
                            if rows:
                                m.number = rows[-1].number
                    db.session.commit()
                    flash("Änderung gespeichert")
                    return redirect("/data")
            except Exception as e:
                db.session.rollback()
                flash(
                    "Nicht gespeichert: " + str(e)
                    if isinstance(e, ValueError)
                    else "Nicht gespeichert: Daten prüfen"
                )
                preview = None
        return render_template(
            "data.html",
            meters=Meter.query.order_by(Meter.name).all(),
            preview=preview,
            f=request.form,
            token=token,
        )
