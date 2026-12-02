from datetime import date
from decimal import Decimal
from tariffs import effective
from energy_settings import flags


def register_balance(
    app, db, Meter, Contract, Tariff, Advance, WastewaterTariff, EnergySettings, history, kind
):
    def balance_data(year, start=None, end=None):
        from energy import daily, tariff_at, electricity_balance
        from datetime import timedelta
        import calendar
        from price_units import daily_fixed

        start = start or date(year, 1, 1)
        end = end or date(year, 12, 31)
        from ranges import buckets, range_profile

        keys, key = buckets(start, end, "month")
        labels = [f"{m:02d}/{y}" for y, m in keys]
        from reporting import (
            contract_window,
            day_class,
            finance_summary,
            heat_weather,
            weather_diagnostics,
            monthly_recommendation,
            normalized_weather_comparison,
        )
        from preferences import heating_settings

        room, limit = heating_settings(*app.extensions["preference_get"]("heating", ["20", "15"]))
        series = []
        costs = []
        meters = Meter.query.filter_by(archived=False).all()
        data = {m.id: dict(daily(history(m))) for m in meters}
        roles = {m.id: kind(m) for m in meters}
        for m in meters:
            k = roles[m.id]
            rows = history(m)
            vals = range_profile(rows, start, end, "month", k == "temperature")["values"]
            series.append(dict(name=m.name, unit=m.unit, values=vals))
            if k not in ("import", "export", "water", "heat"):
                continue
            cs = Contract.query.filter_by(meter_id=m.id).all()
            ts = Tariff.query.all()
            adv = Advance.query.all()
            total = Decimal(0)
            paid = Decimal(0)
            missing = 0
            days = 0
            advance_missing = 0
            before = 0
            outside = 0
            actual_costs = {}
            actual_advances = {}
            water_parts = {}
            sewer = (
                WastewaterTariff.query.filter_by(meter_id=m.id)
                .order_by(WastewaterTariff.start)
                .all()
            )

            def sewer_rate(d, t):
                row = effective(sewer, d)
                return row.rate if row else (t.wastewater if t else None)

            for d, v in data[m.id].items():
                if not start <= d <= end or d >= date.today():
                    continue
                days += 1
                classification = day_class(cs, d)
                if classification == "before":
                    before += 1
                    continue
                if classification == "outside":
                    outside += 1
                    continue
                c, t = tariff_at(cs, ts, d)
                if not t or t.rate is None or (k == "water" and sewer_rate(d, t) is None):
                    missing += 1
                    continue
                amount = v * t.rate
                if k == "water":
                    gardens = [data[g.id].get(d) for g in meters if roles[g.id] == "garden"]
                    if any(x is None for x in gardens) or sum(gardens) > v:
                        missing += 1
                        continue
                    water_parts[d] = (
                        v * t.rate + daily_fixed(t, d),
                        (v - sum(gardens)) * sewer_rate(d, t),
                        sum(gardens) * sewer_rate(d, t),
                    )
                    amount += water_parts[d][1]
                n = Decimal(calendar.monthrange(d.year, d.month)[1])
                amount += daily_fixed(t, d)
                total += amount
                actual_costs[d] = amount
                aa = [a for a in adv if a.contract_id == c.id and a.start <= d]
                if aa:
                    actual_advances[d] = max(aa, key=lambda a: a.start).amount / n
                    paid += actual_advances[d]
                else:
                    advance_missing += 1
            from forecasting import tariff_projection

            def future_price(d, v):
                c, t = tariff_at(cs, ts, d)
                if not t or t.rate is None or (k == "water" and sewer_rate(d, t) is None):
                    return None
                amount = v * t.rate
                if k == "water":
                    # Forecast garden share separately using observed, matched days.
                    garden_total = sum(
                        sum(data[g.id].get(x, 0) for g in meters if roles[g.id] == "garden")
                        for x in actual_costs
                    )
                    water_total = sum(data[m.id][x] for x in actual_costs)
                    share = garden_total / water_total if water_total else Decimal(0)
                    amount += v * (1 - share) * sewer_rate(d, t)
                return amount + daily_fixed(t, d)

            curve = {}
            from forecasting import weather_model

            temps = [t for t in meters if roles[t.id] == "temperature" and t.unit == "°C"]
            model = (
                weather_model(
                    data[m.id],
                    {r.day: r.value for r in history(temps[0])},
                    actual_costs,
                    date.today(),
                    room,
                    limit,
                )
                if k == "heat" and len(temps) == 1
                else None
            )
            projection, method = (
                tariff_projection(
                    year,
                    date.today(),
                    data[m.id],
                    actual_costs,
                    future_price,
                    curve=curve,
                    start=max(start, contract_window(cs, start.year)),
                    end=end + timedelta(days=1),
                    weather=model,
                    dated_curve=True,
                )
                if start <= date.today() <= end and (end - start).days >= 30
                else (None, None)
            )
            forecast_start = max(start, contract_window(cs, start.year))
            observed = sorted(actual_costs)
            cutoff = observed[-1] + timedelta(days=1) if observed else forecast_start
            gaps = [
                forecast_start + timedelta(days=i)
                for i in range(max(0, (cutoff - forecast_start).days))
                if forecast_start + timedelta(days=i) not in actual_costs
            ]
            future_days = (
                [cutoff + timedelta(days=i) for i in range(max(0, (end - cutoff).days + 1))]
                if start <= date.today() <= end
                else []
            )
            diagnostics = dict(
                gaps=len(gaps),
                first_gap=gaps[0] if gaps else None,
                observed=len(observed),
                future_tariff_missing=sum(future_price(d, Decimal(0)) is None for d in future_days),
                weather_missing=sum(model(d) is None for d in future_days) if model else None,
                model_ready=model is not None,
                active=start <= date.today() <= end,
            )
            forecast_advance = None
            if projection is not None:
                from reporting import projected_advances

                forecast_advance = projected_advances(
                    cs, adv, max(start, contract_window(cs, start.year)), end
                )
            from dashboard import monthly_money

            expected = max(0, (min(end, date.today() - timedelta(days=1)) - start).days + 1)
            costs.append(
                dict(
                    diagnostics=diagnostics,
                    recommended=monthly_recommendation(
                        projection, max(start, contract_window(cs, start.year)), end, k == "export"
                    ),
                    forecast_advance=forecast_advance,
                    expected=expected,
                    monthly=monthly_money(
                        data[m.id], actual_costs, actual_advances, year, start, end
                    ),
                    curve=[
                        float(curve[y, month]) if (y, month) in curve else None for y, month in keys
                    ]
                    if projection is not None
                    else None,
                    water_parts=[sum(x[i] for x in water_parts.values()) for i in range(3)]
                    if k == "water" and days and not missing
                    else None,
                    projection=projection,
                    method=method,
                    name=m.name,
                    total=total if actual_costs else None,
                    missing=missing,
                    before=before,
                    outside=outside,
                    forecast_start=max(start, contract_window(cs, start.year)),
                    days=days,
                    paid=paid if actual_advances else None,
                    comparable_total=sum(actual_costs[d] for d in actual_advances)
                    if actual_advances
                    else None,
                    income=k == "export",
                )
            )
        energy = []
        factor = {"Wh": Decimal(".001"), "kWh": Decimal(1), "MWh": Decimal(1000)}
        required = ("import", "export", "pv", "bkw", "charge", "discharge")
        groups = {
            k: [
                {d: v * factor[m.unit] for d, v in data[m.id].items()}
                for m in meters
                if roles[m.id] == k and m.unit in factor
            ]
            for k in required
        }
        from energy import coverage, partial_months

        status, common = coverage(groups, start, end, date.today())
        ac, solar = flags(db.session.get(EnergySettings, 1))
        partial = partial_months(groups, keys, start, end, date.today())
        for y, month in keys:
            ds = [d for d in common if d.year == y and d.month == month]
            if not ds:
                continue
            v = {k: sum(x[d] for x in g for d in ds) for k, g in groups.items()}
            energy.append(
                dict(
                    month=month,
                    label=f"{month:02d}/{y}",
                    days=len(ds),
                    **electricity_balance(v, ac, solar),
                )
            )
        from dashboard import energy_overview

        weather = []
        for h in meters:
            if roles[h.id] != "heat":
                continue
            for t in meters:
                if roles[t.id] != "temperature" or t.unit != "°C":
                    continue
                pairs = heat_weather(
                    data[h.id],
                    {r.day: r.value for r in history(t)},
                    start,
                    end,
                    date.today(),
                    room,
                    limit,
                )
                if pairs:
                    weather.append(
                        dict(
                            comparison=normalized_weather_comparison(
                                pairs,
                                data[h.id],
                                {r.day: r.value for r in history(t)},
                                date.today(),
                                room,
                                limit,
                            ),
                            diagnostics=weather_diagnostics(pairs),
                            points=[
                                dict(
                                    label=x[0].isoformat(),
                                    heat=float(x[1]),
                                    temp=float(x[2]),
                                    degree=float(x[3]),
                                )
                                for x in pairs
                            ],
                            room=float(room),
                            limit=float(limit),
                            heat=h.name,
                            unit=h.unit,
                            temp=t.name,
                            days=len(pairs),
                            usage=sum(x[1] for x in pairs),
                            degree=sum(x[3] for x in pairs),
                            mean=sum(x[2] for x in pairs) / len(pairs),
                        )
                    )
        return dict(
            summary=finance_summary(costs),
            weather=weather,
            common_start=min(common) if common else None,
            common_end=max(common) if common else None,
            year=year,
            labels=labels,
            start=start,
            end=end,
            series=series,
            costs=costs,
            energy=energy,
            energy_status=status,
            energy_partial=partial,
            energy_ac=ac,
            energy_solar=solar,
            energy_overview=energy_overview(energy),
            tariff_history=[
                (m.name, c, t)
                for m in meters
                for c in Contract.query.filter_by(meter_id=m.id).all()
                for t in Tariff.query.filter_by(contract_id=c.id).order_by(Tariff.start).all()
            ],
        )

    app.extensions["balance_data"] = balance_data
