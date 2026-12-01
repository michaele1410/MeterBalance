import os, json, io, smtplib, ssl
from datetime import date
from email.message import EmailMessage
from flask import request, render_template, redirect, flash, send_file, abort
from werkzeug.utils import secure_filename

def register(app,db,Meter,Reading,Contract,auth,history):
 class Attachment(db.Model):
  id=db.Column(db.Integer,primary_key=True); meter_id=db.Column(db.Integer,db.ForeignKey('meter.id'),nullable=False); name=db.Column(db.String(200)); data=db.Column(db.LargeBinary,nullable=False)
 @app.route('/tools',methods=['GET','POST'])
 @auth
 def tools():
  if request.method=='POST':
   try:
    action=request.form['action']
    if action=='attachment':
     m=db.get_or_404(Meter,int(request.form['meter_id'])); f=request.files['file']; data=f.read(5*1024*1024+1)
     if not data or len(data)>5*1024*1024: raise ValueError('Datei maximal 5 MB')
     db.session.add(Attachment(meter_id=m.id,name=secure_filename(f.filename) or 'Anhang',data=data));db.session.commit()
    elif action=='mail': send_mail('MeterBalance Test','SMTP-Verbindung erfolgreich.')
    elif action=='mqtt': publish(app,db,Meter,history)
    else: raise ValueError('Unbekannte Aktion')
    flash('Aktion erfolgreich')
   except Exception as e: db.session.rollback();app.logger.exception('Systemaktion');flash('Aktion fehlgeschlagen: '+(str(e) if isinstance(e,ValueError) else type(e).__name__))
   return redirect('/tools')
  return render_template('tools.html',meters=Meter.query.order_by(Meter.name).all(),attachments=Attachment.query.all())
 @app.get('/attachment/<int:id>')
 @auth
 def attachment(id):
  a=db.get_or_404(Attachment,id);return send_file(io.BytesIO(a.data),as_attachment=True,download_name=a.name,mimetype='application/octet-stream')
 app.extensions['mqtt_publish']=lambda:publish(app,db,Meter,history)
 @app.cli.command('mqtt-publish')
 def mqtt_cli(): publish(app,db,Meter,history)
 @app.cli.command('reminder')
 def reminder(): send_mail('MeterBalance Ablesung','Bitte manuelle Zählerstände erfassen und automatische Ablesungen prüfen.')

def send_mail(subject,body):
 host=os.getenv('SMTP_HOST'); recipient=os.getenv('SMTP_TO'); sender=os.getenv('SMTP_FROM')
 if not all((host,recipient,sender)): raise ValueError('SMTP_HOST, SMTP_TO und SMTP_FROM konfigurieren')
 msg=EmailMessage();msg['From']=sender;msg['To']=recipient;msg['Subject']=subject;msg.set_content(body)
 with smtplib.SMTP(host,int(os.getenv('SMTP_PORT','587')),timeout=15) as s:
  s.starttls(context=ssl.create_default_context())
  if os.getenv('SMTP_USER'): s.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD'])
  s.send_message(msg)

def publish(app,db,Meter,history):
 from paho.mqtt import publish as mqtt
 host=os.getenv('MQTT_HOST')
 if not host: raise ValueError('MQTT_HOST fehlt')
 prefix=os.getenv('MQTT_DISCOVERY_PREFIX','homeassistant'); messages=[]
 for m in Meter.query.all():
  key=f'meterbalance_{m.id}'; topic=f'meterbalance/{m.id}/state'; config=f'{prefix}/sensor/{key}/config'
  if m.archived: messages.append(dict(topic=config,payload='',retain=True,qos=1));continue
  rows=history(m)
  payload=dict(name=m.name,unique_id=key,state_topic=topic,unit_of_measurement=m.unit,device=dict(identifiers=['meterbalance'],name='MeterBalance'))
  messages.append(dict(topic=config,payload=json.dumps(payload),retain=True,qos=1))
  if rows: messages.append(dict(topic=topic,payload=str(rows[-1].value),retain=True,qos=1))
 auth=dict(username=os.environ['MQTT_USER'],password=os.getenv('MQTT_PASSWORD')) if os.getenv('MQTT_USER') else None
 mqtt.multiple(messages,hostname=host,port=int(os.getenv('MQTT_PORT','1883')),auth=auth,tls={} if os.getenv('MQTT_TLS')=='true' else None)
