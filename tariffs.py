from decimal import Decimal
from datetime import timedelta

def gross(value, vat):
 return None if value is None else value*(1+(vat or Decimal(0))/100)

def effective(rows, day):
 return next((r for r in reversed(rows) if r.start<=day),None)

def register_tariffs(db, Contract):
 class Tariff(db.Model):
  id=db.Column(db.Integer,primary_key=True)
  contract_id=db.Column(db.Integer,db.ForeignKey('contract.id'),nullable=False)
  start=db.Column(db.Date,nullable=False)
  rate=db.Column(db.Numeric(18,8)); base=db.Column(db.Numeric(20,8)); vat=db.Column(db.Numeric(6,2)); wastewater=db.Column(db.Numeric(18,8)); capacity=db.Column(db.Numeric(20,8))
  input_prices=db.Column(db.JSON,nullable=True)
  __table_args__=(db.UniqueConstraint('contract_id','start'),)
 class Advance(db.Model):
  id=db.Column(db.Integer,primary_key=True)
  contract_id=db.Column(db.Integer,db.ForeignKey('contract.id'),nullable=False)
  start=db.Column(db.Date,nullable=False); amount=db.Column(db.Numeric(14,2),nullable=False)
  __table_args__=(db.UniqueConstraint('contract_id','start'),)
 def migrate():
  from sqlalchemy import text
  db.session.execute(text("ALTER TABLE tariff ADD COLUMN IF NOT EXISTS input_prices JSON"))
  db.session.execute(text("ALTER TABLE tariff ALTER COLUMN base TYPE NUMERIC(20,8)"))
  db.session.execute(text("ALTER TABLE tariff ALTER COLUMN capacity TYPE NUMERIC(20,8)"))
  for c in Contract.query.all():
   if not c.start: continue
   if not Tariff.query.filter_by(contract_id=c.id).first() and any(x is not None for x in (c.rate,c.base,c.vat)):
    db.session.add(Tariff(contract_id=c.id,start=c.start,rate=gross(c.rate,c.vat),base=gross(c.base,c.vat),vat=c.vat))
   if c.advance is not None and not Advance.query.filter_by(contract_id=c.id).first(): db.session.add(Advance(contract_id=c.id,start=c.start,amount=c.advance))
  db.session.commit()
 return Tariff,Advance,migrate
