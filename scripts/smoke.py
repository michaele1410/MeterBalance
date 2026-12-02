"""Run against disposable PostgreSQL only, after init-db."""

from app import app, db, Meter, Reading
import sys, io, re
from datetime import date
from decimal import Decimal

with app.app_context():
    assert db.engine.dialect.name == "postgresql"
    old = Meter.query.filter_by(name="CI smoke water").first()
    if old:
        Reading.query.filter_by(meter_id=old.id).delete()
        db.session.delete(old)
        db.session.commit()
    m = Meter(name="CI smoke water", unit="m³", number="CI", archived=False)
    db.session.add(m)
    db.session.flush()
    db.session.add_all(
        [
            Reading(meter_id=m.id, day=date(2024, 12, 30), value=Decimal(0), number="CI"),
            Reading(meter_id=m.id, day=date(2025, 1, 3), value=Decimal(4), number="CI"),
        ]
    )
    db.session.commit()
    mid = m.id
    db.session.rollback()
    try:
        with app.test_client() as client:
            from app import User

            with client.session_transaction() as session:
                session["uid"] = User.query.first().id
            root = client.get("/")
            assert root.status_code == 302 and root.headers.get("Location") == "/analytics", (
                root.status_code,
                root.headers.get("Location"),
            )
            landing = client.get("/", follow_redirects=True)
            assert landing.status_code == 200 and landing.request.path == "/analytics", (
                landing.status_code,
                landing.request.path,
            )
            for path in [
                "/batch",
                "/manage",
                "/settings",
                "/settings/general",
                "/settings/quality",
                "/analytics?range=custom&from=2024-12-30&to=2025-01-02",
                "/analytics?tab=finance&year=2025",
                "/analytics?tab=energy&year=2025",
                "/analytics?tab=tariffs&year=2025",
            ]:
                response = client.get(path)
                assert response.status_code == 200, (path, response.status_code)
            response = client.get("/balance?year=2025", follow_redirects=True)
            assert response.status_code == 200 and response.request.path == "/analytics"
            response = client.get("/analytics?year=2025")
            assert b"CI smoke water" in response.data
            response = client.get("/backup")
            token = (
                re.search(rb'name="csrf_token" value="([^"]+)"', response.data).group(1).decode()
            )
            backup = client.post("/backup/download", data={"csrf_token": token})
            assert backup.status_code == 200 and backup.mimetype == "application/json"
            db.session.rollback()
            restored = client.post(
                "/backup/restore",
                data={
                    "csrf_token": token,
                    "confirm": "WIEDERHERSTELLEN",
                    "file": (io.BytesIO(backup.data), "backup.json"),
                },
                follow_redirects=True,
            )
            assert "Anwendungsdaten wiederhergestellt." in restored.get_data(as_text=True)
            db.session.expire_all()
            assert Reading.query.filter_by(meter_id=mid).count() == 2
    finally:
        if "--keep-fixture" not in sys.argv:
            Reading.query.filter_by(meter_id=m.id).delete()
            db.session.delete(m)
            db.session.commit()
