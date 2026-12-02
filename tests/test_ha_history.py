import unittest
from datetime import date, datetime, timezone
from decimal import Decimal as D
from types import SimpleNamespace as S
from ha_history import samples, plan, SOURCE


class History(unittest.TestCase):
    def test_boundary(self):
        d = date(2026, 8, 4)
        stamp = datetime(2026, 8, 3, 22, tzinfo=timezone.utc).timestamp() * 1000
        self.assertEqual(samples([dict(end=stamp, state=42, sum=9)], d, d, "day"), [(d, 42)])

    def test_missing(self):
        d = date(2026, 8, 4)
        self.assertEqual(samples([dict(end=0, sum=9)], d, d, "day"), [])

    def test_protect(self):
        d = date(2026, 8, 4)
        r = S(day=d, value=D(4), number="A", reset=False, source="excel", id=1)
        self.assertIsNone(plan([r], [(d, D(5))], "A", replace=True)[0][3])

    def test_reset(self):
        d = date(2026, 8, 4)
        r = S(day=date(2026, 8, 5), value=D(4), number="B", reset=True, source="excel", id=1)
        self.assertIsNone(plan([r], [(d, D(5))], "B")[0][3])

    def test_new(self):
        d = date(2026, 8, 4)
        self.assertEqual(plan([], [(d, D(5))], "A")[0][3].value, D(5))

    def test_replace(self):
        d = date(2026, 8, 4)
        r = S(day=d, value=D(4), number="A", reset=False, source=SOURCE, id=1)
        self.assertEqual(plan([r], [(d, D(5))], "A", replace=True)[0][3].id, 1)


class StatisticUnits(unittest.TestCase):
    def test_metadata(self):
        from ha_history import statistic_units

        self.assertEqual(
            statistic_units(
                [
                    dict(
                        statistic_id="a",
                        statistics_unit_of_measurement="Wh",
                        unit_of_measurement="kWh",
                    ),
                    dict(statistic_id="b", unit_of_measurement="MWh"),
                    dict(statistic_id="c", unit="m³"),
                    dict(statistic_id="a"),
                ]
            ),
            {"a": "Wh", "b": "MWh", "c": "m³"},
        )

    def test_energy(self):
        from ha_history import convert_statistic

        self.assertEqual(convert_statistic(1200, "Wh", "kWh"), D("1.2"))
        self.assertEqual(convert_statistic(4.093, "MWh", "kWh"), D(4093))

    def test_water_temperature(self):
        from ha_history import convert_statistic

        self.assertEqual(convert_statistic(1200, "L", "m³"), D("1.2"))
        self.assertEqual(convert_statistic(3, "m3", "m³"), D(3))
        self.assertEqual(convert_statistic(32, "°F", "°C"), D(0))

    def test_missing_and_incompatible(self):
        from ha_history import convert_statistic

        for unit in (None, "W"):
            with self.assertRaisesRegex(ValueError, "HA-Statistikeinheit.*Zählereinheit"):
                convert_statistic(5, unit, "kWh")


class RC6(unittest.TestCase):
    def test_daily_temperature_dst(self):
        from ha_history import day_hours, ZONE
        from datetime import timedelta, time

        for d, n in [(date(2026, 3, 29), 23), (date(2026, 10, 25), 25)]:
            self.assertEqual(day_hours(d), n)
            a = datetime.combine(d, time.min, ZONE).astimezone(timezone.utc)
            rows = [
                dict(end=(a + timedelta(hours=i + 1)).timestamp() * 1000, mean=i) for i in range(n)
            ]
            self.assertEqual(samples(rows, d, d, "day", True, "daily"), [(d, D(n - 1) / 2)])
            self.assertEqual(samples(rows[:-1], d, d, "day", True, "daily"), [])

    def test_conflict_details(self):
        d = date(2026, 8, 4)
        r = S(day=d, value=D(10), number="A", reset=False, source="excel", id=1)
        details = {}
        plan([r], [(date(2026, 8, 5), D(5))], "A", diagnostics=details)
        self.assertIn("rückläufigen", details[date(2026, 8, 5)])
        self.assertIn("10", details[date(2026, 8, 5)])
