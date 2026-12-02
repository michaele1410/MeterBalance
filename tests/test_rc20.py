import unittest
from decimal import Decimal
from invoices import validate, difference


class InvoiceTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate("2025-01-01", "2025-12-31", "123,45")[2], Decimal("123.45"))

    def test_invalid(self):
        for n in ("NaN", "-1", "1.001"):
            with self.assertRaises(ValueError):
                validate("2025-01-01", "2025-12-31", n)

    def test_difference(self):
        c = dict(total=Decimal(100), days=31, missing=0, before=0, outside=0)
        self.assertEqual(difference(c, Decimal(110), 31), 10)
        self.assertIsNone(difference(c, Decimal(110), 32))
