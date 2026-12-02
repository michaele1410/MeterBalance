import unittest
from audit import FIELDS, install


class AuditTest(unittest.TestCase):
    def test_allowlist(self):
        self.assertNotIn("security", FIELDS)
        self.assertNotIn("config", FIELDS)
        for fields in FIELDS.values():
            self.assertFalse(
                set(fields.split())
                & {"password", "token", "data", "note", "customer", "reference", "entity"}
            )

    def test_trigger_install(self):
        class Connection:
            def __init__(self):
                self.sql = []

            def execute(self, stmt):
                self.sql.append(str(stmt))

        c = Connection()
        install(c)
        self.assertEqual(len(c.sql), 1 + 2 * len(FIELDS))
        for table in FIELDS:
            self.assertTrue(
                any("AFTER INSERT OR UPDATE OR DELETE ON " + table + " " in s for s in c.sql)
            )

    def test_retention(self):
        from audit import retention_days

        self.assertEqual(retention_days("0"), 0)
        self.assertEqual(retention_days("365"), 365)
        for v in ("-1", "36501", "x"):
            with self.assertRaises(ValueError):
                retention_days(v)
