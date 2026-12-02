import unittest
from decimal import Decimal as D
from energy import electricity_balance


class BalanceTest(unittest.TestCase):
    def setUp(self):
        self.v = dict(
            pv=D(80), bkw=D(20), import_=D(30), export=D(40), charge=D(20), discharge=D(10)
        )
        self.v["import"] = self.v.pop("import_")

    def test_unconfirmed(self):
        self.assertIsNone(electricity_balance(self.v)["load"])

    def test_grid_charge_unknown(self):
        r = electricity_balance(self.v, True)
        self.assertEqual(r["load"], 80)
        self.assertIsNone(r["autonomy"])

    def test_solar(self):
        r = electricity_balance(self.v, True, True)
        self.assertEqual(r["self_use"], 60)
        self.assertEqual(r["autonomy"], D("62.5"))

    def test_export_exceeds_generation(self):
        self.v["export"] = D(110)
        self.assertIsNone(electricity_balance(self.v, True, True)["self_use"])
