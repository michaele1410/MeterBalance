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
   v=num(raw,is_temperature(m)); number=request.form.get(f'number_{m.id}','').strip(); reset=f'reset_{m.id}' in request.form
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
 meters=Meter.query.filter_by(archived=False).all(); return render_template('index.html',meters=meters,history=history,usage=usage,today=date.today().isoformat())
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
  d=day(f['day']);v=num(f['value'],is_temperature(m));number=f['number'].strip();reset='reset' in f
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
 m=db.get_or_404(Meter,id);return render_template('history.html',m=m,rows=usage(history(m)),contracts=Contract.query.filter_by(meter_id=id).order_by(Contract.start.desc()).all())
@app.get('/export')
@auth
def export():
 s=io.StringIO();w=csv.writer(s,delimiter=';');w.writerow(['Zähler','Datum','Nummer','Stand','Einheit','Verbrauch','Quelle'])
 for m in Meter.query.all():
  for r,d in usage(history(m)):w.writerow([m.name,r.day,r.number,r.value,m.unit,d,r.source])
 return Response(s.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=ablesungen.csv'})
BLOCKS=[(4,'Strombezug','kWh'),(18,'Stromeinspeisung','kWh'),(29,'Balkonkraftwerk','kWh'),(36,'Wasser','m³'),(50,'Wasser außen','m³'),(64,'Fernwärme','MWh')]
@app.route('/import',methods=['GET','POST'])
@auth
def import_excel():
 rows=[]
 if request.method=='POST':
  try:
   if 'confirm' in request.form:
    from historical import convert_value
    rows=json.loads(request.form['rows'])
    for x in rows:
     m=Meter.query.filter_by(name=x['name']).first()
     if not m: m=Meter(name=x['name'],unit=x['unit'],number=x['number']);db.session.add(m);db.session.flush()
     if not Reading.query.filter_by(meter_id=m.id,day=day(x['day'])).first():db.session.add(Reading(meter_id=m.id,day=day(x['day']),value=convert_value(x['value'],x['unit'],m.unit),number=x['number'],source='excel',reset=x['reset'],note='Excel: Nummer und Datum prüfen'))
    db.session.commit();flash('Import gespeichert');return redirect('/')
   from historical import workbook_rows
   wb=load_workbook(request.files['file'],data_only=True,read_only=True)
   try: rows=workbook_rows(wb)
   finally: wb.close()
  except Exception:db.session.rollback();flash('Import fehlgeschlagen');rows=[]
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
 if not User.query.first():
  p=os.environ['ADMIN_PASSWORD'];assert len(p)>=12;db.session.add(User(name=os.getenv('ADMIN_USER','admin'),password=generate_password_hash(p)));db.session.commit()

from dashboard import profile
@app.get('/analytics')
@auth
def analytics():
 meters=Meter.query.order_by(Meter.archived,Meter.name).all()
 selected=request.args.get('meter',type=int)
 m=next((x for x in meters if x.id==selected),None)
 year=request.args.get('year',date.today().year,type=int)
 if not 1900<=year<=2100: year=date.today().year
 period=request.args.get('period','month')
 if period not in ('month','quarter','year'): period='month'
 from ranges import bounds,prior,buckets,range_profile
 start,end,range_mode=bounds(request.args,year,date.today())
 keys,_=buckets(start,end,period)
 labels=['Jan','Feb','Mär','Apr','Mai','Jun','Jul','Aug','Sep','Okt','Nov','Dez'] if period=='month' else ['Q1','Q2','Q3','Q4'] if period=='quarter' else ['Jahr']
 labels=[f'{y}-{n:02d}' if period=='month' else f'{y} Q{n}' if period=='quarter' else str(y) for y,n in keys]
 from energy import role
 kind=app.extensions.get('meter_kind',lambda x:role(x.name))
 cards=[]
 for x in meters:
  if x.archived and x!=m: continue
  rows=history(x); k=kind(x); temp=k=='temperature'
  current=range_profile(rows,start,end,period,temp)
  previous=range_profile(rows,prior(start),prior(end),period,temp)
  points=[dict(label=r.day.isoformat(),value=float(r.value),reset=bool(r.reset or (i and (r.number!=rows[i-1].number or r.value<rows[i-1].value))) and not temp) for i,r in enumerate(rows) if start<=r.day<=end]
  cards.append(dict(id=x.id,name=x.name,unit=x.unit,role=k,current=current,previous=previous,points=points,last=rows[-1].day if rows else None))
 return render_template('analytics.html',meters=meters,m=m,year=year,period=period,cards=cards,labels=labels,financial=app.extensions['balance_data'](year,start,end),start=start,end=end,range_mode=range_mode)

from extensions import register
begin_login=register(app,db,User,Meter,Reading,Contract,auth,history,usage,num,day)

@app.get('/export.xlsx')
@auth
def export_xlsx():
 from openpyxl import Workbook
 from flask import send_file
 wb=Workbook(); ws=wb.active;ws.title='Ablesungen'
 ws.append(['Zähler','Datum','Nummer','Stand','Einheit','Verbrauch','Quelle','Notiz','Wechsel'])
 for m in Meter.query.order_by(Meter.name):
  for r,d in usage(history(m)):
   ws.append([m.name,r.day,r.number,float(r.value),m.unit,float(d) if d is not None else None,r.source,r.note,bool(r.reset)])
   for cell in ws[ws.max_row]:
    if cell.data_type=='f':cell.data_type='s'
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
