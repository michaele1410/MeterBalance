import unittest
from datetime import date, timedelta
from decimal import Decimal as D
from types import SimpleNamespace as S
from reporting import contract_window, day_class, coverage_detail, heat_weather, finance_summary
from forecasting import tariff_projection


class ReportingTests(unittest.TestCase):
    def test_contract(self):
        c = S(start=date(2026, 8, 1), end=None)
        self.assertEqual(contract_window([c], 2026), c.start)
        self.assertEqual(day_class([c], date(2026, 7, 1)), "before")
        self.assertEqual(day_class([c], c.start), "covered")

    def test_intervals(self):
        a = date(2026, 1, 1)
        rows = [
            S(day=a + timedelta(days=i), number="a", reset=False, value=D(i)) for i in (0, 1, 4)
        ]
        self.assertEqual(
            coverage_detail(rows, a, a + timedelta(days=4), a + timedelta(days=4)), (1, 3)
        )

    def test_weather(self):
        a = date(2026, 1, 1)
        self.assertEqual(heat_weather({a: D(5)}, {a: D(10)}, a, a, a + timedelta(days=1))[0][3], 10)

    def test_summary(self):
        self.assertEqual(
            finance_summary([dict(total=D(10), income=False), dict(total=D(3), income=True)])[
                "net"
            ],
            7,
        )

    def test_period(self):
        a = date(2026, 8, 1)
        actual = {a + timedelta(days=i): D(1) for i in range(31)}
        self.assertEqual(
            tariff_projection(
                2026,
                date(2026, 9, 1),
                actual,
                actual,
                lambda d, v: v,
                start=a,
                end=date(2026, 10, 1),
            )[0],
            61,
        )
