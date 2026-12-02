from reading_values import reading_value
import os, io, csv, json, secrets
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, abort, flash, Response
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from sqlalchemy import URL
from jinja2 import Undefined
from werkzeug.security import generate_password_hash, check_password_hash
from openpyxl import load_workbook
app=Flask(__name__)
app.config.update(SECRET_KEY=os.environ['SECRET_KEY'], SQLALCHEMY_DATABASE_URI=os.getenv('DATABASE_URL') or URL.create('postgresql+psycopg',username=os.getenv('DB_USER'),password=os.getenv('DB_PASS'),host=os.getenv('DB_HOST'),database=os.getenv('DB_NAME')), MAX_CONTENT_LENGTH=10*1024*1024, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', SESSION_COOKIE_SECURE=os.getenv('COOKIE_SECURE','true')=='true')
db=SQLAlchemy(app); csrf=CSRFProtect(app)
class User(db.Model):
 id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(100),unique=True); password=db.Column(db.Text,nullable=False)
class Meter(db.Model):
 id=db.Column(db.Integer,primary_key=True); name=db.Column(db.String(100),unique=True); unit=db.Column(db.String(20)); number=db.Column(db.String(100)); entity=db.Column(db.String(200)); archived=db.Column(db.Boolean,default=False)
class Reading(db.Model):
 id=db.Column(db.Integer,primary_key=True); meter_id=db.Column(db.Integer,db.ForeignKey('meter.id'),nullable=False); day=db.Column(db.Date,nullable=False); value=db.Column(db.Numeric(20,6),nullable=False); number=db.Column(db.String(100)); note=db.Column(db.Text); source=db.Column(db.String(30)); reset=db.Column(db.Boolean,default=False)
 __table_args__=(db.UniqueConstraint('meter_id','day','number'),)
class Contract(db.Model):
 id=db.Column(db.Integer,primary_key=True); meter_id=db.Column(db.Integer,db.ForeignKey('meter.id')); provider=db.Column(db.String(200)); reference=db.Column(db.String(100)); customer=db.Column(db.String(100)); start=db.Column(db.Date); end=db.Column(db.Date); rate=db.Column(db.Numeric(14,6)); base=db.Column(db.Numeric(14,2)); vat=db.Column(db.Numeric(6,2)); advance=db.Column(db.Numeric(14,2))
def auth(f):
 @wraps(f)
 def inner(*a,**k):
  if not session.get('uid'): return redirect(url_for('login'))
  return f(*a,**k)
 return inner
def num(v, signed=False):
 n=Decimal(str(v).replace(',','.'))
 if not n.is_finite() or (not signed and n<0): raise ValueError('Ungültiger Zahlenwert')
 return n
def is_temperature(m):
 return app.extensions['meter_kind'](m)=='temperature'
def day(v): return date.fromisoformat(v)
def history(m): return Reading.query.filter_by(meter_id=m.id).order_by(Reading.day,Reading.id).all()
def usage(rows):
 out=[]; prev=None
 for r in rows:
  delta=None
  if prev and not r.reset and r.number==prev.number and r.value>=prev.value: delta=r.value-prev.value
  out.append((r,delta)); prev=r
 return out
@app.template_filter('de')
def german(value, places=3):
 if value is None or isinstance(value, Undefined): return '–'
 return f'{value:,.{places}f}'.translate(str.maketrans(',.','.,'))
@app.template_filter('datum')
def german_date(value): return value.strftime('%d.%m.%Y') if value else '–'
@app.get('/batch')
@auth
def batch():
 return render_template('batch.html', meters=Meter.query.filter_by(archived=False).all(), today=date.today().isoformat(), history=history)
