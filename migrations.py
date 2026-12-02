"""PostgreSQL bootstrap and compatibility upgrades for existing installations."""

import os

from sqlalchemy import inspect, text
from werkzeug.security import generate_password_hash

from audit import install
from models import Advance, Contract, Tariff, User, db
from tariffs import gross


def upgrade_schema(connection):
    inspector = inspect(connection)
    tariff = {column["name"]: column["type"] for column in inspector.get_columns("tariff")}
    if "input_prices" not in tariff:
        connection.execute(text("ALTER TABLE tariff ADD COLUMN input_prices JSON"))
    for column in ("base", "capacity"):
        if (tariff[column].precision, tariff[column].scale) != (20, 8):
            connection.execute(text(f"ALTER TABLE tariff ALTER COLUMN {column} TYPE NUMERIC(20,8)"))
    if "origin" not in {column["name"] for column in inspector.get_columns("audit_event")}:
        connection.execute(text("ALTER TABLE audit_event ADD COLUMN origin VARCHAR(80)"))


def migrate_legacy_contracts():
    for contract in Contract.query.filter(Contract.start.is_not(None)):
        tariff_missing = not Tariff.query.filter_by(contract_id=contract.id).first()
        if tariff_missing and any(
            value is not None for value in (contract.rate, contract.base, contract.vat)
        ):
            db.session.add(
                Tariff(
                    contract_id=contract.id,
                    start=contract.start,
                    vat=contract.vat,
                    rate=gross(contract.rate, contract.vat),
                    base=gross(contract.base, contract.vat),
                )
            )
        if (
            contract.advance is not None
            and not Advance.query.filter_by(contract_id=contract.id).first()
        ):
            db.session.add(
                Advance(contract_id=contract.id, start=contract.start, amount=contract.advance)
            )


def initialize_database():
    with db.session.begin():
        connection = db.session.connection()
        connection.execute(text("SELECT pg_advisory_xact_lock(721209)"))
        db.metadata.create_all(connection)
        upgrade_schema(connection)
        migrate_legacy_contracts()
        db.session.flush()
        install(connection)
        if not User.query.first():
            password = os.environ.get("ADMIN_PASSWORD", "")
            if len(password) < 12:
                raise ValueError("ADMIN_PASSWORD muss mindestens 12 Zeichen enthalten")
            db.session.add(
                User(
                    name=os.getenv("ADMIN_USER", "admin"),
                    password=generate_password_hash(password),
                )
            )
