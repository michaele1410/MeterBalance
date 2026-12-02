import unittest
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from price_units import daily_fixed, tariff_prices


class FixedTest(unittest.TestCase):
    def test_annual(self):
        prices, meta = tariff_prices(dict(base="501,38", base_period="year", vat="19"), "kWh")
        t = SimpleNamespace(
            base=prices["base"].quantize(Decimal(".00000001")),
            capacity=None,
            vat=Decimal(19),
            input_prices=meta,
        )
        for year in (2024, 2026):
            d = date(year, 1, 1)
            total = Decimal(0)
            while d.year == year:
                total += daily_fixed(t, d)
                d += timedelta(days=1)
            self.assertEqual(total.quantize(Decimal(".01")), Decimal("501.38"))

    def test_legacy(self):
        t = SimpleNamespace(
            base=Decimal("41.78"),
            capacity=None,
            vat=None,
            input_prices={
                "base": {"basis": "year", "value": "501.38", "currency": "EUR", "tax": "gross"}
            },
        )
        self.assertEqual(
            (daily_fixed(t, date(2026, 4, 1)) * 30).quantize(Decimal(".01")), Decimal("41.78")
        )
