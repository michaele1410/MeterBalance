import unittest
from decimal import Decimal as D
from datetime import date, timedelta
from preferences import heating_settings
from reporting import heating_degree, heat_weather, weather_diagnostics
from forecasting import weather_model


class RC16(unittest.TestCase):
    def test_settings(self):
        self.assertEqual(heating_settings("21.5", "16"), (D("21.5"), D(16)))
        for a, b in [("NaN", 15), (20, 21), (31, 15), (20, -1)]:
            with self.assertRaises(ValueError):
                heating_settings(a, b)

    def test_degree(self):
        self.assertEqual(heating_degree(D(15), D(21), D(16)), 6)
        self.assertEqual(heating_degree(D(16), D(21), D(16)), 0)

    def test_fit_and_forecast(self):
        a = date(2025, 1, 1)
        days = [a + timedelta(days=i) for i in range(30)]
        temps = {d: D(17 if i < 10 else 15) for i, d in enumerate(days)}
        usage = {d: D(3) + 2 * heating_degree(t, D(21), D(16)) for d, t in temps.items()}
        pairs = heat_weather(usage, temps, a, days[-1], date(2026, 1, 1), D(21), D(16))
        result = weather_diagnostics(pairs)
        self.assertTrue(result["ready"])
        self.assertEqual(result["rmse"], 0)
        model = weather_model(usage, temps, usage, date(2026, 1, 1), D(21), D(16))
        self.assertEqual(model(date(2026, 1, 11)), 15)
