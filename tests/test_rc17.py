import unittest
from datetime import date
from types import SimpleNamespace
from preferences import meter_order
from ranges import contract_bounds, bounds


class RC17(unittest.TestCase):
    def test_order(self):
        self.assertEqual(meter_order("3, 1", [1, 2, 3]), [3, 1])
        for v in ["1,1", "4", "abc"]:
            with self.assertRaises(ValueError):
                meter_order(v, [1, 2, 3])

    def test_contract(self):
        c = SimpleNamespace(start=date(2026, 8, 1), end=None)
        today = date(2026, 12, 2)
        r = contract_bounds([c], today, 2026)
        self.assertEqual(
            bounds({"range": "contract"}, 2026, today, None, r), (c.start, today, "contract")
        )
        self.assertIsNone(contract_bounds([c, c], today, 2026))
        self.assertEqual(bounds({"range": "contract"}, 2026, today)[2], "year")
