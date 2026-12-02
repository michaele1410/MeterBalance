import unittest
from datetime import date
from ranges import bounds, prior, buckets, range_profile


class Ranges(unittest.TestCase):
    def test_last_month(self):
        self.assertEqual(
            bounds({"range": "last_month"}, 2026, date(2026, 1, 1))[:2],
            (date(2025, 12, 1), date(2025, 12, 31)),
        )

    def test_leap(self):
        self.assertEqual(prior(date(2024, 2, 29)), date(2023, 2, 28))

    def test_cross_year(self):
        self.assertEqual(
            buckets(date(2025, 12, 1), date(2026, 1, 2), "month")[0], [(2025, 12), (2026, 1)]
        )

    def test_missing(self):
        self.assertEqual(
            range_profile([], date(2026, 1, 1), date(2026, 2, 1), "month", today=date(2026, 3, 1))[
                "values"
            ],
            [None, None],
        )

    def test_invalid_boundary(self):
        self.assertEqual(
            bounds(
                {"range": "custom", "from": "0001-01-01", "to": "0001-01-02"},
                2026,
                date(2026, 1, 1),
            )[2],
            "year",
        )
