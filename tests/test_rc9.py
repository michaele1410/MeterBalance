import unittest
from datetime import date
from decimal import Decimal
from types import SimpleNamespace as S
from ranges import buckets
from reporting import projected_advances


class RC9(unittest.TestCase):
    def test_daily_weekly(self):
        a, b = date(2026, 12, 1), date(2026, 12, 8)
        self.assertEqual(len(buckets(a, b, "day")[0]), 8)
        self.assertEqual(len(buckets(a, b, "week")[0]), 2)

    def test_advance(self):
        a, b = date(2026, 11, 1), date(2026, 11, 30)
        c = S(id=1, start=a, end=None)
        v = S(contract_id=1, start=a, amount=Decimal(120))
        self.assertEqual(projected_advances([c], [v], a, b), Decimal(120))
        self.assertIsNone(projected_advances([c], [], a, b))
