import unittest
from datetime import date, timedelta
from decimal import Decimal as D
from reporting import normalized_weather_comparison


class RC19(unittest.TestCase):
    def test_comparison(self):
        pairs = []
        heat = {}
        temps = {}
        for i in range(30):
            d = date(2026, 1, 1) + timedelta(days=i)
            p = d.replace(year=2025)
            g = D(0 if i < 10 else 10)
            pairs.append((d, D(3) + 2 * g, D(20) - g, g))
            temps[p] = D(20 if i < 10 else 5)
            heat[p] = D(3 if i < 10 else 33)
        r = normalized_weather_comparison(pairs, heat, temps, date(2026, 3, 1))
        self.assertTrue(r["ready"])
        self.assertEqual(r["normalized"], r["previous"])
        self.assertEqual(r["change"], 0)
        heat.pop(date(2025, 1, 1))
        self.assertFalse(
            normalized_weather_comparison(pairs, heat, temps, date(2026, 3, 1))["ready"]
        )

    def test_missing(self):
        self.assertFalse(normalized_weather_comparison([], {}, {}, date(2026, 3, 1))["ready"])
