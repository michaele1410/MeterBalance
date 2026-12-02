import unittest
from datetime import date
from types import SimpleNamespace
from analytics_view import chart_labels, reading_points, sort_cards


class AnalyticsViewTests(unittest.TestCase):
    def test_labels_cross_year(self):
        self.assertEqual(
            chart_labels(date(2026, 12, 1), date(2027, 1, 2), "month"), ["12/26", "01/27"]
        )
        self.assertEqual(
            chart_labels(date(2026, 12, 1), date(2027, 1, 2), "quarter"), ["2026 Q4", "2027 Q1"]
        )

    def test_reset_uses_previous_outside_range(self):
        rows = [
            SimpleNamespace(day=date(2026, 1, 1), value=10, number="a", reset=False),
            SimpleNamespace(day=date(2026, 1, 2), value=2, number="b", reset=False),
        ]
        self.assertTrue(reading_points(rows, rows[1].day, rows[1].day, False)[0]["reset"])
        self.assertFalse(reading_points(rows, rows[1].day, rows[1].day, True)[0]["reset"])

    def test_custom_order_and_fallback(self):
        cards = [
            dict(id=1, role="water", name="Wasser"),
            dict(id=2, role="heat", name="Wärme"),
            dict(id=3, role="pv", name="PV"),
        ]
        sort_cards(cards, [3])
        self.assertEqual([c["id"] for c in cards], [3, 2, 1])
