from decimal import Decimal as D
from datetime import date,timedelta
import calendar
ROLES={'import':'Strombezug','export':'Stromeinspeisung','bkw':'Balkonkraftwerk','pv':'PV-Erzeugung','charge':'Batterie geladen','discharge':'Batterie entladen','water':'Wasser','garden':'Wasser außen','heat':'Fernwärme','temperature':'Außentemperatur','other':'Sonstiger Zähler'}
def role(name):
 return next((k for k,v in ROLES.items() if v.casefold()==name.casefold()),'other')
def daily(rows):
 for a,b in zip(rows,rows[1:]):
  n=(b.day-a.day).days
  if n<=0 or b.reset or a.number!=b.number or b.value<a.value: continue
  for i in range(n): yield a.day+timedelta(days=i), (b.value-a.value)/D(n)
def monthly(rows,year):
 vals=[None]*12
 for d,v in daily(rows):
  if d.year==year: vals[d.month-1]=(vals[d.month-1] or D(0))+v
 return vals
def tariff_at(contracts,tariffs,d):
 cs=[c for c in contracts if c.start and c.start<=d and (not c.end or d<=c.end)]
 if len(cs)!=1:return None,None
 c=cs[0]; ts=[t for t in tariffs if t.contract_id==c.id and t.start<=d]
 return c,max(ts,key=lambda t:t.start) if ts else None
