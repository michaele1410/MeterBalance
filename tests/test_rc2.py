import unittest
from decimal import Decimal as D
from datetime import date
from reading_values import reading_value
from energy import coverage, partial_months
from energy_settings import flags
from types import SimpleNamespace


class RC2(unittest.TestCase):
    def test_water(self):
        self.assertEqual(reading_value("365.828002929688"), D("365.828003"))

    def test_real_decrease(self):
        self.assertLess(reading_value("365.827999"), D("365.828003"))

    def test_rounding(self):
        self.assertEqual(reading_value("1.0000005"), D("1.000001"))
        self.assertEqual(reading_value("-1.0000005", True), D("-1.000001"))

    def test_invalid(self):
        for v in ["NaN", "Infinity", "-1", "100000000000000"]:
            with self.assertRaises(ValueError):
                reading_value(v)

    def test_partial(self):
        d = date(2026, 12, 1)
        t = date(2026, 12, 2)
        g = {"pv": [{d: D(3)}], "charge": []}
        s, c = coverage(g, d, t, t)
        self.assertEqual(s["pv"]["days"], 1)
        self.assertFalse(c)
        self.assertEqual(partial_months(g, [(2026, 12)], d, t, t)[0]["value"], D(3))

    def test_flags(self):
        self.assertEqual(flags(SimpleNamespace(ac=False, solar=True)), (False, False))
