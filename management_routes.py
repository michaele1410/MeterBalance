from datetime import date
from flask import request, redirect, render_template, flash, abort
from readings import lock_meter
from universal import validate
from reading_values import reading_value


def register_management(
    app,
    db,
    Meter,
    Reading,
    Contract,
    Tariff,
    Advance,
    WastewaterTariff,
    auth,
    history,
    num,
    day,
    kind,
):
    @app.route("/manage", methods=["GET", "POST"])
    @auth
    def manage():
        if request.method == "POST":
            f = request.form
            try:
                m = lock_meter(int(f["meter_id"]))
                a = f["action"]
                if a == "meter":
                    m.name = f["name"]
                    m.unit = f["unit"]
                    m.entity = f.get("entity")
                    m.archived = "archived" in f
                elif a == "wastewater":
                    if kind(m) != "water":
                        raise ValueError("Nur Hauptwasserzähler")
                    start = day(f["start"])
                    rate = num(f["rate"])
                    if rate < 0:
                        raise ValueError("Gebühr darf nicht negativ sein")
                    t = WastewaterTariff.query.filter_by(
                        meter_id=m.id, start=start
                    ).first() or WastewaterTariff(meter_id=m.id, start=start)
                    t.rate = rate
                    db.session.add(t)
                elif a == "replace":
                    d = day(f["day"])
                    old = reading_value(f["old_value"])
                    new = reading_value(f["new_value"])
                    number = f["new_number"].strip()
                    rows = history(m)
                    prev = next((r for r in reversed(rows) if r.day < d), None)
                    if (
                        not prev
                        or d > date.today()
                        or any(r.day == d for r in rows)
                        or old < prev.value
                        or not number
                        or number == prev.number
                    ):
                        raise ValueError("Wechseldatum, Ausbauwert oder neue Nummer prüfen")
                    db.session.add(
                        Reading(
                            meter_id=m.id,
                            day=d,
                            value=old,
                            number=prev.number,
                            source="manuell",
                            reset=False,
                            note="Ausbau",
                        )
                    )
                    db.session.flush()
                    db.session.add(
                        Reading(
                            meter_id=m.id,
                            day=d,
                            value=new,
                            number=number,
                            source="manuell",
                            reset=True,
                            note="Einbau",
                        )
                    )
                    db.session.flush()
                    rows = history(m)
                    validate(rows)
                    m.number = rows[-1].number
                elif a == "contract":
                    c = (
                        db.get_or_404(Contract, int(f["id"]))
                        if f.get("id")
                        else Contract(meter_id=m.id)
                    )
                    if c.meter_id != m.id:
                        abort(400)
                    start = day(f["start"])
                    end = day(f["end"]) if f.get("end") else None
                    if end and end < start:
                        raise ValueError("Vertragsende vor Beginn")
                    for other in Contract.query.filter_by(meter_id=m.id).all():
                        if (
                            other.id != c.id
                            and other.start
                            and (not end or other.start <= end)
                            and (not other.end or other.end >= start)
                        ):
                            raise ValueError("Vertragszeiträume überschneiden sich")
                    if c.id and any(
                        t.start < start or (end and t.start > end)
                        for model in (Tariff, Advance)
                        for t in model.query.filter_by(contract_id=c.id)
                    ):
                        raise ValueError("Tarif- oder Abschlagsdatum außerhalb des Vertrags")
                    c.provider = f["provider"].strip()
                    c.reference = f.get("reference")
                    c.customer = f.get("customer")
                    c.start = start
                    c.end = end
                    if not c.provider:
                        raise ValueError("Anbieter fehlt")
                    db.session.add(c)
                elif a in ("tariff", "advance"):
                    c = db.get_or_404(Contract, int(f["contract_id"]))
                    if c.meter_id != m.id:
                        abort(400)
                    model = Tariff if a == "tariff" else Advance
                    t = (
                        db.get_or_404(model, int(f["id"]))
                        if f.get("id")
                        else model(contract_id=c.id)
                    )
                    if t.contract_id != c.id:
                        abort(400)
                    t.start = day(f["start"])
                    if not c.start or t.start < c.start or (c.end and t.start > c.end):
                        raise ValueError("Datum außerhalb des Vertrags")
                    if a == "tariff":
                        for k in ("rate", "base", "vat", "wastewater", "capacity"):
                            setattr(t, k, None)
                        for k in ("vat",):
                            setattr(t, k, num(f[k]) if f.get(k) else None)
                        from price_units import rate, tariff_prices

                        prices, t.input_prices = tariff_prices(f, m.unit)
                        t.rate = prices["rate"]
                        t.base = prices["base"]
                        t.wastewater = prices["wastewater"]
                        t.capacity = prices["capacity"]
                        if t.vat is not None and t.vat > 100:
                            raise ValueError("MwSt. prüfen")
                    else:
                        t.amount = num(f["amount"])
                    db.session.add(t)
                db.session.commit()
                flash("Gespeichert")
            except ValueError as e:
                db.session.rollback()
                flash(str(e))
            except Exception:
                db.session.rollback()
                app.logger.exception("Vertragsverwaltung")
                flash("Speichern fehlgeschlagen (Datum oder doppelte Einträge prüfen)")
            return redirect("/manage")
        attachments, contract_attachments = app.extensions["document_lists"]()
        return render_template(
            "manage.html",
            attachments=attachments,
            contract_attachments=contract_attachments,
            meters=Meter.query.all(),
            contracts=Contract.query.order_by(Contract.start).all(),
            tariffs=Tariff.query.order_by(Tariff.start).all(),
            advances=Advance.query.order_by(Advance.start).all(),
            today=date.today(),
            wastewater_tariffs=WastewaterTariff.query.order_by(WastewaterTariff.start).all(),
            kind=kind,
        )

    @app.route("/reading/<int:id>/edit", methods=["GET", "POST"])
    @auth
    def edit(id):
        r = db.get_or_404(Reading, id)
        m = db.get_or_404(Meter, r.meter_id)
        if request.method == "POST":
            try:
                m = lock_meter(r.meter_id)
                db.session.refresh(r)
                if request.form.get("action") == "delete":
                    db.session.delete(r)
                else:
                    f = request.form
                    r.day = day(f["day"])
                    r.value = reading_value(f["value"], kind(m) == "temperature")
                    r.number = f["number"].strip()
                    r.note = f.get("note")
                    r.reset = "reset" in f
                    if not r.number or r.day > date.today():
                        raise ValueError()
                db.session.flush()
                rows = history(m)
                validate(rows, kind(m) == "temperature")
                if rows:
                    m.number = rows[-1].number
                db.session.commit()
                return redirect(f"/history/{m.id}")
            except Exception:
                db.session.rollback()
                flash("Änderung nicht möglich: Folgeablesungen oder Zählerwechsel prüfen")
        return render_template("edit.html", r=r, m=m)
