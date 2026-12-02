from models import SupplierInvoice

"""Actual supplier statements, separate from calculated tariffs and advances."""
from datetime import date
from decimal import Decimal, InvalidOperation


def validate(start, end, amount):
    a, b = date.fromisoformat(start), date.fromisoformat(end)
    n = Decimal(amount.replace(",", "."))
    if (
        a.year < 1900
        or b > date.today()
        or a > b
        or (b - a).days > 3660
        or not n.is_finite()
        or not 0 <= n <= Decimal("999999999.99")
        or n != n.quantize(Decimal(".01"))
    ):
        raise ValueError("Zeitraum oder Bruttobetrag ungültig")
    return a, b, n


def difference(cost, amount, days):
    if (
        not cost
        or cost["total"] is None
        or cost["days"] != days
        or any(cost[k] for k in ("missing", "before", "outside"))
    ):
        return None
    return amount - cost["total"]


def register(app, db, auth, Meter):
    from flask import request, render_template, redirect, flash
    from sqlalchemy.exc import IntegrityError

    @app.route("/invoices", methods=["GET", "POST"])
    @auth
    def invoices():
        meters = [
            m
            for m in Meter.query.filter_by(archived=False).all()
            if app.extensions["meter_kind"](m) in ("import", "export", "water", "heat")
        ]
        if request.method == "POST":
            try:
                m = next((m for m in meters if m.id == request.form.get("meter", type=int)), None)
                if not m:
                    raise ValueError("Zähler ungültig")
                a, b, n = validate(
                    request.form.get("start", ""),
                    request.form.get("end", ""),
                    request.form.get("amount", ""),
                )
                ref = request.form.get("reference", "").strip()
                if len(ref) > 200:
                    raise ValueError("Referenz zu lang")
                row = SupplierInvoice.query.filter_by(meter_id=m.id, start=a, end=b).first()
                if row:
                    raise ValueError("Abrechnung für diesen Zeitraum existiert bereits")
                db.session.add(
                    SupplierInvoice(meter_id=m.id, start=a, end=b, amount=n, reference=ref)
                )
                db.session.commit()
                flash("Abrechnung gespeichert")
            except (ValueError, InvalidOperation, IntegrityError):
                db.session.rollback()
                flash("Abrechnung nicht gespeichert: Eingaben oder doppelten Zeitraum prüfen")
            return redirect("/invoices")
        rows = []
        for r in SupplierInvoice.query.order_by(SupplierInvoice.end.desc()).all():
            m = db.session.get(Meter, r.meter_id)
            cost = next(
                (
                    c
                    for c in app.extensions["balance_data"](r.start.year, r.start, r.end)["costs"]
                    if c["name"] == m.name
                ),
                None,
            )
            rows.append((r, m, cost, difference(cost, r.amount, (r.end - r.start).days + 1)))
        return render_template("invoices.html", meters=meters, rows=rows, today=date.today())

    @app.route("/invoices/<int:id>/edit", methods=["GET", "POST"])
    @auth
    def invoice_edit(id):
        r = db.get_or_404(SupplierInvoice, id)
        m = db.session.get(Meter, r.meter_id)
        if request.method == "POST":
            try:
                a, b, n = validate(
                    request.form.get("start", ""),
                    request.form.get("end", ""),
                    request.form.get("amount", ""),
                )
                ref = request.form.get("reference", "").strip()
                if len(ref) > 200:
                    raise ValueError("Referenz zu lang")
                if SupplierInvoice.query.filter(
                    SupplierInvoice.meter_id == r.meter_id,
                    SupplierInvoice.start == a,
                    SupplierInvoice.end == b,
                    SupplierInvoice.id != id,
                ).first():
                    raise ValueError("Zeitraum bereits vorhanden")
                r.start, r.end, r.amount, r.reference = a, b, n, ref
                db.session.commit()
                flash("Abrechnung aktualisiert")
                return redirect("/invoices")
            except (ValueError, InvalidOperation, IntegrityError):
                db.session.rollback()
                flash("Abrechnung nicht geändert: Eingaben oder doppelten Zeitraum prüfen")
        return render_template("invoice_edit.html", r=r, m=m, today=date.today())

    @app.post("/invoices/<int:id>/delete")
    @auth
    def invoice_delete(id):
        r = db.get_or_404(SupplierInvoice, id)
        db.session.delete(r)
        db.session.commit()
        flash("Abrechnung gelöscht")
        return redirect("/invoices")
