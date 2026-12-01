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
