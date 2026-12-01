import os, requests
from datetime import date
from decimal import Decimal
from flask import request,render_template,redirect,flash
from energy import ROLES,role

def register(app,db,Meter,Reading,auth,history):
 class Config(db.Model):
  meter_id=db.Column(db.Integer,db.ForeignKey('meter.id'),primary_key=True)
  role=db.Column(db.String(30),nullable=False); automatic=db.Column(db.Boolean,default=False)
  places=db.Column(db.Integer,default=3)
 def config(m): return db.session.get(Config,m.id)
 def kind(m): return config(m).role if config(m) else role(m.name)
 def states():
  base=os.getenv('HA_URL','').strip(); token=os.getenv('HA_TOKEN','').strip()
  if not base or not token: raise ValueError('HA_URL oder HA_TOKEN fehlt im Container')
  url=base.rstrip('/')+'/api/states'
  r=requests.get(url,headers={'Authorization':'Bearer '+token},timeout=15);r.raise_for_status();return r.json()
 def sync():
  ss={s['entity_id']:s for s in states()}; count=0; errors=[]
  for m in Meter.query.filter_by(archived=False):
   c=config(m)
   if not c or not c.automatic:continue
   try:
    s=ss[m.entity];v=Decimal(s['state']);u=s['attributes'].get('unit_of_measurement'); units={'Wh':Decimal('.001'),'kWh':Decimal(1),'MWh':Decimal(1000)}
    if u!=m.unit:v=v*units[u]/units[m.unit]
    if not v.is_finite() or (v<0 and kind(m)!='temperature'):raise ValueError()
    rows=history(m);d=date.today()
    if any(r.day==d for r in rows):continue
    if rows and kind(m)!='temperature' and (v<rows[-1].value or rows[-1].number!=(m.number or 'HA')):raise ValueError()
    db.session.add(Reading(meter_id=m.id,day=d,value=v,number=m.number or 'HA',source='HA',reset=False));count+=1
   except (KeyError,ValueError,ArithmeticError):errors.append(m.name)
  db.session.commit();return count,errors
 @app.cli.command('ha-sync')
 def cli(): print(sync())
 @app.route('/integration',methods=['GET','POST'])
 @auth
 def integration():
  entities=[]
  if request.method=='POST':
   try:
    if request.form.get('action')=='sync':flash(str(sync()))
    elif request.form.get('action')=='load':entities=states()
    else:
     m=db.session.get(Meter,int(request.form['meter_id']));c=config(m) or Config(meter_id=m.id);c.role=request.form['role'];assert c.role in ROLES;c.automatic='automatic' in request.form;c.places=int(request.form['places']);assert 0<=c.places<=6;m.entity=request.form['entity'].strip();db.session.add(c);db.session.commit();flash('Gespeichert')
   except Exception as exc:
    db.session.rollback()
    app.logger.exception('HA-Aktion fehlgeschlagen')
    if isinstance(exc,requests.HTTPError): flash(f'HA HTTP-Fehler: {exc.response.status_code}')
    elif isinstance(exc,requests.RequestException): flash('HA-Verbindung fehlgeschlagen: URL, Netzwerk und TLS prüfen')
    elif isinstance(exc,ValueError) and str(exc).startswith('HA_URL'): flash(str(exc))
    else: flash(f'HA-Aktion fehlgeschlagen ({type(exc).__name__}). Details im Container-Log.')
  if request.method=='POST' and request.form.get('action')=='save':
   try: entities=states()
   except Exception: pass
  return render_template('integration.html',meters=Meter.query.all(),config=config,kind=kind,roles=ROLES,entities=entities)
 return kind
