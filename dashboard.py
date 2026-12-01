from datetime import date
from decimal import Decimal
from collections import defaultdict
from energy import daily
import calendar

def profile(rows, year, period='month', temperature=False, today=None):
    today=today or date.today()
    count={'month':12,'quarter':4,'year':1}[period]
    buckets=[[] for _ in range(count)]
    def idx(d): return d.month-1 if period=='month' else (d.month-1)//3 if period=='quarter' else 0
    source=((r.day,r.value) for r in rows) if temperature else daily(rows)
    covered=set()
    for d,v in source:
        if d.year==year and d<=today and (temperature or d<today):
            buckets[idx(d)].append(v);covered.add(d)
    values=[float(sum(b)/len(b) if temperature else sum(b)) if b else None for b in buckets]
    total=float(sum(sum(b) for b in buckets)/(sum(map(len,buckets)) if temperature else 1)) if covered else None
    end=min(date(year,12,31),today if temperature else date.fromordinal(today.toordinal()-1))
    expected=max(0,(end-date(year,1,1)).days+1)
    return dict(values=values,total=total,days=len(covered),expected=expected,temperature=temperature)


def monthly_money(measured, costs, advances, year):
    """Only report months whose measured days all have a price/advance."""
    result=[]
    for month in range(1,13):
        days=[d for d in measured if d.year==year and d.month==month]
        def total(values):
            return float(sum(values[d] for d in days)) if days and all(d in values for d in days) else None
        result.append(dict(cost=total(costs),advance=total(advances),days=len(days)))
    return result
