import unittest
from audit import origin_scope, resolve_origin
from energy_settings import return_filters


class RC29(unittest.TestCase):
    def test_origin_scope(self):
        self.assertEqual(resolve_origin("integration"), "Web: integration")
        with origin_scope("HA: Automatisch"):
            self.assertEqual(resolve_origin(), "HA: Automatisch")
            with origin_scope("HA: CLI"):
                self.assertEqual(resolve_origin(), "HA: CLI")
        self.assertEqual(resolve_origin(), "Hintergrund / CLI")

    def test_filter_allowlist(self):
        self.assertEqual(
            return_filters(
                {
                    "year": "2026",
                    "range": "custom",
                    "from": "2026-08-01",
                    "to": "2026-12-01",
                    "next": "https://example.com",
                    "tab": "finance",
                }
            ),
            {"year": "2026", "range": "custom", "from": "2026-08-01", "to": "2026-12-01"},
        )
