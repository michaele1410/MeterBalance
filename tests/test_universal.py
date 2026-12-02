import unittest
from universal import parse_rows, HEAD, convert, validate
from decimal import Decimal
from datetime import date
from types import SimpleNamespace


class UniversalTests(unittest.TestCase):
    def test_conversion(self):
        self.assertEqual(convert("4,093", "MWh", "kWh"), Decimal("4093"))
        self.assertEqual(convert("365.828002929688", "m³", "m³"), Decimal("365.828003"))

    def test_parse(self):
        r = parse_rows([HEAD, ["2026-01-01", "Fernwärme", "0001", "4,093", "MWh", "Ja", ""]])[0]
        self.assertEqual(r["number"], "0001")
        self.assertTrue(r["reset"])

    def test_number(self):
        with self.assertRaises(ValueError):
            parse_rows([HEAD, ["2026-01-01", "Fernwärme", 1, 4, "MWh", "Nein", ""]])

    def test_reset(self):
        a = SimpleNamespace(day=date(2026, 1, 1), number="a", value=100, reset=False)
        b = SimpleNamespace(day=date(2026, 1, 2), number="b", value=1, reset=True)
        validate([a, b])
        b.reset = False
        with self.assertRaises(ValueError):
            validate([a, b])
