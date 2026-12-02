"""Schema shared by web, scheduler, migrations and backup."""

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True)
    password = db.Column(db.Text, nullable=False)


class Meter(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True)
    unit = db.Column(db.String(20))
    number = db.Column(db.String(100))
    entity = db.Column(db.String(200))
    archived = db.Column(db.Boolean, default=False)


class Reading(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meter_id = db.Column(db.Integer, db.ForeignKey("meter.id"), nullable=False)
    day = db.Column(db.Date, nullable=False)
    value = db.Column(db.Numeric(20, 6), nullable=False)
    number = db.Column(db.String(100))
    note = db.Column(db.Text)
    source = db.Column(db.String(30))
    reset = db.Column(db.Boolean, default=False)
    __table_args__ = (db.UniqueConstraint("meter_id", "day", "number"),)


class Contract(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meter_id = db.Column(db.Integer, db.ForeignKey("meter.id"))
    provider = db.Column(db.String(200))
    reference = db.Column(db.String(100))
    customer = db.Column(db.String(100))
    start = db.Column(db.Date)
    end = db.Column(db.Date)
    rate = db.Column(db.Numeric(14, 6))
    base = db.Column(db.Numeric(14, 2))
    vat = db.Column(db.Numeric(6, 2))
    advance = db.Column(db.Numeric(14, 2))


class Tariff(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    contract_id = db.Column(db.Integer, db.ForeignKey("contract.id"), nullable=False)
    start = db.Column(db.Date, nullable=False)
    rate = db.Column(db.Numeric(18, 8))
    base = db.Column(db.Numeric(20, 8))
    vat = db.Column(db.Numeric(6, 2))
    wastewater = db.Column(db.Numeric(18, 8))
    capacity = db.Column(db.Numeric(20, 8))
    input_prices = db.Column(db.JSON, nullable=True)
    __table_args__ = (db.UniqueConstraint("contract_id", "start"),)


class Advance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    contract_id = db.Column(db.Integer, db.ForeignKey("contract.id"), nullable=False)
    start = db.Column(db.Date, nullable=False)
    amount = db.Column(db.Numeric(14, 2), nullable=False)
    __table_args__ = (db.UniqueConstraint("contract_id", "start"),)


class WastewaterTariff(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meter_id = db.Column(db.Integer, db.ForeignKey("meter.id"), nullable=False)
    start = db.Column(db.Date, nullable=False)
    rate = db.Column(db.Numeric(18, 8), nullable=False)
    __table_args__ = (db.UniqueConstraint("meter_id", "start"),)


class EnergySettings(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ac = db.Column(db.Boolean, nullable=False)
    solar = db.Column(db.Boolean, nullable=False)


class Security(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    secret = db.Column(db.Text)
    codes = db.Column(db.Text)
    last = db.Column(db.BigInteger, default=-1)
    failures = db.Column(db.Integer, default=0)
    blocked = db.Column(db.BigInteger, default=0)


class Config(db.Model):
    meter_id = db.Column(db.Integer, db.ForeignKey("meter.id"), primary_key=True)
    role = db.Column(db.String(30), nullable=False)
    automatic = db.Column(db.Boolean, default=False)
    places = db.Column(db.Integer, default=3)


class HaSyncRun(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    started = db.Column(db.String(40), nullable=False)
    origin = db.Column(db.String(20), nullable=False)
    details = db.Column(db.Text, nullable=False)
    failed = db.Column(db.Boolean, nullable=False, default=False)


class Attachment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meter_id = db.Column(db.Integer, db.ForeignKey("meter.id"), nullable=False)
    name = db.Column(db.String(200))
    data = db.Column(db.LargeBinary, nullable=False)


class ContractAttachment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    contract_id = db.Column(
        db.Integer, db.ForeignKey("contract.id", ondelete="CASCADE"), nullable=False
    )
    name = db.Column(db.String(200))
    data = db.Column(db.LargeBinary, nullable=False)


class ReminderLog(db.Model):
    day = db.Column(db.Date, primary_key=True)


class GardenReminderLog(db.Model):
    day = db.Column(db.Date, primary_key=True)


class Preference(db.Model):
    key = db.Column(db.String(80), primary_key=True)
    value = db.Column(db.Text, nullable=False)


class SupplierInvoice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    meter_id = db.Column(db.Integer, db.ForeignKey("meter.id", ondelete="CASCADE"), nullable=False)
    start = db.Column(db.Date, nullable=False)
    end = db.Column(db.Date, nullable=False)
    amount = db.Column(db.Numeric(14, 2), nullable=False)
    reference = db.Column(db.String(200), nullable=False)
    __table_args__ = (db.UniqueConstraint("meter_id", "start", "end"),)


class AuditEvent(db.Model):
    id = db.Column(db.BigInteger, primary_key=True)
    created = db.Column(db.DateTime(timezone=True), nullable=False)
    table_name = db.Column(db.String(80), nullable=False)
    operation = db.Column(db.String(10), nullable=False)
    origin = db.Column(db.String(80))
    before_data = db.Column(db.JSON, nullable=False)
    after_data = db.Column(db.JSON, nullable=False)


class DeletionSnapshot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    created = db.Column(db.String(40), nullable=False)
    description = db.Column(db.Text, nullable=False)
    payload = db.Column(db.LargeBinary, nullable=False)
