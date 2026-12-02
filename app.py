from reading_rules import counter_delta
from models import db, User, Meter, Reading, Contract
import os
from datetime import date
from decimal import Decimal
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import URL
from jinja2 import Undefined
from werkzeug.security import check_password_hash

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ["SECRET_KEY"],
    SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL")
    or URL.create(
        "postgresql+psycopg",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASS"),
        host=os.getenv("DB_HOST"),
        database=os.getenv("DB_NAME"),
    ),
    MAX_CONTENT_LENGTH=10 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "true") == "true",
)
db.init_app(app)
csrf = CSRFProtect(app)


@app.after_request
def response_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "same-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    if response.mimetype == "text/html":
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        )
        response.headers["Cache-Control"] = "no-store"
    return response


def auth(f):
    @wraps(f)
    def inner(*a, **k):
        if not session.get("uid"):
            return redirect(url_for("login"))
        return f(*a, **k)

    return inner


def num(v, signed=False):
    n = Decimal(str(v).replace(",", "."))
    if not n.is_finite() or (not signed and n < 0):
        raise ValueError("Ungültiger Zahlenwert")
    return n


def is_temperature(m):
    return app.extensions["meter_kind"](m) == "temperature"


def day(v):
    return date.fromisoformat(v)


def history(m):
    return Reading.query.filter_by(meter_id=m.id).order_by(Reading.day, Reading.id).all()


def usage(rows):
    out = []
    prev = None
    for r in rows:
        delta = counter_delta(prev, r) if prev is not None else None
        out.append((r, delta))
        prev = r
    return out


@app.template_filter("de")
def german(value, places=3):
    if value is None or isinstance(value, Undefined):
        return "–"
    return f"{value:,.{places}f}".translate(str.maketrans(",.", ".,"))


@app.template_filter("datum")
def german_date(value):
    return value.strftime("%d.%m.%Y") if value else "–"


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = User.query.filter_by(name=request.form["name"]).first()
        if u and check_password_hash(u.password, request.form["password"]):
            return begin_login(u)
        flash("Anmeldung fehlgeschlagen")
    return render_template("login.html")


@app.post("/logout")
def logout():
    session.clear()
    return redirect("/login")


@app.get("/")
@auth
def index():
    return redirect("/analytics")


@app.get("/settings")
@auth
def settings():
    return render_template("settings.html")


@app.cli.command("init-db")
def init_db():
    from migrations import initialize_database

    initialize_database()


from reading_routes import register_batch
from meter_routes import register as register_meters
from transfer_routes import register as register_transfer
from analytics_routes import register as register_analytics

register_batch(app, auth, history, is_temperature)
register_meters(app, auth, history, usage, is_temperature)
register_transfer(app, auth, history, usage, day, is_temperature)
register_analytics(app, auth, history)

from extensions import register

begin_login = register(app, db, User, Meter, Reading, Contract, auth, history, usage, num, day)

from extras import register as register_extras

register_extras(app, db, Meter, Reading, Contract, auth, history)


@app.get("/healthz")
def healthz():
    from sqlalchemy import text

    try:
        db.session.execute(text("SELECT 1"))
        return {"status": "ok"}
    except Exception:
        db.session.rollback()
        return {"status": "unavailable"}, 503


from backup import register as register_backup

register_backup(app, db, auth)

from data_admin import register as register_data

register_data(app, db, Meter, Reading, auth, history)

from preferences import register as register_preferences

register_preferences(app, db, auth)
from quality import register as register_quality

register_quality(app, auth, Meter, history, Contract)
from invoices import register as register_invoices

register_invoices(app, db, auth, Meter)

from audit import register as register_audit

register_audit(app, db, auth)