@app.post('/batch')
@auth
def batch_save():
 try:
  d=day(request.form['day'])
  if d>date.today(): raise ValueError('Datum liegt in der Zukunft')
  count=0
  for m in Meter.query.filter_by(archived=False).with_for_update().all():
   raw=request.form.get(f'value_{m.id}','').strip()
   if not raw: continue
   v=reading_value(raw,is_temperature(m)); number=request.form.get(f'number_{m.id}','').strip(); reset=f'reset_{m.id}' in request.form
   if not number: raise ValueError(f'{m.name}: Zählernummer fehlt')
   rows=history(m)
   if any(r.day==d for r in rows): raise ValueError(f'{m.name}: Datum bereits vorhanden')
   prev=next((r for r in reversed(rows) if r.day<d),None); nxt=next((r for r in rows if r.day>d),None)
   if not is_temperature(m) and prev and not reset and (prev.number!=number or prev.value>v): raise ValueError(f'{m.name}: Zählerwechsel oder Stand prüfen')
   if not is_temperature(m) and nxt and not nxt.reset and (nxt.number!=number or nxt.value<v): raise ValueError(f'{m.name}: Folgeablesung prüfen')
   db.session.add(Reading(meter_id=m.id,day=d,value=v,number=number,reset=reset,source='manuell',note=request.form.get(f'note_{m.id}')))
   if not nxt: m.number=number
   count+=1
  if not count: raise ValueError('Keine Werte eingegeben')
  db.session.commit(); flash(f'{count} Ablesungen gespeichert'); return redirect('/')
 except (ValueError, InvalidOperation, AssertionError) as e:
  db.session.rollback(); flash(str(e) or 'Ungültiger Zählerstand')
 except Exception:
  db.session.rollback(); app.logger.exception('Sammelablesung'); flash('Speichern fehlgeschlagen; keine Werte übernommen')
 return redirect('/batch')
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  u=User.query.filter_by(name=request.form['name']).first()
  if u and check_password_hash(u.password,request.form['password']): return begin_login(u)
  flash('Anmeldung fehlgeschlagen')
 return render_template('login.html')
@app.post('/logout')
def logout(): session.clear();return redirect('/login')
@app.get('/')
@auth
def index():
 return redirect('/analytics')
@app.get('/settings')
@auth
def settings():
 return render_template('settings.html')

@app.post('/meter')
@auth
def meter():
 f=request.form
 try:
  name=f['name'].strip();unit=f['unit'].strip();number=f['number'].strip()
  if not name or not unit or not number: raise ValueError('Name, Einheit und Nummer erforderlich')
  db.session.add(Meter(name=name,unit=unit,number=number,entity=f.get('entity','').strip()));db.session.commit();flash('Zähler angelegt')
 except Exception:
  db.session.rollback();flash('Zähler nicht angelegt: Angaben oder doppelten Namen prüfen')
 return redirect('/manage')
@app.post('/reading')
@auth
def reading():
 f=request.form;m=db.get_or_404(Meter,int(f['meter_id']))
 try:
  d=day(f['day']);v=reading_value(f['value'],is_temperature(m));number=f['number'].strip();reset='reset' in f
  assert d<=date.today() and number
  if Reading.query.filter_by(meter_id=m.id,day=d).first(): raise ValueError('Datum bereits vorhanden')
  prev=Reading.query.filter(Reading.meter_id==m.id,Reading.day<d).order_by(Reading.day.desc()).first()
  nxt=Reading.query.filter(Reading.meter_id==m.id,Reading.day>d).order_by(Reading.day).first()
  assert is_temperature(m) or not prev or reset or (prev.number==number and prev.value<=v)
  assert is_temperature(m) or not nxt or nxt.reset or (nxt.number==number and nxt.value>=v)
  db.session.add(Reading(meter_id=m.id,day=d,value=v,number=number,note=f.get('note'),source='manuell',reset=reset))
  if not nxt: m.number=number
  db.session.commit();flash('Ablesung gespeichert')
 except Exception: db.session.rollback();flash('Nicht gespeichert: Datum, Zahl, Zählerwechsel oder doppelte Ablesung prüfen.')
 return redirect('/')
@app.get('/history/<int:id>')
@auth
def detail(id):
 m=db.get_or_404(Meter,id);return render_template('history.html',m=m,attachments=db.session.execute(db.metadata.tables['attachment'].select().where(db.metadata.tables['attachment'].c.meter_id==id)).mappings().all(),contract_attachments=db.session.execute(db.metadata.tables['contract_attachment'].select()).mappings().all(),rows=usage(history(m)),contracts=Contract.query.filter_by(meter_id=id).order_by(Contract.start.desc()).all())
