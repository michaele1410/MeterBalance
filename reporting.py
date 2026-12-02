from datetime import date,timedelta
from decimal import Decimal

def contract_window(contracts, year):
    start=date(year,1,1); end=date(year,12,31)
    eligible=[c for c in contracts if c.start and c.start<=end and (not c.end or c.end>=start)]
    return max(start,min(c.start for c in eligible)) if eligible else start

def day_class(contracts,d):
    starts=[c.start for c in contracts if c.start]
    if starts and d<min(starts): return 'before'
    if not any(c.start and c.start<=d and (not c.end or d<=c.end) for c in contracts): return 'outside' if starts else 'missing'
    return 'covered'

def coverage_detail(rows,start,end,today):
    direct=estimated=0
    for a,b in zip(rows,rows[1:]):
        n=(b.day-a.day).days
        if n<=0 or b.reset or a.number!=b.number or b.value<a.value: continue
        count=max(0,(min(b.day-timedelta(days=1),end,today-timedelta(days=1))-max(a.day,start)).days+1)
        if n==1: direct+=count
        else: estimated+=count
    return direct,estimated

def heat_weather(heat, temperatures,start,end,today):
    result=[]
    for d in sorted(set(heat)&set(temperatures)):
        if start<=d<=end and d<today:
            t=temperatures[d]; result.append((d,heat[d],t,max(Decimal(0),Decimal(20)-t) if t<15 else Decimal(0)))
    return result

def finance_summary(costs):
    expense=[c['total'] for c in costs if not c['income'] and c['total'] is not None]
    income=[c['total'] for c in costs if c['income'] and c['total'] is not None]
    return dict(expense=sum(expense) if expense else None,income=sum(income) if income else None,net=sum(expense)-sum(income) if expense and income else None)


def projected_advances(contracts, advances, start, end):
    import calendar
    total=Decimal(0)
    for i in range((end-start).days+1):
        d=start+timedelta(days=i)
        cs=[c for c in contracts if c.start and c.start<=d and (not c.end or d<=c.end)]
        if len(cs)!=1: return None
        aa=[a for a in advances if a.contract_id==cs[0].id and a.start<=d]
        if not aa: return None
        total+=max(aa,key=lambda a:a.start).amount/Decimal(calendar.monthrange(d.year,d.month)[1])
    return total


def weather_diagnostics(pairs):
    warm=[x for x in pairs if x[3]==0]
    cold=[x for x in pairs if x[3]>0]
    base=sum(x[1] for x in warm)/Decimal(len(warm)) if warm else None
    slope=(sum(x[1]-base for x in cold)/sum(x[3] for x in cold)) if base is not None and cold else None
    return dict(warm=len(warm),cold=len(cold),base=base,slope=slope,ready=len(warm)>=10 and len(cold)>=20 and slope is not None and slope>0)


def monthly_recommendation(projection,start,end,income=False):
    if projection is None or income or start.day!=1: return None
    import calendar
    if end.day!=calendar.monthrange(end.year,end.month)[1]: return None
    months=(end.year-start.year)*12+end.month-start.month+1
    return projection/Decimal(months) if months>=1 else None
