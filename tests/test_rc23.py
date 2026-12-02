import unittest
from datetime import date
from ranges import billing_anchor, billing_bounds, bounds


class BillingTests(unittest.TestCase):
    def test_cross_year(self):
        self.assertEqual(billing_bounds("08-01", 2026), (date(2026, 8, 1), date(2027, 7, 31)))

    def test_leap(self):
        self.assertEqual(billing_bounds("02-29", 2025), (date(2025, 2, 28), date(2026, 2, 27)))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            billing_anchor("04-31")

    def test_filter(self):
        r = billing_bounds("08-01", 2026)
        self.assertEqual(
            bounds({"range": "billing"}, 2026, date(2026, 12, 2), billing_range=r), (*r, "billing")
        )
