import csv
import io
import json
import os
import secrets
from datetime import date
from flask import Response, abort, flash, redirect, render_template, request
from models import db, Meter, Reading


def spreadsheet_text(value):
    """Keep text fields from becoming formulas when a CSV opens in a spreadsheet."""
    if value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def register(app, auth, history, usage, day, is_temperature):
    @app.get("/export")
    @auth
    def export():
        from universal import HEAD

        s = io.StringIO()
        w = csv.writer(s, delimiter=";")
        w.writerow(HEAD)
        for m in Meter.query.order_by(Meter.name):
            for r in history(m):
                w.writerow(
                    [
                        r.day,
                        spreadsheet_text(m.name or ""),
                        spreadsheet_text(r.number or ""),
                        r.value,
                        spreadsheet_text(m.unit or ""),
                        "Ja" if r.reset else "Nein",
                        spreadsheet_text(r.note or ""),
                    ]
                )
        return Response(
            "\ufeff" + s.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=ablesungen.csv"},
        )

    @app.route("/import", methods=["GET", "POST"])
    @auth
    def import_excel():
        from universal import parse, convert, validate

        rows = []
        if request.method == "POST":
            try:
                rows = (
                    json.loads(request.form["rows"])
                    if "confirm" in request.form
                    else parse(request.files["file"])
                )
                if "confirm" in request.form:
                    for name in sorted({x["name"] for x in rows}):
                        group = [x for x in rows if x["name"] == name]
                        m = Meter.query.filter_by(name=name).with_for_update().first()
                        if not m:
                            m = Meter(name=name, unit=group[0]["unit"], number=group[0]["number"])
                            db.session.add(m)
                            db.session.flush()
                        for x in sorted(group, key=lambda x: (x["day"], x["reset"])):
                            d = day(x["day"])
                            v = convert(x["value"], x["unit"], m.unit)
                            if d > date.today():
                                raise ValueError("Zukunftsdatum")
                            r = Reading.query.filter_by(
                                meter_id=m.id, day=d, number=x["number"]
                            ).first()
                            if r and request.form.get("mode") != "replace":
                                continue
                            if not r:
                                r = Reading(meter_id=m.id, day=d, number=x["number"])
                                db.session.add(r)
                            r.value = v
                            r.reset = x["reset"]
                            r.note = x["note"]
                            r.source = "excel"
                        db.session.flush()
                        existing = history(m)
                        validate(existing, is_temperature(m))
                        m.number = existing[-1].number
                    db.session.commit()
                    flash("Import gespeichert")
                    return redirect("/")
            except Exception as e:
                db.session.rollback()
                flash(
                    "Import fehlgeschlagen: " + str(e)
                    if isinstance(e, ValueError)
                    else "Import fehlgeschlagen: Format prüfen"
                )
                rows = []
        return render_template("import.html", rows=rows, payload=json.dumps(rows))

    @app.get("/api/v1/meters")
    def api():
        token = os.getenv("API_TOKEN", "")
        supplied = request.headers.get("Authorization", "")
        if not token or not secrets.compare_digest(supplied.encode(), ("Bearer " + token).encode()):
            abort(401)
        return [
            {
                "id": m.id,
                "name": m.name,
                "unit": m.unit,
                "value": str(r[-1].value) if (r := history(m)) else None,
                "date": r[-1].day.isoformat() if r else None,
            }
            for m in Meter.query.filter_by(archived=False)
        ]

    @app.get("/import-template.xlsx")
    @app.get("/export.xlsx")
    @auth
    def export_xlsx():
        from openpyxl import Workbook
        from flask import send_file

        wb = Workbook()
        ws = wb.active
        ws.title = "Ablesungen"
        from universal import HEAD

        ws.append(HEAD)
        for m in Meter.query.order_by(Meter.name) if request.path == "/export.xlsx" else []:
            for r, d in usage(history(m)):
                ws.append(
                    [
                        r.day,
                        m.name,
                        r.number,
                        str(r.value),
                        m.unit,
                        "Ja" if r.reset else "Nein",
                        r.note,
                    ]
                )
                for cell in ws[ws.max_row]:
                    if cell.data_type == "f":
                        cell.data_type = "s"
        ws.column_dimensions["C"].number_format = "@"
        ws.freeze_panes = "A2"
        ws.auto_filter.ref = ws.dimensions
        out = io.BytesIO()
        wb.save(out)
        out.seek(0)
        return send_file(out, as_attachment=True, download_name="MeterBalance-Ablesungen.xlsx")
