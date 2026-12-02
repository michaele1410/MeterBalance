import unittest
from datetime import date
from types import SimpleNamespace as R
from quality import inspect_readings


class QualityTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(len(inspect_readings([], date.today())), 1)

    def test_drop(self):
        rows = [
            R(day=date(2026, 1, 1), number="a", value=5, reset=False),
            R(day=date(2026, 1, 2), number="a", value=2, reset=False),
        ]
        self.assertEqual(len(inspect_readings(rows, date.today())), 1)
        self.assertEqual(inspect_readings(rows, date.today(), temperature=True), [])
        rows[1].reset = True
        self.assertEqual(inspect_readings(rows, date.today()), [])

    def test_number(self):
        rows = [
            R(day=date(2026, 1, 1), number="a", value=5, reset=False),
            R(day=date(2026, 1, 2), number="b", value=6, reset=False),
        ]
        self.assertEqual(len(inspect_readings(rows, date.today())), 1)

    def test_spike(self):
        from datetime import timedelta

        rows = [
            R(day=date(2026, 1, 1) + timedelta(days=i), number="a", value=i, reset=False)
            for i in range(8)
        ]
        rows.append(R(day=date(2026, 1, 9), number="a", value=20, reset=False))
        self.assertEqual(len(inspect_readings(rows, date(2026, 1, 9))), 1)
        self.assertEqual(inspect_readings(rows, date(2026, 1, 9), temperature=True), [])

    def test_stale(self):
        rows = [R(day=date(2026, 1, 1), number="a", value=5, reset=False)]
        self.assertEqual(len(inspect_readings(rows, date(2026, 1, 4), automatic=True)), 1)
        self.assertEqual(inspect_readings(rows, date(2026, 1, 4)), [])

    def test_long_interval(self):
        from datetime import timedelta

        rows = [
            R(day=date(2026, 1, 1) + timedelta(days=i), number="a", value=i, reset=False)
            for i in range(8)
        ]
        rows.append(R(day=date(2026, 1, 28), number="a", value=27, reset=False))
        self.assertEqual(inspect_readings(rows, date(2026, 1, 28)), [])

    def test_future_negative(self):
        rows = [R(day=date(2026, 1, 2), number="a", value=-1, reset=False)]
        self.assertEqual(len(inspect_readings(rows, date(2026, 1, 1))), 2)

    def test_gap(self):
        rows = [
            R(day=date(2026, 1, 1), number="a", value=1, reset=False),
            R(day=date(2026, 3, 1), number="a", value=2, reset=False),
        ]
        self.assertEqual(len(inspect_readings(rows, date(2026, 3, 1))), 1)

    def test_contract_overlap_and_gap(self):
        from quality import inspect_contracts

        d = lambda n: date(2026, 1, n)
        contracts = [R(start=d(1), end=d(4)), R(start=d(3), end=d(5)), R(start=d(8), end=None)]
        self.assertEqual(
            inspect_contracts(contracts, d(1), d(10), lambda c, t: R(rate=0)),
            [("Überlappende Verträge", d(3)), ("Lücke in der Vertragslaufzeit", d(6))],
        )

    def test_missing_tariff(self):
        from quality import inspect_contracts

        d = lambda n: date(2026, 1, n)
        self.assertEqual(
            inspect_contracts([R(start=d(1), end=None)], d(1), d(10), lambda c, t: None),
            [("Historischer Arbeitspreis fehlt", d(1))],
        )
