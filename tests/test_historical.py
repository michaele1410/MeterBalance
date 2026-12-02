import unittest
from datetime import datetime, date
from openpyxl import Workbook
from historical import workbook_rows, convert_value


class HistoricalTest(unittest.TestCase):
    def test_overlap(self):
        w = Workbook()
        s = w.active
        s.title = "OLD"
        s.cell(2, 2, datetime(2026, 1, 31))
        s.cell(2, 7, 10)
        s = w.create_sheet("2026")
        s.cell(7, 4, datetime(2026, 1, 31))
        s.cell(8, 4, 99)
        s.cell(7, 5, datetime(2026, 2, 28))
        s.cell(8, 5, 100)
        r = workbook_rows(w, date(2026, 12, 1))
        self.assertEqual([x["value"] for x in r], ["10", "100"])

    def test_units(self):
        self.assertEqual(convert_value("1.23", "MWh", "kWh"), 1230)
        with self.assertRaises(ValueError):
            convert_value("1", "m³", "kWh")
