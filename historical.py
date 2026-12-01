from datetime import datetime,date

def historical_rows(wb):
    if 'OLD' not in wb: return []
    out=[]
    for col,name,unit in [(2,'Balkonkraftwerk','kWh'),(4,'Stromeinspeisung','kWh'),(6,'Strombezug','kWh'),(8,'Wasser','m³'),(10,'Fernwärme','MWh')]:
        prev=None; segment=1
        for row in wb['OLD'].iter_rows(min_row=2,values_only=True):
            d,v=row[1],row[col]
            if not isinstance(d,datetime) or d.year>=2026 or not isinstance(v,(float,int)) or v<0: continue
            reset=prev is not None and v<prev
            if reset: segment+=1
            out.append(dict(name=name,unit=unit,number=f'Historisch-{segment}',day=d.date().isoformat(),value=str(v),reset=reset));prev=v
    return out
