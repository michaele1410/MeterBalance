import unittest
from ha_status import counts, outcome


class StatusTests(unittest.TestCase):
    def test_counts(self):
        self.assertEqual(
            counts(
                [("A", "Gespeichert: 3"), ("B", "Übersprungen: heute"), ("C", "Fehler: unbekannt")]
            ),
            {"Gespeichert": 1, "Übersprungen": 1, "Fehler": 1},
        )

    def test_labels(self):
        self.assertEqual(counts([("A", "Gespeichert"), ("B", "Übersprungen")])["Fehler"], 0)

    def test_unknown(self):
        self.assertEqual(outcome("unknown"), "Fehler")
