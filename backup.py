"""Versioned logical backup of application data (not credentials)."""
import base64, json, io
from datetime import date
from decimal import Decimal
from sqlalchemy import select, text

EXCLUDED={'user','security'}
LIMIT=9*1024*1024

def encode(v):
 if isinstance(v,bytes): return base64.b64encode(v).decode('ascii')
 if isinstance(v,(date,Decimal)): return str(v)
 return v

def decode(v,c):
 if v is None: return None
 t=c.type.python_type
 if t is bytes: return base64.b64decode(v,validate=True)
 if t is date: return date.fromisoformat(v)
 if t is Decimal:
  n=Decimal(v)
  if not n.is_finite(): raise ValueError('Ungültige Zahl')
  return n
 if c.name=='input_prices' and isinstance(v,dict): return v
 if type(v) is not t: raise ValueError('Ungültiger Datentyp')
 return v

def register(app,db,auth):
 from flask import request, render_template, send_file, redirect, flash
 def tables(): return [t for t in db.metadata.sorted_tables if t.name not in EXCLUDED]
 @app.get('/backup')
 @auth
 def backup_page(): return render_template('backup.html')
 @app.post('/backup/download')
 @auth
 def backup_download():
  with db.engine.connect().execution_options(isolation_level='REPEATABLE READ') as conn:
   data={t.name:[{k:encode(v) for k,v in r.items()} for r in conn.execute(select(t)).mappings()] for t in tables()}
  payload=json.dumps({'format':'meterbalance-data-1','tables':data},ensure_ascii=False).encode()
  if len(payload)>LIMIT: flash('Sicherung zu groß; PostgreSQL-Dump verwenden.');return redirect('/backup')
  response=send_file(io.BytesIO(payload),as_attachment=True,download_name=f'MeterBalance-{date.today()}.json',mimetype='application/json');response.headers['Cache-Control']='no-store';return response
 @app.post('/backup/restore')
 @auth
 def backup_restore():
  try:
   if request.form.get('confirm')!='WIEDERHERSTELLEN': raise ValueError('Bestätigung fehlt')
   raw=request.files['file'].read(LIMIT+1)
   if len(raw)>LIMIT: raise ValueError('Datei zu groß')
   doc=json.loads(raw); ts=tables()
   doc['tables'].setdefault('energy_settings',[])
   doc['tables'].setdefault('wastewater_tariff',[])
   doc['tables'].setdefault('garden_reminder_log',[])
   if doc['format']!='meterbalance-data-1' or set(doc['tables'])!={t.name for t in ts}: raise ValueError('Sicherungsformat passt nicht')
   rows={}
   for t in ts:
    rows[t.name]=[]
    for r in doc['tables'][t.name]:
     if t.name=='tariff' and 'input_prices' not in r: r['input_prices']=None
     if set(r)!=set(t.columns.keys()): raise ValueError('Tabellenschema passt nicht')
     rows[t.name].append({c.name:decode(r[c.name],c) for c in t.columns})
   with db.engine.begin() as conn:
    for t in ts: conn.execute(text('LOCK TABLE '+conn.dialect.identifier_preparer.quote(t.name)+' IN ACCESS EXCLUSIVE MODE'))
    for t in reversed(ts): conn.execute(t.delete())
    for t in ts:
     if rows[t.name]: conn.execute(t.insert(),rows[t.name])
     if 'id' in t.columns and t.c.id.primary_key:
      conn.execute(text('SELECT setval(pg_get_serial_sequence(:table, :col), :value, :called)'),dict(table=conn.dialect.identifier_preparer.quote(t.name),col='id',value=max([1]+[r['id'] for r in rows[t.name]]),called=bool(rows[t.name])))
   flash('Anwendungsdaten wiederhergestellt.')
  except Exception:
   app.logger.exception('Wiederherstellung');flash('Wiederherstellung fehlgeschlagen. Datenänderungen wurden nicht übernommen.')
  return redirect('/backup')
