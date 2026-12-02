"""Integration suite for a disposable PostgreSQL database initialized by init-db."""

import csv
import io
import os
import re
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from sqlalchemy import inspect, text

from app import app
from migrations import initialize_database
from models import Advance, AuditEvent, Contract, Meter, Reading, Tariff, db


def csrf(response):
    match = re.search(rb'name="csrf_token" value="([^"]+)"', response.data)
    if not match:
        raise AssertionError("CSRF token missing from HTML form")
    return match.group(1).decode()


def login(client):
    token = csrf(client.get("/login"))
    response = client.post(
        "/login",
        data={
            "csrf_token": token,
            "name": os.getenv("ADMIN_USER", "admin"),
            "password": os.environ["ADMIN_PASSWORD"],
        },
    )
    if response.status_code != 302 or response.location != "/":
        raise AssertionError("Test account login failed")


class PostgresRegression(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        login(self.client)
        with app.app_context():
            meter = Meter(
                name="CI regression meter",
                unit="kWh",
                number="001",
                entity="sensor.regression",
                archived=False,
            )
            db.session.add(meter)
            db.session.flush()
            self.meter_id = meter.id
            db.session.commit()

    def tearDown(self):
        with app.app_context():
            Reading.query.filter_by(meter_id=self.meter_id).delete()
            contracts = Contract.query.filter_by(meter_id=self.meter_id).all()
            for contract in contracts:
                Tariff.query.filter_by(contract_id=contract.id).delete()
                Advance.query.filter_by(contract_id=contract.id).delete()
                db.session.delete(contract)
            db.session.delete(db.session.get(Meter, self.meter_id))
            db.session.commit()

    def test_existing_database_migration_is_repeatable(self):
        with app.app_context():
            day = date(2020, 1, 1)
            contract = Contract(
                meter_id=self.meter_id,
                start=day,
                rate=Decimal("2"),
                base=Decimal("10"),
                vat=Decimal("19"),
                advance=Decimal("50"),
            )
            db.session.add(contract)
            db.session.flush()
            key = contract.id
            db.session.commit()

            self.assertEqual(Tariff.query.count(), 0, "Use an empty, disposable test database")
            db.session.execute(text("ALTER TABLE tariff DROP COLUMN input_prices"))
            # Downgrade the precision on empty tariff columns in the disposable schema.
            db.session.execute(text("ALTER TABLE tariff ALTER COLUMN base TYPE NUMERIC(14,2)"))
            db.session.execute(text("ALTER TABLE tariff ALTER COLUMN capacity TYPE NUMERIC(14,2)"))
            db.session.commit()
            initialize_database()
            initialize_database()
            cols = {c["name"]: c["type"] for c in inspect(db.engine).get_columns("tariff")}
            self.assertIn("input_prices", cols)
            self.assertEqual((cols["base"].precision, cols["base"].scale), (20, 8))
            self.assertEqual((cols["capacity"].precision, cols["capacity"].scale), (20, 8))
            tariff = Tariff.query.filter_by(contract_id=key).one()
            self.assertEqual(
                (tariff.start, tariff.rate, tariff.base), (day, Decimal("2.38"), Decimal("11.90"))
            )
            self.assertEqual(Advance.query.filter_by(contract_id=key).one().amount, Decimal("50"))

    def test_security_and_manual_batch_validation(self):
        self.assertEqual(app.test_client().get("/manage").location, "/login")
        self.assertEqual(self.client.post("/batch", data={}).status_code, 400)
        form = self.client.get("/batch")
        self.assertIn("script-src 'self'", form.headers["Content-Security-Policy"])
        self.assertEqual(form.headers["Cache-Control"], "no-store")
        day = date.today() - timedelta(days=2)
        token = csrf(form)
        self.client.post(
            "/reading",
            data={
                "csrf_token": token,
                "meter_id": self.meter_id,
                "day": day.isoformat(),
                "number": "001",
                "value": "12,5000004",
            },
        )
        result = self.client.post(
            "/batch",
            data={
                "csrf_token": token,
                "day": (day + timedelta(days=1)).isoformat(),
                f"number_{self.meter_id}": "001",
                f"value_{self.meter_id}": "11",
            },
            follow_redirects=True,
        )
        self.assertIn("Zählerwechsel oder Stand prüfen", result.get_data(as_text=True))
        with app.app_context():
            reading = Reading.query.filter_by(meter_id=self.meter_id).one()
            self.assertEqual(reading.value, Decimal("12.500000"))
            event = (
                AuditEvent.query.filter_by(table_name="reading", operation="INSERT")
                .order_by(AuditEvent.id.desc())
                .first()
            )
            self.assertEqual(event.after_data["id"], reading.id)
            self.assertEqual(event.origin, "Web: reading")

    def test_postgresql_serializes_two_writers_for_same_meter_and_day(self):
        def write(number):
            client = app.test_client()
            login(client)
            token = csrf(client.get("/batch"))
            return client.post(
                "/reading",
                data={
                    "csrf_token": token,
                    "meter_id": self.meter_id,
                    "day": date.today().isoformat(),
                    "number": number,
                    "value": "13",
                    "reset": "on",
                },
            ).status_code

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(write, ("002", "003"))), [302, 302])
        with app.app_context():
            self.assertEqual(Reading.query.filter_by(meter_id=self.meter_id).count(), 1)

    def test_csv_import_and_spreadsheet_exports(self):
        day = date.today() - timedelta(days=1)
        token = csrf(self.client.get("/import"))
        content = (
            "Datum;Zähler;Zählernummer;Zählerstand;Einheit;Zählerwechsel;Bemerkung\n"
            f"{day};CI regression meter;001;12,5;kWh;Nein;=1+2\n"
        ).encode()
        response = self.client.post(
            "/import",
            data={
                "csrf_token": token,
                "file": (io.BytesIO(content), "ablesungen.csv"),
            },
        )
        match = re.search(rb'name="rows" value="([^"]*)"', response.data)
        self.assertIsNotNone(match, response.get_data(as_text=True)[-1000:])
        from html import unescape

        response = self.client.post(
            "/import",
            data={
                "csrf_token": token,
                "rows": unescape(match.group(1).decode()),
                "confirm": "1",
            },
        )
        self.assertEqual(response.location, "/")
        rows = csv.reader(
            io.StringIO(self.client.get("/export").data.decode("utf-8-sig")), delimiter=";"
        )
        readings = [row for row in rows if row[1] == "CI regression meter"]
        self.assertEqual(readings[0][2], "001")
        self.assertEqual(readings[0][-1], "'=1+2")
        from openpyxl import load_workbook

        workbook = load_workbook(io.BytesIO(self.client.get("/export.xlsx").data))
        try:
            row = next(
                row
                for row in workbook.active.iter_rows(min_row=2)
                if row[1].value == "CI regression meter"
            )
            self.assertEqual((row[-1].value, row[-1].data_type), ("=1+2", "s"))
        finally:
            workbook.close()

    def test_mock_home_assistant_conversion_and_update(self):
        state = {
            "entity_id": "sensor.regression",
            "state": "1500",
            "attributes": {"unit_of_measurement": "Wh"},
        }
        with app.app_context(), patch("integration.states", return_value=[state]):
            sync = app.extensions["ha_sync"]
            self.assertTrue(sync(self.meter_id, manual=True)[0][1].startswith("Gespeichert"))
            state["state"] = "1750"
            self.assertTrue(sync(self.meter_id, manual=True)[0][1].startswith("Übersprungen"))
            self.assertTrue(
                sync(self.meter_id, manual=True, update=True)[0][1].startswith("Gespeichert")
            )
            self.assertEqual(
                Reading.query.filter_by(meter_id=self.meter_id).one().value, Decimal("1.75")
            )


if __name__ == "__main__":
    unittest.main()
