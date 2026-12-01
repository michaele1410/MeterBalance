import unittest
from decimal import Decimal
from price_units import rate, monthly
class PriceTest(unittest.TestCase):
 def test_heat(self):
  self.assertEqual(rate('12,065','ct','kWh','MWh'),Decimal('120.65'))
 def test_power(self):
  self.assertEqual(rate('29,90','ct','kWh','kWh'),Decimal('0.299'))
 def test_existing(self):
  self.assertEqual(rate('120.65','EUR','MWh','MWh'),Decimal('120.65'))
 def test_water(self):
  self.assertEqual(rate('250','ct','m³','m³'),Decimal('2.5'))
 def test_base(self):
  self.assertEqual(monthly('501,38','year').quantize(Decimal('.01')),Decimal('41.78'))
 def test_invalid(self):
  for args in [('1','EUR','m³','kWh'),('NaN','ct','kWh','MWh'),('-1','ct','kWh','kWh')]:
   with self.assertRaises(ValueError): rate(*args)
