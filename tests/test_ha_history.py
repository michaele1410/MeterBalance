import unittest
from datetime import date,datetime,timezone
from decimal import Decimal as D
from types import SimpleNamespace as S
from ha_history import samples,plan,SOURCE
class History(unittest.TestCase):
 def test_boundary(self):
  d=date(2026,8,4); stamp=datetime(2026,8,3,22,tzinfo=timezone.utc).timestamp()*1000
  self.assertEqual(samples([dict(end=stamp,state=42,sum=9)],d,d,'day'),[(d,42)])
 def test_missing(self):
  d=date(2026,8,4);self.assertEqual(samples([dict(end=0,sum=9)],d,d,'day'),[])
 def test_protect(self):
  d=date(2026,8,4);r=S(day=d,value=D(4),number='A',reset=False,source='excel',id=1)
  self.assertIsNone(plan([r],[(d,D(5))],'A',replace=True)[0][3])
 def test_reset(self):
  d=date(2026,8,4);r=S(day=date(2026,8,5),value=D(4),number='B',reset=True,source='excel',id=1)
  self.assertIsNone(plan([r],[(d,D(5))],'B')[0][3])
 def test_new(self):
  d=date(2026,8,4);self.assertEqual(plan([],[(d,D(5))],'A')[0][3].value,D(5))
 def test_replace(self):
  d=date(2026,8,4);r=S(day=d,value=D(4),number='A',reset=False,source=SOURCE,id=1)
  self.assertEqual(plan([r],[(d,D(5))],'A',replace=True)[0][3].id,1)