@app.get('/export')
@auth
def export():
 from universal import HEAD
 s=io.StringIO();w=csv.writer(s,delimiter=';');w.writerow(HEAD)
 for m in Meter.query.order_by(Meter.name):
  for r in history(m):w.writerow([r.day,m.name,r.number,r.value,m.unit,'Ja' if r.reset else 'Nein',r.note or ''])
 return Response('\ufeff'+s.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=ablesungen.csv'})
@app.route('/import',methods=['GET','POST'])
@auth
def import_excel():
 from universal import parse,convert,validate
 rows=[]
 if request.method=='POST':
  try:
   rows=json.loads(request.form['rows']) if 'confirm' in request.form else parse(request.files['file'])
   if 'confirm' in request.form:
    for name in sorted({x['name'] for x in rows}):
     group=[x for x in rows if x['name']==name]; m=Meter.query.filter_by(name=name).with_for_update().first()
     if not m: m=Meter(name=name,unit=group[0]['unit'],number=group[0]['number']);db.session.add(m);db.session.flush()
     for x in sorted(group,key=lambda x:(x['day'],x['reset'])):
      d=day(x['day']);v=convert(x['value'],x['unit'],m.unit)
      if d>date.today(): raise ValueError('Zukunftsdatum')
      r=Reading.query.filter_by(meter_id=m.id,day=d,number=x['number']).first()
      if r and request.form.get('mode')!='replace':continue
      if not r:r=Reading(meter_id=m.id,day=d,number=x['number']);db.session.add(r)
      r.value=v;r.reset=x['reset'];r.note=x['note'];r.source='excel'
     db.session.flush(); existing=history(m);validate(existing,is_temperature(m));m.number=existing[-1].number
    db.session.commit();flash('Import gespeichert');return redirect('/')
  except Exception as e:db.session.rollback();flash('Import fehlgeschlagen: '+str(e) if isinstance(e,ValueError) else 'Import fehlgeschlagen: Format prüfen');rows=[]
 return render_template('import.html',rows=rows,payload=json.dumps(rows))
@app.get('/api/v1/meters')
def api():
 token=os.getenv('API_TOKEN',''); supplied=request.headers.get('Authorization','')
 if not token or not secrets.compare_digest(supplied,'Bearer '+token):abort(401)
 return [{'id':m.id,'name':m.name,'unit':m.unit,'value':str(r[-1].value) if (r:=history(m)) else None,'date':r[-1].day.isoformat() if r else None} for m in Meter.query.filter_by(archived=False)]
@app.cli.command('init-db')
def init_db():
 db.create_all()
 app.extensions["migrate_tariffs"]()
 with db.engine.begin() as conn: app.extensions["install_audit"](conn)
 if not User.query.first():
  p=os.environ['ADMIN_PASSWORD'];assert len(p)>=12;db.session.add(User(name=os.getenv('ADMIN_USER','admin'),password=generate_password_hash(p)));db.session.commit()

from dashboard import profile
@app.get('/analytics')
@auth
def analytics():
 saved=app.extensions['preference_get']('analytics_filter')
 if not request.args and saved:
  return redirect(url_for('analytics',**saved))
 meters=Meter.query.order_by(Meter.archived,Meter.name).all()
 selected=request.args.get('meter',type=int)
 m=next((x for x in meters if x.id==selected),None)
 year=request.args.get('year',date.today().year,type=int)
 if not 1900<=year<=2100: year=date.today().year
 period=request.args.get('period','month')
 if period not in ('day','week','month','quarter','year'): period='month'
 from ranges import bounds,prior,buckets,range_profile
 move_in=app.extensions['preference_get']('move_in')
 contracts=Contract.query.filter_by(meter_id=m.id).all() if m else []
 from ranges import contract_bounds,billing_bounds
 contract_range=contract_bounds(contracts,date.today(),year)
 billing_range=billing_bounds(app.extensions['preference_get']('billing_anchors',{}).get(str(m.id) if m else 'all'),year)
 start,end,range_mode=bounds(request.args,year,date.today(),move_in,contract_range,billing_range)
 filters=dict(year=year,period=period,range=range_mode,meter=m.id if m else '',**{'from':start.isoformat(),'to':end.isoformat()})
 if request.args and filters!=saved:
  app.extensions['preference_put']('analytics_filter',filters);db.session.commit()
 keys,_=buckets(start,end,period)
 labels=['Jan','Feb','Mär','Apr','Mai','Jun','Jul','Aug','Sep','Okt','Nov','Dez'] if period=='month' else ['Q1','Q2','Q3','Q4'] if period=='quarter' else ['Jahr']
 labels=[y.isoformat() for y,n in keys] if period in ('day','week') else [f'{n:02d}/{str(y)[-2:]}' if period=='month' else f'{y} Q{n}' if period=='quarter' else str(y) for y,n in keys]
 from energy import role
 kind=app.extensions.get('meter_kind',lambda x:role(x.name))
 cards=[]
 for x in meters:
  if x.archived and x!=m: continue
  rows=history(x); k=kind(x); temp=k=='temperature'
  current=range_profile(rows,start,end,period,temp)
  previous=range_profile(rows,prior(start),prior(end),period,temp)
  points=[dict(label=r.day.isoformat(),value=float(r.value),reset=bool(r.reset or (i and (r.number!=rows[i-1].number or r.value<rows[i-1].value))) and not temp) for i,r in enumerate(rows) if start<=r.day<=end]
  cards.append(dict(id=x.id,name=x.name,unit=x.unit,role=k,current=current,previous=previous,points=points,last=rows[-1].day if rows else None,last_value=float(rows[-1].value) if rows else None))
 order=['import','heat','water','garden','pv','bkw','export','charge','discharge','temperature']
 custom_order=app.extensions['preference_get']('meter_order',[])
 cards.sort(key=lambda c:(custom_order.index(c['id']) if c['id'] in custom_order else len(custom_order),order.index(c['role']) if c['role'] in order else len(order),c['name']))
 return render_template('analytics.html',meters=meters,m=m,year=year,period=period,cards=cards,labels=labels,financial=app.extensions['balance_data'](year,start,end),start=start,end=end,range_mode=range_mode,move_in=move_in,contract_range=contract_range,billing_range=billing_range,tab=request.args.get('tab','consumption') if request.args.get('tab') in ('finance','energy','weather','tariffs') else 'consumption')

from extensions import register
begin_login=register(app,db,User,Meter,Reading,Contract,auth,history,usage,num,day)

@app.get('/import-template.xlsx')
@app.get('/export.xlsx')
@auth
def export_xlsx():
 from openpyxl import Workbook
 from flask import send_file
 wb=Workbook(); ws=wb.active;ws.title='Ablesungen'
 from universal import HEAD
 ws.append(HEAD)
 for m in (Meter.query.order_by(Meter.name) if request.path=='/export.xlsx' else []):
  for r,d in usage(history(m)):
   ws.append([r.day,m.name,r.number,str(r.value),m.unit,'Ja' if r.reset else 'Nein',r.note])
   for cell in ws[ws.max_row]:
    if cell.data_type=='f':cell.data_type='s'
 ws.column_dimensions['C'].number_format='@'
 ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
 out=io.BytesIO();wb.save(out);out.seek(0)
 return send_file(out,as_attachment=True,download_name='MeterBalance-Ablesungen.xlsx')

from extras import register as register_extras
register_extras(app,db,Meter,Reading,Contract,auth,history)

@app.get('/healthz')
def healthz():
 from sqlalchemy import text
 try:
  db.session.execute(text('SELECT 1'))
  return {'status':'ok'}
 except Exception:
  db.session.rollback()
  return {'status':'unavailable'},503

from backup import register as register_backup
register_backup(app,db,auth)

from data_admin import register as register_data
register_data(app,db,Meter,Reading,auth,history)

from preferences import register as register_preferences
register_preferences(app,db,auth)
from quality import register as register_quality
register_quality(app,auth,Meter,history,Contract)
from invoices import register as register_invoices
register_invoices(app,db,auth,Meter)

from audit import register as register_audit
register_audit(app,db,auth)
