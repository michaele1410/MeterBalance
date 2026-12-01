import os, secrets, hashlib, hmac, io, base64, time
from datetime import date
from decimal import Decimal
from flask import request, session, redirect, render_template, flash, abort, Response
from werkzeug.security import check_password_hash,generate_password_hash
import pyotp,qrcode
from cryptography.fernet import Fernet

def register(app,db,User,Meter,Reading,Contract,auth,history,usage,num,day):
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
    elif a=='contract':
     c=db.get_or_404(Contract,int(f['id'])) if f.get('id') else Contract(meter_id=m.id)
     if c.meter_id!=m.id: abort(400)
     c.provider=f['provider'];c.reference=f.get('reference');c.customer=f.get('customer');c.start=day(f['start']);c.end=day(f['end']) if f.get('end') else None
     if c.end and c.end<c.start: raise ValueError('Vertragsende vor Beginn')
     for k in ('rate','base','vat','advance'): setattr(c,k,num(f[k]) if f.get(k) else None)
     db.session.add(c)
    db.session.commit();flash('Gespeichert')
   except Exception: db.session.rollback();flash('Speichern fehlgeschlagen')
   return redirect('/manage')
  return render_template('manage.html',meters=Meter.query.all(),contracts=Contract.query.order_by(Contract.start).all())
 @app.route('/reading/<int:id>/edit',methods=['GET','POST'])
 @auth
 def edit(id):
  r=db.get_or_404(Reading,id);m=db.get_or_404(Meter,r.meter_id)
  if request.method=='POST':
   try:
    if request.form.get('action')=='delete': db.session.delete(r)
    else:
     f=request.form;r.day=day(f['day']);r.value=num(f['value']);r.number=f['number'].strip();r.note=f.get('note');r.reset='reset' in f
     if not r.number or r.day>date.today(): raise ValueError()
    db.session.flush(); rows=history(m)
    for a,b in zip(rows,rows[1:]):
     if not b.reset and (a.number!=b.number or a.value>b.value): raise ValueError()
    if rows:m.number=rows[-1].number
    db.session.commit();return redirect(f'/history/{m.id}')
   except Exception:db.session.rollback();flash('Änderung nicht möglich: Folgeablesungen oder Zählerwechsel prüfen')
  return render_template('edit.html',r=r,m=m)
 @app.get('/balance')
 @auth
 def balance():
  from analytics import summarize
  year=request.args.get('year',date.today().year,type=int); series=[];costs=[]
  for m in Meter.query.all():
   rows=history(m); vals=summarize(rows,year); series.append(dict(name=m.name,unit=m.unit,values=vals))
   cs=Contract.query.filter_by(meter_id=m.id).all(); total=Decimal(0); missing=0
   for r,d in usage(rows):
    if r.day.year!=year or d is None:continue
    matches=[c for c in cs if c.start and c.start<=r.day and (not c.end or c.end>=r.day)]
    if len(matches)!=1 or matches[0].rate is None:missing+=1;continue
    c=matches[0];total+=d*c.rate*(1+(c.vat or 0)/100)
   costs.append(dict(name=m.name,total=total,missing=missing))
  return render_template('balance.html',year=year,series=series,costs=costs)
 return begin_login
