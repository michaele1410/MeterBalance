import unittest
from datetime import date
from ranges import bounds
from preferences import parse_date


class PreferencesTests(unittest.TestCase):
    def test_move_in(self):
        self.assertEqual(
            bounds({"range": "move_in"}, 2026, date(2026, 12, 2), "2026-08-01"),
            (date(2026, 8, 1), date(2026, 12, 2), "move_in"),
        )

    def test_missing_move_in(self):
        self.assertEqual(bounds({"range": "move_in"}, 2026, date(2026, 12, 2))[2], "year")

    def test_future_move_in(self):
        self.assertEqual(
            bounds({"range": "move_in"}, 2026, date(2026, 12, 2), "2027-01-01")[2], "year"
        )

    def test_invalid_date(self):
        with self.assertRaises(ValueError):
            parse_date("0001-01-01")
