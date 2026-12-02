import unittest
from types import SimpleNamespace
from datetime import date
from decimal import Decimal
from dashboard import profile


def r(d, v, reset=False):
    return SimpleNamespace(day=date.fromisoformat(d), value=Decimal(v), number="a", reset=reset)


class DashboardTests(unittest.TestCase):
    def test_calendar_split(self):
        p = profile([r("2026-01-30", 0), r("2026-02-03", 40)], 2026, today=date(2026, 3, 1))
        self.assertEqual(p["values"][:3], [20, 20, None])
        self.assertEqual(p["days"], 4)

    def test_reset(self):
        p = profile([r("2026-01-01", 100), r("2026-01-02", 0, True)], 2026, today=date(2026, 3, 1))
        self.assertIsNone(p["total"])

    def test_temperature(self):
        p = profile(
            [r("2026-01-01", -5), r("2026-02-01", 10), r("2026-02-02", 10)],
            2026,
            temperature=True,
            today=date(2026, 3, 1),
        )
        self.assertEqual(p["total"], 5)

    def test_zero_and_future(self):
        p = profile([r("2026-01-01", 0), r("2026-01-03", 0)], 2026, today=date(2026, 1, 2))
        self.assertEqual(p["total"], 0)
        self.assertEqual(p["days"], 1)


class MoneyTests(unittest.TestCase):
    def test_missing_is_not_zero(self):
        from dashboard import monthly_money

        a, b = date(2026, 1, 1), date(2026, 1, 2)
        result = monthly_money({a: 1, b: 2}, {a: Decimal(0)}, {a: 1, b: 2}, 2026)
        self.assertIsNone(result[0]["cost"])
        self.assertEqual(result[0]["advance"], 3)
        self.assertIsNone(result[1]["cost"])

    def test_zero(self):
        from dashboard import monthly_money

        a = date(2026, 1, 1)
        self.assertEqual(monthly_money({a: 0}, {a: 0}, {}, 2026)[0]["cost"], 0)


class EnergyOverviewTests(unittest.TestCase):
    def test_missing_load(self):
        from dashboard import energy_overview

        a = dict(
            generation=10, load=None, grid_import=2, grid_export=3, charge=4, discharge=1, days=2
        )
        b = dict(a, load=6, days=3)
        e = energy_overview([a, b])
        self.assertEqual(e["generation"], 20)
        self.assertEqual(e["days"], 5)
        self.assertIsNone(e["load"])

    def test_empty_and_zero(self):
        from dashboard import energy_overview

        self.assertIsNone(energy_overview([]))
        a = dict(generation=0, load=0, grid_import=0, grid_export=0, charge=0, discharge=0, days=1)
        self.assertEqual(energy_overview([a])["load"], 0)


class CrossYearMoneyTests(unittest.TestCase):
    def test_range(self):
        from dashboard import monthly_money

        a, b, c = date(2024, 12, 30), date(2025, 1, 1), date(2025, 1, 2)
        values = {a: 1, b: 2, c: 3}
        result = monthly_money(values, values, values, 2025, a, b)
        self.assertEqual(
            [(x["label"], x["cost"]) for x in result], [("12/2024", 1), ("01/2025", 2)]
        )
