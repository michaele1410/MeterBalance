import unittest
from types import SimpleNamespace
from datetime import date
from decimal import Decimal
from analytics import summarize


class Tests(unittest.TestCase):
    def test_gaps(self):
        def r(m, v, reset=False):
            return SimpleNamespace(day=date(2026, m, 28), value=Decimal(v), number="a", reset=reset)

        result = summarize([r(1, "10"), r(2, "15"), r(3, "1", True), r(4, "1")], 2026)
        self.assertEqual(result[:5], [None, 5, None, 0, None])


if __name__ == "__main__":
    unittest.main()
