from models import Attachment, ContractAttachment, ReminderLog, GardenReminderLog
import os, io, smtplib, ssl
from email.message import EmailMessage
from flask import request, render_template, redirect, flash, send_file, abort
from werkzeug.utils import secure_filename


def register(app, db, Meter, Reading, Contract, auth, history):
    def document_lists():
        return (
            db.session.query(Attachment.id, Attachment.meter_id, Attachment.name).all(),
            db.session.query(
                ContractAttachment.id, ContractAttachment.contract_id, ContractAttachment.name
            ).all(),
        )

    app.extensions["document_lists"] = document_lists

    @app.post("/documents/<scope>/<int:owner>")
    @auth
    def documents(scope, owner):
        if scope == "meter":
            m = db.get_or_404(Meter, owner)
            model = Attachment
            field = "meter_id"
        elif scope == "contract":
            c = db.get_or_404(Contract, owner)
            m = db.get_or_404(Meter, c.meter_id)
            model = ContractAttachment
            field = "contract_id"
        else:
            abort(404)
        try:
            action = request.form.get("action")
            if action == "upload":
                f = request.files["file"]
                data = f.read(5 * 1024 * 1024 + 1)
                if not data or len(data) > 5 * 1024 * 1024:
                    raise ValueError("Datei maximal 5 MB und nicht leer")
                db.session.add(
                    model(
                        **{
                            field: owner,
                            "name": (secure_filename(f.filename) or "Anhang")[:200],
                            "data": data,
                        }
                    )
                )
            elif action == "delete":
                a = model.query.filter_by(
                    id=int(request.form["document_id"]), **{field: owner}
                ).first_or_404()
                db.session.delete(a)
            else:
                raise ValueError("Unbekannte Aktion")
            db.session.commit()
            flash("Dokument gespeichert" if action == "upload" else "Dokument gelöscht")
        except (ValueError, KeyError) as e:
            db.session.rollback()
            flash(str(e))
        return redirect("/manage#meter-" + str(m.id))

    @app.get("/contract-attachment/<int:id>")
    @auth
    def contract_attachment(id):
        a = db.get_or_404(ContractAttachment, id)
        return send_file(
            io.BytesIO(a.data),
            as_attachment=True,
            download_name=a.name,
            mimetype="application/octet-stream",
        )

    @app.route("/tools", methods=["GET", "POST"])
    @auth
    def tools():
        if request.method == "POST":
            try:
                action = request.form["action"]
                if action == "attachment":
                    m = db.get_or_404(Meter, int(request.form["meter_id"]))
                    f = request.files["file"]
                    data = f.read(5 * 1024 * 1024 + 1)
                    if not data or len(data) > 5 * 1024 * 1024:
                        raise ValueError("Datei maximal 5 MB")
                    db.session.add(
                        Attachment(
                            meter_id=m.id, name=secure_filename(f.filename) or "Anhang", data=data
                        )
                    )
                    db.session.commit()
                elif action == "contract_attachment":
                    c = db.get_or_404(Contract, int(request.form["contract_id"]))
                    f = request.files["file"]
                    data = f.read(5 * 1024 * 1024 + 1)
                    if not data or len(data) > 5 * 1024 * 1024:
                        raise ValueError("Datei maximal 5 MB")
                    db.session.add(
                        ContractAttachment(
                            contract_id=c.id,
                            name=secure_filename(f.filename) or "Anhang",
                            data=data,
                        )
                    )
                    db.session.commit()
                elif action == "mail":
                    send_mail("MeterBalance Test", "SMTP-Verbindung erfolgreich.")
                else:
                    raise ValueError("Unbekannte Aktion")
                flash("Aktion erfolgreich")
            except Exception as e:
                db.session.rollback()
                app.logger.exception("Systemaktion")
                flash(
                    "Aktion fehlgeschlagen: "
                    + (str(e) if isinstance(e, ValueError) else type(e).__name__)
                )
            return redirect("/tools")
        return render_template(
            "tools.html",
            meters=Meter.query.order_by(Meter.name).all(),
            attachments=Attachment.query.all(),
            contracts=Contract.query.all(),
            contract_attachments=ContractAttachment.query.all(),
        )

    @app.get("/attachment/<int:id>")
    @auth
    def attachment(id):
        a = db.get_or_404(Attachment, id)
        return send_file(
            io.BytesIO(a.data),
            as_attachment=True,
            download_name=a.name,
            mimetype="application/octet-stream",
        )

    def scheduled_reminder(now):
        garden_days = os.getenv("GARDEN_REMINDER_DAYS", "").strip()
        if garden_days and now.month == 11:
            targets = sorted(set(int(x) for x in garden_days.split(",")))
            if any(not 1 <= x <= 30 for x in targets):
                raise ValueError("GARDEN_REMINDER_DAYS: 1–30")
            for target_day in targets:
                key = now.date().replace(day=target_day)
                if now.day >= target_day and not db.session.get(GardenReminderLog, key):
                    send_mail(
                        "MeterBalance Gartenwasser",
                        "Bitte Wasser außen ablesen und rechtzeitig an die Stadt melden. Meldefrist prüfen.",
                    )
                    db.session.add(GardenReminderLog(day=key))
                    db.session.commit()
        target = int(os.getenv("REMINDER_DAY", "0"))
        if not target:
            return
        if not 1 <= target <= 28:
            raise ValueError("REMINDER_DAY muss 1–28 sein")
        if now.day < target:
            return
        key = now.date().replace(day=1)
        if db.session.get(ReminderLog, key):
            return
        send_mail(
            "MeterBalance Ablesung",
            "Bitte manuelle Zählerstände erfassen und automatische Ablesungen prüfen.",
        )
        db.session.add(ReminderLog(day=key))
        db.session.commit()

    app.extensions["scheduled_reminder"] = scheduled_reminder

    @app.cli.command("reminder")
    def reminder():
        send_mail(
            "MeterBalance Ablesung",
            "Bitte manuelle Zählerstände erfassen und automatische Ablesungen prüfen.",
        )


def send_mail(subject, body):
    host = os.getenv("SMTP_HOST")
    recipient = os.getenv("SMTP_TO")
    sender = os.getenv("SMTP_FROM")
    if not all((host, recipient, sender)):
        raise ValueError("SMTP_HOST, SMTP_TO und SMTP_FROM konfigurieren")
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=15) as s:
        s.starttls(context=ssl.create_default_context())
        if os.getenv("SMTP_USER"):
            s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        s.send_message(msg)
