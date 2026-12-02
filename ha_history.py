"""Read HA hourly long-term statistics; never use accumulated `sum` as a meter reading."""
import json, os
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from types import SimpleNamespace
from universal import validate, convert
from decimal import Decimal

ZONE=ZoneInfo('Europe/Berlin')
SOURCE='HA-Historie'

def statistic_units(metadata):
 # The statistics API returns values in the statistics unit, not necessarily
 # the live entity unit. Never guess a unit from the meter configuration.
 result={}
 for item in metadata:
  key=item.get('statistic_id')
  unit=next((item.get(field) for field in ('statistics_unit_of_measurement','unit_of_measurement','unit') if isinstance(item.get(field),str) and item[field].strip()),None)
  if key and (unit or key not in result): result[key]=unit
 return result

def convert_statistic(value,source,target):
 aliases={'m3':'m³','m^3':'m³','°c':'°C','wh':'Wh','kwh':'kWh','mwh':'MWh','l':'L','liter':'L','litre':'L','°f':'°F','k':'K'}
 def norm(u):
  u=u.strip() if isinstance(u,str) else ''
  return aliases.get(u.lower(),u)
 a,b=norm(source),norm(target)
 try:
  if not a or not b: raise ValueError('Einheit fehlt')
  if a=='L' and b=='m³': return convert(Decimal(str(value))/1000,b,b)
  if a=='m³' and b=='L': return convert(Decimal(str(value))*1000,b,b)
  if b=='°C' and a in ('°F','K'):
   v=Decimal(str(value));return convert((v-32)*5/9 if a=='°F' else v-Decimal('273.15'),b,b)
  return convert(value,a,b)
 except ValueError as exc:
  raise ValueError(f'{exc}: HA-Statistikeinheit {source or "nicht geliefert"!r}, Zählereinheit {target!r}') from exc

def fetch(entities,start,end):
 import websocket
 base=os.environ['HA_URL'].rstrip('/')
 url=('wss://'+base[8:] if base.startswith('https://') else 'ws://'+base[7:] if base.startswith('http://') else '')+'/api/websocket'
 if not url.startswith(('ws://','wss://')): raise ValueError('HA_URL prüfen')
 ws=websocket.create_connection(url,timeout=20)
 try:
  def receive(): return json.loads(ws.recv())
  if receive().get('type')!='auth_required': raise ValueError('HA WebSocket: Anmeldung nicht möglich')
  ws.send(json.dumps(dict(type='auth',access_token=os.environ['HA_TOKEN'])))
  if receive().get('type')!='auth_ok': raise ValueError('HA WebSocket: Anmeldung fehlgeschlagen')
  def call(i,**kw):
   ws.send(json.dumps(dict(id=i,**kw)))
   while True:
    r=receive()
    if r.get('id')==i:
     if not r.get('success'): raise ValueError('HA Statistikabfrage fehlgeschlagen: '+str(r.get('error',{}).get('code','unbekannt')))
     return r['result']
  meta=call(1,type='recorder/list_statistic_ids',statistic_type='sum')
  meta2=call(2,type='recorder/list_statistic_ids',statistic_type='mean')
  units=statistic_units(meta+meta2)
  a=datetime.combine(start,time.min,ZONE)-timedelta(hours=1)
  b=datetime.combine(end+timedelta(days=1),time.min,ZONE)
  data={}; i=3
  while a<b:
   stop=min(b,a+timedelta(days=31))
   chunk=call(i,type='recorder/statistics_during_period',start_time=a.isoformat(),end_time=stop.isoformat(),statistic_ids=entities,period='hour',types=['state','mean'])
   for key,rows in chunk.items(): data.setdefault(key,[]).extend(rows)
   a=stop; i+=1
  return units,data
 finally: ws.close()

def samples(rows,start,end,period,temperature=False):
 # Hour ending at local midnight gives the boundary reading for that date.
 result={}
 for r in rows:
  stamp=r.get('end'); value=r.get('mean' if temperature else 'state')
  if stamp is None or value is None: continue
  dt=datetime.fromtimestamp(stamp/1000,timezone.utc) if isinstance(stamp,(int,float)) else datetime.fromisoformat(stamp.replace('Z','+00:00'))
  dt=dt.astimezone(ZONE); d=dt.date()
  if dt.time()!=time.min or not start<=d<=end: continue
  if period=='week' and d.weekday()!=0 or period=='month' and d.day!=1: continue
  result[d]=value
 return sorted(result.items())

def plan(existing,candidates,number,temperature=False,replace=False):
 # Never infer a historic meter number across a known change or before a known old segment.
 rows=list(existing); output=[]
 for d,v in candidates:
  same=[r for r in rows if r.day==d]
  prev=next((r for r in reversed(rows) if r.day<d),None)
  nxt=next((r for r in rows if r.day>d),None)
  if same and (not replace or len(same)!=1 or same[0].reset or same[0].source!=SOURCE):
   output.append((d,v,'Vorhanden – geschützt',None)); continue
  if not number or any(r and r.number!=number for r in (prev,nxt,*same)) or (nxt and nxt.reset):
   output.append((d,v,'Zählerwechsel / Nummer prüfen',None)); continue
  candidate=SimpleNamespace(day=d,value=v,number=number,reset=False,source=SOURCE,id=same[0].id if same else None)
  trial=sorted([r for r in rows if r not in same]+[candidate],key=lambda r:r.day)
  try: validate(trial,temperature)
  except ValueError:
   output.append((d,v,'Messreihe prüfen',None)); continue
  rows=trial; output.append((d,v,'Ersetzen' if same else 'Neu',candidate))
 return output
