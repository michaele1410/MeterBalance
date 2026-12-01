import unittest
from datetime import date
from decimal import Decimal
from forecasting import annual_projection
class ForecastTest(unittest.TestCase):
 def test_projection(self):
  self.assertEqual(annual_projection(2024, 30, Decimal(30), 0, date(2024,3,1)), Decimal(366))
 def test_missing(self):
  for year,days,missing in [(2024,29,0),(2024,30,1),(2023,30,0)]:
   self.assertIsNone(annual_projection(year,days,Decimal(30),missing,date(2024,3,1)))

class TariffForecastTest(unittest.TestCase):
 def test_future_rate(self):
  from forecasting import tariff_projection
  from datetime import timedelta
  usage={date(2026,1,1)+timedelta(days=i):Decimal(1) for i in range(31)}
  result,method=tariff_projection(2026,date(2026,2,1),usage,usage,lambda d,v:v*2)
  self.assertEqual(result,Decimal(699))
  self.assertEqual(method,'Linearer Verbrauch')
  self.assertEqual(tariff_projection(2026,date(2026,2,1),usage,usage,lambda d,v:None),(None,None))
 def test_seasonal(self):
  from forecasting import tariff_projection
  from datetime import timedelta
  usage={date(2025,1,1)+timedelta(days=i):Decimal(2 if i<31 else 1) for i in range(365)}
  actual={date(2026,1,1)+timedelta(days=i):Decimal(2) for i in range(31)}
  usage.update(actual)
  self.assertEqual(tariff_projection(2026,date(2026,2,1),usage,actual,lambda d,v:v),(Decimal(396),'Saisonal (Vorjahr)'))

class ForecastCurveTest(unittest.TestCase):
 def test_monthly_reconciles(self):
  from forecasting import tariff_projection
  from datetime import timedelta
  actual={date(2026,1,1)+timedelta(days=i):Decimal(1) for i in range(31)}
  curve={}
  total,_=tariff_projection(2026,date(2026,2,1),actual,actual,lambda d,v:v*2,curve=curve)
  self.assertEqual(sum(curve.values())+sum(actual.values()),total)
  self.assertEqual(curve[2],56)
  self.assertNotIn(1,curve)
