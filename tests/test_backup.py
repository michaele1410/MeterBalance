import unittest
from datetime import date
from decimal import Decimal
from sqlalchemy import Column, Numeric, Date, LargeBinary, Integer
from backup import encode, decode


class BackupTest(unittest.TestCase):
    def test_roundtrip(self):
        for typ, value in [
            (Numeric, Decimal("123.456789")),
            (Date, date(2026, 1, 1)),
            (LargeBinary, b"\x00\xff"),
            (Integer, 12),
        ]:
            self.assertEqual(decode(encode(value), Column("x", typ)), value)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            decode("NaN", Column("x", Numeric))
        with self.assertRaises(ValueError):
            decode(True, Column("x", Integer))
