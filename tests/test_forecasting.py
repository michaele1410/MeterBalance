import unittest
from datetime import date
from decimal import Decimal
from forecasting import annual_projection


class ForecastTest(unittest.TestCase):
    def test_projection(self):
        self.assertEqual(
            annual_projection(2024, 30, Decimal(30), 0, date(2024, 3, 1)), Decimal(366)
        )

    def test_missing(self):
        for year, days, missing in [(2024, 29, 0), (2024, 30, 1), (2023, 30, 0)]:
            self.assertIsNone(annual_projection(year, days, Decimal(30), missing, date(2024, 3, 1)))


class TariffForecastTest(unittest.TestCase):
    def test_future_rate(self):
        from forecasting import tariff_projection
        from datetime import timedelta

        usage = {date(2026, 1, 1) + timedelta(days=i): Decimal(1) for i in range(31)}
        result, method = tariff_projection(2026, date(2026, 2, 1), usage, usage, lambda d, v: v * 2)
        self.assertEqual(result, Decimal(699))
        self.assertEqual(method, "Linearer Verbrauch")
        self.assertEqual(
            tariff_projection(2026, date(2026, 2, 1), usage, usage, lambda d, v: None), (None, None)
        )

    def test_seasonal(self):
        from forecasting import tariff_projection
        from datetime import timedelta

        usage = {
            date(2025, 1, 1) + timedelta(days=i): Decimal(2 if i < 31 else 1) for i in range(365)
        }
        actual = {date(2026, 1, 1) + timedelta(days=i): Decimal(2) for i in range(31)}
        usage.update(actual)
        self.assertEqual(
            tariff_projection(2026, date(2026, 2, 1), usage, actual, lambda d, v: v),
            (Decimal(396), "Saisonal (Vorjahr)"),
        )


class ForecastCurveTest(unittest.TestCase):
    def test_monthly_reconciles(self):
        from forecasting import tariff_projection
        from datetime import timedelta

        actual = {date(2026, 1, 1) + timedelta(days=i): Decimal(1) for i in range(31)}
        curve = {}
        total, _ = tariff_projection(
            2026, date(2026, 2, 1), actual, actual, lambda d, v: v * 2, curve=curve
        )
        self.assertEqual(sum(curve.values()) + sum(actual.values()), total)
        self.assertEqual(curve[2], 56)
        self.assertNotIn(1, curve)


class RC8ForecastTest(unittest.TestCase):
    def test_cross_year(self):
        from forecasting import tariff_projection
        from datetime import timedelta

        start = date(2026, 12, 1)
        actual = {start + timedelta(days=i): Decimal(1) for i in range(31)}
        curve = {}
        total, _ = tariff_projection(
            2026,
            date(2027, 1, 1),
            actual,
            actual,
            lambda d, v: v,
            start=start,
            end=date(2027, 2, 1),
            curve=curve,
            dated_curve=True,
        )
        self.assertEqual(total, 62)
        self.assertEqual(curve, {(2027, 1): 31})

    def test_weather(self):
        from forecasting import weather_model, tariff_projection
        from datetime import timedelta

        start = date(2026, 1, 1)
        days = [start + timedelta(days=i) for i in range(30)]
        temps = {d: Decimal(16 if i < 10 else 10) for i, d in enumerate(days)}
        usage = {d: Decimal(2 if i < 10 else 12) for i, d in enumerate(days)}
        temps[date(2025, 1, 31)] = Decimal(5)
        model = weather_model(usage, temps, days, date(2026, 1, 31))
        self.assertEqual(model(date(2026, 1, 31)), 17)
        self.assertIsNone(model(date(2026, 2, 1)))
        total, method = tariff_projection(
            2026,
            date(2026, 1, 31),
            usage,
            usage,
            lambda d, v: v,
            start=start,
            end=date(2026, 2, 1),
            weather=model,
        )
        self.assertEqual(total, 277)
        self.assertIn("Witterung", method)
        _, method = tariff_projection(
            2026,
            date(2026, 1, 31),
            usage,
            usage,
            lambda d, v: v,
            start=start,
            end=date(2026, 2, 2),
            weather=model,
        )
        self.assertEqual(method, "Linearer Verbrauch")
