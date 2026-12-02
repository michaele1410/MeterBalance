from reading_values import reading_value
import os, secrets, hashlib, hmac, io, base64, time
from datetime import date
from decimal import Decimal
from flask import request, session, redirect, render_template, flash, abort, Response
from werkzeug.security import check_password_hash,generate_password_hash
import pyotp,qrcode
from cryptography.fernet import Fernet

def register(app,db,User,Meter,Reading,Contract,auth,history,usage,num,day):
 from tariffs import register_tariffs, effective
 Tariff,Advance,migrate=register_tariffs(db,Contract)
 app.extensions["quality_tariff"]=lambda c,d: Tariff.query.filter(Tariff.contract_id==c.id,Tariff.start<=d).order_by(Tariff.start.desc()).first()
 app.extensions["quality_tariffs"]=lambda c: Tariff.query.filter_by(contract_id=c.id).order_by(Tariff.start).all()
 app.extensions["migrate_tariffs"]=migrate
 class WastewaterTariff(db.Model):
  id=db.Column(db.Integer,primary_key=True)
  meter_id=db.Column(db.Integer,db.ForeignKey('meter.id'),nullable=False)
  start=db.Column(db.Date,nullable=False)
  rate=db.Column(db.Numeric(18,8),nullable=False)
  __table_args__=(db.UniqueConstraint('meter_id','start'),)
 class EnergySettings(db.Model):
  id=db.Column(db.Integer,primary_key=True)
  ac=db.Column(db.Boolean,nullable=False)
  solar=db.Column(db.Boolean,nullable=False)
 from energy_settings import flags, return_filters
 @app.post("/energy-settings")
 @auth
 def energy_settings():
  row=db.session.get(EnergySettings,1) or EnergySettings(id=1)
  row.ac="ac" in request.form;row.solar=row.ac and "solar" in request.form
  db.session.add(row);db.session.commit();flash("Energiebilanz-Einstellungen gespeichert")
  from flask import url_for
  return redirect(url_for("analytics",tab="energy",_anchor="energy-settings",**return_filters(request.form)))
 class Security(db.Model):
  id=db.Column(db.Integer,primary_key=True); secret=db.Column(db.Text); codes=db.Column(db.Text); last=db.Column(db.BigInteger,default=-1); failures=db.Column(db.Integer,default=0); blocked=db.Column(db.BigInteger,default=0)
 cipher=Fernet(base64.urlsafe_b64encode(hashlib.sha256(app.config['SECRET_KEY'].encode()).digest()))
 def sec(uid): return db.session.get(Security,uid)
 def begin_login(u):
  session.clear(); x=sec(u.id)
  if x and x.secret: session['pending_uid']=u.id;session['pending_at']=int(time.time());return redirect('/otp')
  session['uid']=u.id;return redirect('/')
 @app.route('/otp',methods=['GET','POST'])
 def otp():
  uid=session.get('pending_uid'); now=int(time.time())
  if not uid or now-session.get('pending_at',0)>300: return redirect('/login')
  if request.method=='POST':
   x=Security.query.filter_by(id=uid).with_for_update().first_or_404(); code=request.form.get('code','').strip(); valid=False
   if now<(x.blocked or 0): flash('Bitte später erneut versuchen');return render_template('otp.html')
   t=pyotp.TOTP(cipher.decrypt(x.secret.encode()).decode()); step=now//30
   for k in (step-1,step,step+1):
    if k>(x.last or -1) and hmac.compare_digest(t.at(k*30),code): x.last=k;valid=True;break
   digest=hashlib.sha256(code.encode()).hexdigest(); codes=(x.codes or '').split(',')
   if digest in codes: codes.remove(digest);x.codes=','.join(codes);valid=True
   if valid: x.failures=0;db.session.commit();session.clear();session['uid']=uid;return redirect('/')
   x.failures=(x.failures or 0)+1
   if x.failures>=5: x.blocked=now+300;x.failures=0
   db.session.commit();flash('Code ungültig')
  return render_template('otp.html')
 @app.route('/security',methods=['GET','POST'])
 @auth
 def security():
  u=db.session.get(User,session['uid']);x=sec(u.id); codes=[];qr=None
  if request.method=='POST':
   if not check_password_hash(u.password,request.form.get('password','')): abort(403)
   action=request.form.get('action')
   if action=='password':
    p=request.form.get('new_password','')
    if len(p)<12: flash('Mindestens 12 Zeichen');return redirect('/security')
    u.password=generate_password_hash(p);db.session.commit();flash('Passwort geändert')
   elif action=='setup' and not (x and x.secret): session['setup']=cipher.encrypt(pyotp.random_base32().encode()).decode()
   elif action=='enable' and session.get('setup') and not (x and x.secret):
    secret=cipher.decrypt(session['setup'].encode()).decode()
    if pyotp.TOTP(secret).verify(request.form.get('code','')):
     codes=[secrets.token_hex(8) for _ in range(10)];x=x or Security(id=u.id);x.secret=session.pop('setup');x.codes=','.join(hashlib.sha256(c.encode()).hexdigest() for c in codes);x.last=int(time.time())//30;db.session.add(x);db.session.commit()
    else: flash('Code ungültig')
   elif action=='disable' and x and x.secret:
    if pyotp.TOTP(cipher.decrypt(x.secret.encode()).decode()).verify(request.form.get('code','')): db.session.delete(x);db.session.commit();x=None
    else: flash('Code ungültig')
  if session.get('setup') and not (x and x.secret):
   uri=pyotp.TOTP(cipher.decrypt(session['setup'].encode()).decode()).provisioning_uri(name=u.name,issuer_name='MeterBalance');b=io.BytesIO();qrcode.make(uri).save(b,format='PNG');qr=base64.b64encode(b.getvalue()).decode()
  return render_template('security.html',enabled=bool(x and x.secret),qr=qr,codes=codes)
 @app.route('/manage',methods=['GET','POST'])
 @auth
 def manage():
  if request.method=='POST':
   f=request.form
   try:
    m=db.get_or_404(Meter,int(f['meter_id']));a=f['action']
    if a=='meter': m.name=f['name'];m.unit=f['unit'];m.entity=f.get('entity');m.archived='archived' in f
    elif a=='wastewater':
     if kind(m)!='water': raise ValueError('Nur Hauptwasserzähler')
     start=day(f['start']); rate=num(f['rate'])
     if rate<0: raise ValueError('Gebühr darf nicht negativ sein')
     t=WastewaterTariff.query.filter_by(meter_id=m.id,start=start).first() or WastewaterTariff(meter_id=m.id,start=start)
     t.rate=rate;db.session.add(t)
    elif a=='replace':
     d=day(f['day']); old=reading_value(f['old_value']); new=reading_value(f['new_value']); number=f['new_number'].strip(); rows=history(m)
     prev=next((r for r in reversed(rows) if r.day<d),None)
     if not prev or d>date.today() or any(r.day==d for r in rows) or old<prev.value or not number or number==prev.number: raise ValueError('Wechseldatum, Ausbauwert oder neue Nummer prüfen')
     db.session.add(Reading(meter_id=m.id,day=d,value=old,number=prev.number,source='manuell',reset=False,note='Ausbau'))
     db.session.flush()
     db.session.add(Reading(meter_id=m.id,day=d,value=new,number=number,source='manuell',reset=True,note='Einbau'));db.session.flush()
     from universal import validate
     rows=history(m);validate(rows);m.number=rows[-1].number
    elif a=='contract':
     c=db.get_or_404(Contract,int(f['id'])) if f.get('id') else Contract(meter_id=m.id)
     if c.meter_id!=m.id: abort(400)
     start=day(f['start']);end=day(f['end']) if f.get('end') else None
     if end and end<start: raise ValueError('Vertragsende vor Beginn')
     for other in Contract.query.filter_by(meter_id=m.id).all():
      if other.id!=c.id and other.start and (not end or other.start<=end) and (not other.end or other.end>=start): raise ValueError('Vertragszeiträume überschneiden sich')
     if c.id and any(t.start<start or (end and t.start>end) for model in (Tariff,Advance) for t in model.query.filter_by(contract_id=c.id)): raise ValueError('Tarif- oder Abschlagsdatum außerhalb des Vertrags')
     c.provider=f['provider'].strip();c.reference=f.get('reference');c.customer=f.get('customer');c.start=start;c.end=end
     if not c.provider: raise ValueError('Anbieter fehlt')
     db.session.add(c)
    elif a in ('tariff','advance'):
     c=db.get_or_404(Contract,int(f['contract_id']))
     if c.meter_id!=m.id: abort(400)
     model=Tariff if a=='tariff' else Advance
     t=db.get_or_404(model,int(f['id'])) if f.get('id') else model(contract_id=c.id)
     if t.contract_id!=c.id: abort(400)
     t.start=day(f['start'])
     if not c.start or t.start<c.start or (c.end and t.start>c.end): raise ValueError('Datum außerhalb des Vertrags')
     if a=='tariff':
      for k in ('rate','base','vat','wastewater','capacity'): setattr(t,k,None)
      for k in ('vat',): setattr(t,k,num(f[k]) if f.get(k) else None)
      from price_units import rate, tariff_prices
      prices,t.input_prices=tariff_prices(f,m.unit)
      t.rate=prices['rate'];t.base=prices['base']
      t.wastewater=prices['wastewater'];t.capacity=prices['capacity']
      if t.vat is not None and t.vat>100: raise ValueError('MwSt. prüfen')
     else: t.amount=num(f['amount'])
     db.session.add(t)
    db.session.commit();flash('Gespeichert')
   except ValueError as e: db.session.rollback();flash(str(e))
   except Exception: db.session.rollback();app.logger.exception('Vertragsverwaltung');flash('Speichern fehlgeschlagen (Datum oder doppelte Einträge prüfen)')
   return redirect('/manage')
  attachments,contract_attachments=app.extensions['document_lists']()
  return render_template('manage.html',attachments=attachments,contract_attachments=contract_attachments,meters=Meter.query.all(),contracts=Contract.query.order_by(Contract.start).all(),tariffs=Tariff.query.order_by(Tariff.start).all(),advances=Advance.query.order_by(Advance.start).all(),today=date.today(),wastewater_tariffs=WastewaterTariff.query.order_by(WastewaterTariff.start).all(),kind=kind)
 @app.route('/reading/<int:id>/edit',methods=['GET','POST'])
 @auth
 def edit(id):
  r=db.get_or_404(Reading,id);m=db.get_or_404(Meter,r.meter_id)
  if request.method=='POST':
   try:
    if request.form.get('action')=='delete': db.session.delete(r)
    else:
     f=request.form;r.day=day(f['day']);r.value=reading_value(f['value'],kind(m)=='temperature');r.number=f['number'].strip();r.note=f.get('note');r.reset='reset' in f
     if not r.number or r.day>date.today(): raise ValueError()
    db.session.flush(); rows=history(m)
    for a,b in zip(rows,rows[1:]):
     if kind(m)!='temperature' and not b.reset and (a.number!=b.number or a.value>b.value): raise ValueError()
    if rows:m.number=rows[-1].number
    db.session.commit();return redirect(f'/history/{m.id}')
   except Exception:db.session.rollback();flash('Änderung nicht möglich: Folgeablesungen oder Zählerwechsel prüfen')
  return render_template('edit.html',r=r,m=m)
 from integration import register as register_integration
 kind=register_integration(app,db,Meter,Reading,auth,history)
 app.extensions["meter_kind"]=kind
 def balance_data(year,start=None,end=None):
  from energy import monthly,daily,tariff_at,electricity_balance
  import os
  from datetime import timedelta
  import calendar
  from price_units import daily_fixed
  start=start or date(year,1,1); end=end or date(year,12,31)
  from ranges import buckets,range_profile
  keys,key=buckets(start,end,'month'); labels=[f'{m:02d}/{y}' for y,m in keys]
  from reporting import contract_window,day_class,finance_summary,heat_weather,weather_diagnostics,monthly_recommendation,normalized_weather_comparison
  from preferences import heating_settings
  room,limit=heating_settings(*app.extensions['preference_get']('heating',['20','15']))
  series=[];costs=[]; meters=Meter.query.filter_by(archived=False).all(); data={m.id:dict(daily(history(m))) for m in meters}; roles={m.id:kind(m) for m in meters}
  for m in meters:
   k=roles[m.id]; rows=history(m)
   vals=range_profile(rows,start,end,'month',k=='temperature')['values']
   series.append(dict(name=m.name,unit=m.unit,values=vals))
   if k not in ('import','export','water','heat'):continue
   cs=Contract.query.filter_by(meter_id=m.id).all();ts=Tariff.query.all();adv=Advance.query.all();total=Decimal(0);paid=Decimal(0);missing=0;days=0;advance_missing=0;before=0;outside=0;actual_costs={}; actual_advances={}; water_parts={}
   sewer=WastewaterTariff.query.filter_by(meter_id=m.id).order_by(WastewaterTariff.start).all()
   def sewer_rate(d,t):
    row=effective(sewer,d)
    return row.rate if row else (t.wastewater if t else None)
   for d,v in data[m.id].items():
    if not start<=d<=end or d>=date.today():continue
    days+=1; classification=day_class(cs,d)
    if classification=="before":before+=1;continue
    if classification=="outside":outside+=1;continue
    c,t=tariff_at(cs,ts,d)
    if not t or t.rate is None or (k=='water' and sewer_rate(d,t) is None):missing+=1;continue
    amount=v*t.rate
    if k=='water':
     gardens=[data[g.id].get(d) for g in meters if roles[g.id]=='garden']
     if any(x is None for x in gardens) or sum(gardens)>v:missing+=1;continue
     water_parts[d]=(v*t.rate+daily_fixed(t,d),(v-sum(gardens))*sewer_rate(d,t),sum(gardens)*sewer_rate(d,t))
     amount+=water_parts[d][1]
    n=Decimal(calendar.monthrange(d.year,d.month)[1]);amount+=daily_fixed(t,d)
    total+=amount;actual_costs[d]=amount
    aa=[a for a in adv if a.contract_id==c.id and a.start<=d]
    if aa:
     actual_advances[d]=max(aa,key=lambda a:a.start).amount/n;paid+=actual_advances[d]
    else:advance_missing+=1
   from forecasting import tariff_projection
   def future_price(d,v):
    c,t=tariff_at(cs,ts,d)
    if not t or t.rate is None or (k=='water' and sewer_rate(d,t) is None):return None
    amount=v*t.rate
    if k=='water':
     # Forecast garden share separately using observed, matched days.
     garden_total=sum(sum(data[g.id].get(x,0) for g in meters if roles[g.id]=='garden') for x in actual_costs)
     water_total=sum(data[m.id][x] for x in actual_costs)
     share=garden_total/water_total if water_total else Decimal(0)
     amount+=v*(1-share)*sewer_rate(d,t)
    return amount+daily_fixed(t,d)
   curve={}
   from forecasting import weather_model
   temps=[t for t in meters if roles[t.id]=="temperature" and t.unit=="°C"]
   model=weather_model(data[m.id],{r.day:r.value for r in history(temps[0])},actual_costs,date.today(),room,limit) if k=="heat" and len(temps)==1 else None
   projection,method=tariff_projection(year,date.today(),data[m.id],actual_costs,future_price,curve=curve,start=max(start,contract_window(cs,start.year)),end=end+timedelta(days=1),weather=model,dated_curve=True) if start<=date.today()<=end and (end-start).days>=30 else (None,None)
   forecast_start=max(start,contract_window(cs,start.year))
   observed=sorted(actual_costs)
   cutoff=observed[-1]+timedelta(days=1) if observed else forecast_start
   gaps=[forecast_start+timedelta(days=i) for i in range(max(0,(cutoff-forecast_start).days)) if forecast_start+timedelta(days=i) not in actual_costs]
   future_days=[cutoff+timedelta(days=i) for i in range(max(0,(end-cutoff).days+1))] if start<=date.today()<=end else []
   diagnostics=dict(gaps=len(gaps),first_gap=gaps[0] if gaps else None,observed=len(observed),future_tariff_missing=sum(future_price(d,Decimal(0)) is None for d in future_days),weather_missing=sum(model(d) is None for d in future_days) if model else None,model_ready=model is not None,active=start<=date.today()<=end)
   forecast_advance=None
   if projection is not None:
    from reporting import projected_advances
    forecast_advance=projected_advances(cs,adv,max(start,contract_window(cs,start.year)),end)
   from dashboard import monthly_money
   expected=max(0,(min(end,date.today()-timedelta(days=1))-start).days+1)
   costs.append(dict(diagnostics=diagnostics,recommended=monthly_recommendation(projection,max(start,contract_window(cs,start.year)),end,k=="export"),forecast_advance=forecast_advance,expected=expected,monthly=monthly_money(data[m.id],actual_costs,actual_advances,year,start,end),curve=[float(curve[y,month]) if (y,month) in curve else None for y,month in keys] if projection is not None else None,water_parts=[sum(x[i] for x in water_parts.values()) for i in range(3)] if k=='water' and days and not missing else None,projection=projection,method=method,name=m.name,total=total if actual_costs else None,missing=missing,before=before,outside=outside,forecast_start=max(start,contract_window(cs,start.year)),days=days,paid=paid if actual_advances else None,comparable_total=sum(actual_costs[d] for d in actual_advances) if actual_advances else None,income=k=='export'))
  energy=[]
  factor={'Wh':Decimal('.001'),'kWh':Decimal(1),'MWh':Decimal(1000)}
  required=('import','export','pv','bkw','charge','discharge')
  groups={k:[{d:v*factor[m.unit] for d,v in data[m.id].items()} for m in meters if roles[m.id]==k and m.unit in factor] for k in required}
  from energy import coverage, partial_months
  status,common=coverage(groups,start,end,date.today())
  ac,solar=flags(db.session.get(EnergySettings,1))
  partial=partial_months(groups,keys,start,end,date.today())
  for y,month in keys:
   ds=[d for d in common if d.year==y and d.month==month]
   if not ds:continue
   v={k:sum(x[d] for x in g for d in ds) for k,g in groups.items()}
   energy.append(dict(month=month,label=f'{month:02d}/{y}',days=len(ds),**electricity_balance(v,ac,solar)))
  from dashboard import energy_overview
  weather=[]
  for h in meters:
   if roles[h.id]!="heat":continue
   for t in meters:
    if roles[t.id]!="temperature" or t.unit!="°C":continue
    pairs=heat_weather(data[h.id],{r.day:r.value for r in history(t)},start,end,date.today(),room,limit)
    if pairs:weather.append(dict(comparison=normalized_weather_comparison(pairs,data[h.id],{r.day:r.value for r in history(t)},date.today(),room,limit),diagnostics=weather_diagnostics(pairs),points=[dict(label=x[0].isoformat(),heat=float(x[1]),temp=float(x[2]),degree=float(x[3])) for x in pairs],room=float(room),limit=float(limit),heat=h.name,unit=h.unit,temp=t.name,days=len(pairs),usage=sum(x[1] for x in pairs),degree=sum(x[3] for x in pairs),mean=sum(x[2] for x in pairs)/len(pairs)))
  return dict(summary=finance_summary(costs),weather=weather,common_start=min(common) if common else None,common_end=max(common) if common else None,year=year,labels=labels,start=start,end=end,series=series,costs=costs,energy=energy,energy_status=status,energy_partial=partial,energy_ac=ac,energy_solar=solar,energy_overview=energy_overview(energy),tariff_history=[(m.name,c,t) for m in meters for c in Contract.query.filter_by(meter_id=m.id).all() for t in Tariff.query.filter_by(contract_id=c.id).order_by(Tariff.start).all()])
 app.extensions['balance_data']=balance_data
 @app.get('/balance')
 @auth
 def balance():
  from flask import url_for
  args={k:request.args[k] for k in ('year','range','from','to','meter','period') if k in request.args}
  return redirect(url_for('analytics',tab='finance',**args))
 return begin_login
