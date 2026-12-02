"""Single dedicated scheduler process; never run inside Gunicorn workers."""

import os, time
from datetime import datetime
from zoneinfo import ZoneInfo
from app import app, db
from sqlalchemy import text


def main():
    zone = ZoneInfo(os.getenv("TZ", "Europe/Berlin"))
    target = datetime.strptime(os.getenv("HA_SYNC_TIME", "00:05"), "%H:%M").time()
    last = None
    while True:
        now = datetime.now(zone)
        if now.time() >= target and last != now.date():
            try:
                with app.app_context(), db.engine.connect() as lock:
                    if lock.execute(text("SELECT pg_try_advisory_lock(721208)")).scalar():
                        try:
                            try:
                                app.extensions["scheduled_reminder"](now)
                            except Exception:
                                db.session.rollback()
                                app.logger.exception("Erinnerung fehlgeschlagen")
                            try:
                                app.extensions["audit_prune"]()
                            except Exception:
                                db.session.rollback()
                                app.logger.exception("Audit-Aufbewahrung fehlgeschlagen")
                            results = app.extensions["ha_sync"]()
                            print(results, flush=True)
                            last = now.date()
                        finally:
                            lock.execute(text("SELECT pg_advisory_unlock(721208)"))
            except Exception:
                app.logger.exception("Geplante Ablesung fehlgeschlagen")
        time.sleep(60)


if __name__ == "__main__":
    main()
