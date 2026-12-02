from models import Security
import secrets, hashlib, hmac, io, base64, time
from flask import request, session, redirect, render_template, flash, abort
from werkzeug.security import check_password_hash, generate_password_hash
import pyotp, qrcode
from cryptography.fernet import Fernet


def register_security(app, db, User, auth):
    cipher = Fernet(
        base64.urlsafe_b64encode(hashlib.sha256(app.config["SECRET_KEY"].encode()).digest())
    )

    def sec(uid):
        return db.session.get(Security, uid)

    def begin_login(u):
        session.clear()
        x = sec(u.id)
        if x and x.secret:
            session["pending_uid"] = u.id
            session["pending_at"] = int(time.time())
            return redirect("/otp")
        session["uid"] = u.id
        return redirect("/")

    @app.route("/otp", methods=["GET", "POST"])
    def otp():
        uid = session.get("pending_uid")
        now = int(time.time())
        if not uid or now - session.get("pending_at", 0) > 300:
            return redirect("/login")
        if request.method == "POST":
            x = Security.query.filter_by(id=uid).with_for_update().first_or_404()
            code = request.form.get("code", "").strip()
            valid = False
            if now < (x.blocked or 0):
                flash("Bitte später erneut versuchen")
                return render_template("otp.html")
            t = pyotp.TOTP(cipher.decrypt(x.secret.encode()).decode())
            step = now // 30
            for k in (step - 1, step, step + 1):
                if k > (x.last or -1) and hmac.compare_digest(t.at(k * 30), code):
                    x.last = k
                    valid = True
                    break
            digest = hashlib.sha256(code.encode()).hexdigest()
            codes = (x.codes or "").split(",")
            if digest in codes:
                codes.remove(digest)
                x.codes = ",".join(codes)
                valid = True
            if valid:
                x.failures = 0
                db.session.commit()
                session.clear()
                session["uid"] = uid
                return redirect("/")
            x.failures = (x.failures or 0) + 1
            if x.failures >= 5:
                x.blocked = now + 300
                x.failures = 0
            db.session.commit()
            flash("Code ungültig")
        return render_template("otp.html")

    @app.route("/security", methods=["GET", "POST"])
    @auth
    def security():
        u = db.session.get(User, session["uid"])
        x = sec(u.id)
        codes = []
        qr = None
        if request.method == "POST":
            if not check_password_hash(u.password, request.form.get("password", "")):
                abort(403)
            action = request.form.get("action")
            if action == "password":
                p = request.form.get("new_password", "")
                if len(p) < 12:
                    flash("Mindestens 12 Zeichen")
                    return redirect("/security")
                u.password = generate_password_hash(p)
                db.session.commit()
                flash("Passwort geändert")
            elif action == "setup" and not (x and x.secret):
                session["setup"] = cipher.encrypt(pyotp.random_base32().encode()).decode()
            elif action == "enable" and session.get("setup") and not (x and x.secret):
                secret = cipher.decrypt(session["setup"].encode()).decode()
                if pyotp.TOTP(secret).verify(request.form.get("code", "")):
                    codes = [secrets.token_hex(8) for _ in range(10)]
                    x = x or Security(id=u.id)
                    x.secret = session.pop("setup")
                    x.codes = ",".join(hashlib.sha256(c.encode()).hexdigest() for c in codes)
                    x.last = int(time.time()) // 30
                    db.session.add(x)
                    db.session.commit()
                else:
                    flash("Code ungültig")
            elif action == "disable" and x and x.secret:
                if pyotp.TOTP(cipher.decrypt(x.secret.encode()).decode()).verify(
                    request.form.get("code", "")
                ):
                    db.session.delete(x)
                    db.session.commit()
                    x = None
                else:
                    flash("Code ungültig")
        if session.get("setup") and not (x and x.secret):
            uri = pyotp.TOTP(cipher.decrypt(session["setup"].encode()).decode()).provisioning_uri(
                name=u.name, issuer_name="MeterBalance"
            )
            b = io.BytesIO()
            qrcode.make(uri).save(b, format="PNG")
            qr = base64.b64encode(b.getvalue()).decode()
        return render_template("security.html", enabled=bool(x and x.secret), qr=qr, codes=codes)

    return begin_login
