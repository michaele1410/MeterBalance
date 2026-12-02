from models import Advance, EnergySettings, Tariff, WastewaterTariff
from flask import request, redirect, flash
from security_routes import register_security
from management_routes import register_management
from balance_service import register_balance


def register(app, db, User, Meter, Reading, Contract, auth, history, usage, num, day):
    app.extensions["quality_tariff"] = lambda c, d: (
        Tariff.query.filter(Tariff.contract_id == c.id, Tariff.start <= d)
        .order_by(Tariff.start.desc())
        .first()
    )
    app.extensions["quality_tariffs"] = lambda c: (
        Tariff.query.filter_by(contract_id=c.id).order_by(Tariff.start).all()
    )
    from energy_settings import return_filters

    @app.post("/energy-settings")
    @auth
    def energy_settings():
        row = db.session.get(EnergySettings, 1) or EnergySettings(id=1)
        row.ac = "ac" in request.form
        row.solar = row.ac and "solar" in request.form
        db.session.add(row)
        db.session.commit()
        flash("Energiebilanz-Einstellungen gespeichert")
        from flask import url_for

        return redirect(
            url_for(
                "analytics", tab="energy", _anchor="energy-settings", **return_filters(request.form)
            )
        )

    begin_login = register_security(app, db, User, auth)
    register_management(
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
        lambda m: kind(m),
    )
    from integration import register as register_integration

    kind = register_integration(app, db, Meter, Reading, auth, history)
    app.extensions["meter_kind"] = kind
    register_balance(
        app, db, Meter, Contract, Tariff, Advance, WastewaterTariff, EnergySettings, history, kind
    )

    @app.get("/balance")
    @auth
    def balance():
        from flask import url_for

        args = {
            k: request.args[k]
            for k in ("year", "range", "from", "to", "meter", "period")
            if k in request.args
        }
        return redirect(url_for("analytics", tab="finance", **args))

    return begin_login
