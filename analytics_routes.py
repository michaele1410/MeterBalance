from datetime import date
from flask import redirect, render_template, request, url_for
from models import db, Meter, Contract


def register(app, auth, history):
    @app.get("/analytics")
    @auth
    def analytics():
        saved = app.extensions["preference_get"]("analytics_filter")
        if not request.args and saved:
            return redirect(url_for("analytics", **saved))
        meters = Meter.query.order_by(Meter.archived, Meter.name).all()
        selected = request.args.get("meter", type=int)
        m = next((x for x in meters if x.id == selected), None)
        year = request.args.get("year", date.today().year, type=int)
        if not 1900 <= year <= 2100:
            year = date.today().year
        period = request.args.get("period", "month")
        from analytics_view import PERIODS, TABS

        if period not in PERIODS:
            period = "month"
        from ranges import bounds

        move_in = app.extensions["preference_get"]("move_in")
        contracts = Contract.query.filter_by(meter_id=m.id).all() if m else []
        from ranges import contract_bounds, billing_bounds

        contract_range = contract_bounds(contracts, date.today(), year)
        billing_range = billing_bounds(
            app.extensions["preference_get"]("billing_anchors", {}).get(str(m.id) if m else "all"),
            year,
        )
        start, end, range_mode = bounds(
            request.args, year, date.today(), move_in, contract_range, billing_range
        )
        filters = dict(
            year=year,
            period=period,
            range=range_mode,
            meter=m.id if m else "",
            **{"from": start.isoformat(), "to": end.isoformat()},
        )
        if request.args and filters != saved:
            app.extensions["preference_put"]("analytics_filter", filters)
            db.session.commit()
        from analytics_view import chart_labels, meter_card, sort_cards

        labels = chart_labels(start, end, period)
        from energy import role

        kind = app.extensions.get("meter_kind", lambda x: role(x.name))
        cards = [
            meter_card(x, history(x), kind(x), start, end, period)
            for x in meters
            if not x.archived or x == m
        ]
        sort_cards(cards, app.extensions["preference_get"]("meter_order", []))
        return render_template(
            "analytics.html",
            meters=meters,
            m=m,
            year=year,
            period=period,
            cards=cards,
            labels=labels,
            financial=app.extensions["balance_data"](year, start, end),
            start=start,
            end=end,
            range_mode=range_mode,
            move_in=move_in,
            contract_range=contract_range,
            billing_range=billing_range,
            tab=request.args.get("tab", "consumption")
            if request.args.get("tab") in TABS
            else "consumption",
        )
