from models import DeletionSnapshot

"""Versioned logical backup of application data (not credentials)."""
import base64, json, io
from datetime import date
from decimal import Decimal
from sqlalchemy import select, text

EXCLUDED = {"user", "security", "audit_event", "ha_sync_run"}
LIMIT = 9 * 1024 * 1024


def encode(v):
    if isinstance(v, bytes):
        return base64.b64encode(v).decode("ascii")
    if isinstance(v, (date, Decimal)):
        return str(v)
    return v


def decode(v, c):
    if v is None:
        return None
    t = c.type.python_type
    if t is bytes:
        return base64.b64decode(v, validate=True)
    if t is date:
        return date.fromisoformat(v)
    if t is Decimal:
        n = Decimal(v)
        if not n.is_finite():
            raise ValueError("Ungültige Zahl")
        return n
    if c.name == "input_prices" and isinstance(v, dict):
        return v
    if type(v) is not t:
        raise ValueError("Ungültiger Datentyp")
    return v


def register(app, db, auth):
    from flask import request, render_template, send_file, redirect, flash

    def tables():
        return [t for t in db.metadata.sorted_tables if t.name not in EXCLUDED]

    def snapshot(conn):
        data = {
            t.name: [
                {k: encode(v) for k, v in r.items()} for r in conn.execute(select(t)).mappings()
            ]
            for t in tables()
            if t.name != "deletion_snapshot"
        }
        return json.dumps(
            {"format": "meterbalance-data-1", "tables": data}, ensure_ascii=False
        ).encode()

    def before_delete(description):
        from datetime import datetime, timezone

        # Same transaction as deletion; lock all application tables against concurrent writes.
        conn = db.session.connection()
        for t in tables():
            conn.execute(
                text(
                    "LOCK TABLE "
                    + conn.dialect.identifier_preparer.quote(t.name)
                    + " IN SHARE ROW EXCLUSIVE MODE"
                )
            )
        payload = snapshot(conn)
        if len(payload) > LIMIT:
            raise ValueError("Automatische Sicherung zu groß; Löschung abgebrochen")
        db.session.add(
            DeletionSnapshot(
                created=datetime.now(timezone.utc).isoformat(),
                description=description,
                payload=payload,
            )
        )

    app.extensions["before_delete"] = before_delete

    @app.get("/backup/snapshots")
    @auth
    def snapshots():
        return render_template(
            "snapshots.html",
            rows=DeletionSnapshot.query.with_entities(
                DeletionSnapshot.id, DeletionSnapshot.created, DeletionSnapshot.description
            )
            .order_by(DeletionSnapshot.id.desc())
            .all(),
        )

    @app.get("/backup/snapshots/<int:id>")
    @auth
    def snapshot_download(id):
        row = db.get_or_404(DeletionSnapshot, id)
        response = send_file(
            io.BytesIO(row.payload),
            as_attachment=True,
            download_name=f"MeterBalance-vor-Loeschung-{id}.json",
            mimetype="application/json",
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/backup")
    @auth
    def backup_page():
        return render_template("backup.html")

    @app.post("/backup/download")
    @auth
    def backup_download():
        with db.engine.connect().execution_options(isolation_level="REPEATABLE READ") as conn:
            payload = snapshot(conn)
        if len(payload) > LIMIT:
            flash("Sicherung zu groß; PostgreSQL-Dump verwenden.")
            return redirect("/backup")
        response = send_file(
            io.BytesIO(payload),
            as_attachment=True,
            download_name=f"MeterBalance-{date.today()}.json",
            mimetype="application/json",
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.post("/backup/restore")
    @auth
    def backup_restore():
        try:
            if request.form.get("confirm") != "WIEDERHERSTELLEN":
                raise ValueError("Bestätigung fehlt")
            raw = request.files["file"].read(LIMIT + 1)
            if len(raw) > LIMIT:
                raise ValueError("Datei zu groß")
            doc = json.loads(raw)
            ts = [t for t in tables() if t.name != "deletion_snapshot"]
            doc["tables"].setdefault("preference", [])
            doc["tables"].setdefault("supplier_invoice", [])
            doc["tables"].setdefault("energy_settings", [])
            doc["tables"].setdefault("wastewater_tariff", [])
            doc["tables"].setdefault("garden_reminder_log", [])
            if doc["format"] != "meterbalance-data-1" or set(doc["tables"]) != {t.name for t in ts}:
                raise ValueError("Sicherungsformat passt nicht")
            rows = {}
            for t in ts:
                rows[t.name] = []
                for r in doc["tables"][t.name]:
                    if t.name == "tariff" and "input_prices" not in r:
                        r["input_prices"] = None
                    if set(r) != set(t.columns.keys()):
                        raise ValueError("Tabellenschema passt nicht")
                    rows[t.name].append({c.name: decode(r[c.name], c) for c in t.columns})
            with db.engine.begin() as conn:
                from audit import set_origin

                set_origin(conn, "JSON-Wiederherstellung")
                for t in ts:
                    conn.execute(
                        text(
                            "LOCK TABLE "
                            + conn.dialect.identifier_preparer.quote(t.name)
                            + " IN ACCESS EXCLUSIVE MODE"
                        )
                    )
                for t in reversed(ts):
                    conn.execute(t.delete())
                for t in ts:
                    if rows[t.name]:
                        conn.execute(t.insert(), rows[t.name])
                quote = conn.dialect.identifier_preparer.quote
                for table in ts:
                    if "id" not in table.columns or not table.c.id.primary_key:
                        continue
                    sequence = conn.execute(
                        text(
                            "SELECT n.nspname, c.relname FROM pg_class c "
                            "JOIN pg_namespace n ON n.oid = c.relnamespace "
                            "WHERE c.oid = pg_get_serial_sequence(:table, 'id')::regclass"
                        ),
                        {"table": quote(table.name)},
                    ).one_or_none()
                    if sequence is not None:
                        name = ".".join(quote(part) for part in sequence)
                        next_id = max((row["id"] for row in rows[table.name]), default=0) + 1
                        conn.execute(text(f"ALTER SEQUENCE {name} RESTART WITH {max(next_id, 1)}"))
            flash("Anwendungsdaten wiederhergestellt.")
        except Exception:
            app.logger.exception("Wiederherstellung")
            flash("Wiederherstellung fehlgeschlagen. Datenänderungen wurden nicht übernommen.")
        return redirect("/backup")
