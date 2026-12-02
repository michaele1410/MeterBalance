import csv, io
from datetime import date, datetime
from decimal import Decimal
from reading_values import reading_value
HEAD=['Datum','Zähler','Zählernummer','Zählerstand','Einheit','Zählerwechsel','Bemerkung']
UNITS={'Wh':Decimal('.001'),'kWh':Decimal(1),'MWh':Decimal(1000)}
def convert(v,source,target):
 v=Decimal(str(v).replace(',','.'))
 if source!=target:
  if source not in UNITS or target not in UNITS: raise ValueError('Inkompatible Einheiten')
  v=v*UNITS[source]/UNITS[target]
 return reading_value(v,target=='°C')
def parse(file):
 if file.filename.lower().endswith('.csv'):
  s=file.read().decode('utf-8-sig'); rows=csv.reader(io.StringIO(s),delimiter=';')
 else:
  from openpyxl import load_workbook
  wb=load_workbook(file,data_only=True,read_only=True)
  try: return parse_rows(wb['Ablesungen'].values)
  finally: wb.close()
 return parse_rows(rows)
def parse_rows(rows):
 rows=iter(rows); header=list(next(rows)); required=HEAD[:6]
 if not all(x in header for x in required): raise ValueError('Spalten fehlen: '+', '.join(required))
 out=[]; seen=set()
 for i,row in enumerate(rows,2):
  if not any(x is not None and x!='' for x in row): continue
  x=dict(zip(header,row)); d=x['Datum']; d=d.date() if isinstance(d,datetime) else d if isinstance(d,date) else date.fromisoformat(str(d)); name=str(x['Zähler'] or '').strip(); number=x['Zählernummer']; unit=str(x['Einheit'] or '').strip(); flag=str(x['Zählerwechsel']).lower()
  if not name or not isinstance(number,str) or not number.strip() or not unit or d>date.today() or flag not in ('ja','nein','true','false','1','0'): raise ValueError(f'Zeile {i}: Angaben prüfen; Nummer als Text speichern')
  reset=flag in ('ja','true','1'); key=(name,d,number)
  if key in seen: raise ValueError(f'Zeile {i}: doppelte Ablesung')
  seen.add(key); out.append(dict(name=name,day=d.isoformat(),number=number,unit=unit,value=str(convert(x['Zählerstand'],unit,unit)),reset=reset,note=str(x.get('Bemerkung') or '')))
 return out

def validate(rows,temperature=False):
 for a,b in zip(rows,rows[1:]):
  if a.day==b.day and (a.number==b.number or not b.reset): raise ValueError('Doppeltes Datum ohne eindeutigen Wechsel')
  if not temperature and not b.reset and (a.number!=b.number or a.value>b.value): raise ValueError(f'{b.day}: Zählerwechsel oder rückläufigen Stand prüfen')
