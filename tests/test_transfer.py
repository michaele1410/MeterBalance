import unittest

from transfer_routes import spreadsheet_text


class SpreadsheetExportTest(unittest.TestCase):
    def test_formula_like_text_is_escaped(self):
        for text in ("=A1", " +2", "@name", "-1", "\tdata", "\rtext"):
            with self.subTest(text=text):
                self.assertEqual(spreadsheet_text(text), "'" + text)

    def test_regular_text_and_meter_numbers_are_preserved(self):
        for text in ("", "0012", "Küche", "Hinweis: +2"):
            self.assertEqual(spreadsheet_text(text), text)
