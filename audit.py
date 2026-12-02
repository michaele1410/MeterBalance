from models import AuditEvent

"""Transactional PostgreSQL audit trail; explicit field allowlist."""
from sqlalchemy import text, event
from datetime import datetime, timezone, timedelta
from contextvars import ContextVar
from contextlib import contextmanager

_origin = ContextVar("audit_origin", default=None)


@contextmanager
def origin_scope(origin):
    token = _origin.set(origin)
    try:
        yield
    finally:
        _origin.reset(token)


def resolve_origin(endpoint=None):
    return _origin.get() or ("Web: " + endpoint if endpoint else "Hintergrund / CLI")


def retention_days(value):
    n = int(value)
    if not 0 <= n <= 36500:
        raise ValueError("Aufbewahrung: 0 bis 36500 Tage")
    return n


def set_origin(conn, origin):
    conn.execute(
        text("SELECT set_config('meterbalance.origin', :origin, true)"), {"origin": origin}
    )


FIELDS = {
    "meter": "id name unit number archived",
    "reading": "id meter_id day value number reset source",
    "contract": "id meter_id provider start end rate base vat advance",
    "tariff": "id contract_id start rate base vat capacity wastewater",
    "advance": "id contract_id start amount",
    "wastewater_tariff": "id meter_id start rate",
    "supplier_invoice": "id meter_id start end amount",
    "attachment": "id meter_id name",
    "contract_attachment": "id contract_id name",
    "energy_settings": "id ac solar",
}


def install(conn):
    conn.execute(
        text("""CREATE OR REPLACE FUNCTION mb_audit_change() RETURNS trigger LANGUAGE plpgsql AS $$
 DECLARE b jsonb; a jsonb; keys text[]; k text; before_data jsonb := '{}'::jsonb; after_data jsonb := '{}'::jsonb;
 BEGIN
 keys := string_to_array(TG_ARGV[0], ' ');
 IF TG_OP <> 'INSERT' THEN b := to_jsonb(OLD); END IF;
 IF TG_OP <> 'DELETE' THEN a := to_jsonb(NEW); END IF;
 IF TG_OP = 'UPDATE' AND a = b THEN RETURN NEW; END IF;
 FOREACH k IN ARRAY keys LOOP
  IF b ? k THEN before_data := before_data || jsonb_build_object(k,b->k); END IF;
  IF a ? k THEN after_data := after_data || jsonb_build_object(k,a->k); END IF;
 END LOOP;
 INSERT INTO audit_event(created,table_name,operation,before_data,after_data,origin)
 VALUES (clock_timestamp(),TG_TABLE_NAME,TG_OP,before_data,after_data,COALESCE(NULLIF(current_setting('meterbalance.origin',true),''),'Datenbank / unbekannt'));
 IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
 RETURN NEW;
 END $$""")
    )
    for table, fields in FIELDS.items():
        conn.execute(text(f"DROP TRIGGER IF EXISTS mb_audit ON {table}"))
        conn.execute(
            text(
                f"CREATE TRIGGER mb_audit AFTER INSERT OR UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION mb_audit_change('{fields}')"
            )
        )


def register(app, db, auth):
    from flask import request, render_template, has_request_context, redirect, flash, Response
    import json
    from sqlalchemy.orm import Session

    @event.listens_for(Session, "after_begin")
    def audit_origin(session, transaction, connection):
        if connection.dialect.name == "postgresql" and not transaction.nested:
            origin = resolve_origin(
                (request.endpoint or "unbekannt") if has_request_context() else None
            )
            set_origin(connection, origin[:80])

    def prune():
        days = retention_days(app.extensions["preference_get"]("audit_retention", 0))
        if days:
            AuditEvent.query.filter(
                AuditEvent.created < datetime.now(timezone.utc) - timedelta(days=days)
            ).delete(synchronize_session=False)
        db.session.commit()

    app.extensions["audit_prune"] = prune

    @app.post("/settings/audit/retention")
    @auth
    def audit_retention():
        try:
            days = retention_days(request.form.get("days", "0"))
            if days and request.form.get("confirm") != "LOESCHEN":
                raise ValueError("Bestätigung fehlt")
            app.extensions["preference_put"]("audit_retention", days)
            prune()
            flash("Aufbewahrung gespeichert")
        except ValueError as e:
            db.session.rollback()
            flash(str(e))
        return redirect("/settings/audit")

    @app.get("/settings/audit/export")
    @auth
    def audit_export():
        from flask import stream_with_context

        def generate():
            for r in AuditEvent.query.order_by(AuditEvent.id).yield_per(500):
                yield (
                    json.dumps(
                        dict(
                            id=r.id,
                            created=r.created.isoformat(),
                            table=r.table_name,
                            operation=r.operation,
                            origin=r.origin,
                            before=r.before_data,
                            after=r.after_data,
                        ),
                        ensure_ascii=False,
                    )
                    + "\n"
                )

        return Response(
            stream_with_context(generate()),
            mimetype="application/x-ndjson",
            headers={
                "Content-Disposition": "attachment; filename=MeterBalance-Audit.jsonl",
                "Cache-Control": "no-store",
            },
        )

    @app.get("/settings/audit")
    @auth
    def audit_page():
        table = request.args.get("table", "")
        page = max(1, request.args.get("page", 1, type=int))
        q = AuditEvent.query
        if table in FIELDS:
            q = q.filter_by(table_name=table)
        rows = q.order_by(AuditEvent.id.desc()).offset((page - 1) * 50).limit(51).all()
        return render_template(
            "audit.html",
            rows=rows[:50],
            more=len(rows) > 50,
            page=page,
            table=table,
            tables=FIELDS,
            retention=app.extensions["preference_get"]("audit_retention", 0),
        )
