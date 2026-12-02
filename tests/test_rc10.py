import unittest
from datetime import date
from decimal import Decimal as D
from reporting import weather_diagnostics, monthly_recommendation


class RC10(unittest.TestCase):
    def test_model(self):
        pairs = [(None, D(2), D(18), D(0))] * 10 + [(None, D(12), D(10), D(10))] * 20
        x = weather_diagnostics(pairs)
        self.assertTrue(x["ready"])
        self.assertEqual(x["base"], D(2))
        self.assertEqual(x["slope"], D(1))
        self.assertFalse(weather_diagnostics(pairs[:10])["ready"])

    def test_monthly(self):
        self.assertEqual(
            monthly_recommendation(D(600), date(2026, 8, 1), date(2026, 12, 31)), D(120)
        )
        self.assertIsNone(monthly_recommendation(D(600), date(2026, 8, 2), date(2026, 12, 31)))
        self.assertIsNone(
            monthly_recommendation(D(600), date(2026, 8, 1), date(2026, 12, 31), True)
        )
