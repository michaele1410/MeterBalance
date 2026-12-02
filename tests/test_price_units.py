import unittest
from decimal import Decimal
from price_units import rate, monthly


class PriceTest(unittest.TestCase):
    def test_heat(self):
        self.assertEqual(rate("12,065", "ct", "kWh", "MWh"), Decimal("120.65"))

    def test_power(self):
        self.assertEqual(rate("29,90", "ct", "kWh", "kWh"), Decimal("0.299"))

    def test_existing(self):
        self.assertEqual(rate("120.65", "EUR", "MWh", "MWh"), Decimal("120.65"))

    def test_water(self):
        self.assertEqual(rate("250", "ct", "m³", "m³"), Decimal("2.5"))

    def test_base(self):
        self.assertEqual(monthly("501,38", "year").quantize(Decimal(".01")), Decimal("41.78"))

    def test_invalid(self):
        for args in [
            ("1", "EUR", "m³", "kWh"),
            ("NaN", "ct", "kWh", "MWh"),
            ("-1", "ct", "kWh", "kWh"),
        ]:
            with self.assertRaises(ValueError):
                rate(*args)


class TariffInputTest(unittest.TestCase):
    def test_independent_tax_and_currency(self):
        from price_units import tariff_prices

        f = dict(
            rate="10",
            rate_currency="ct",
            rate_unit="kWh",
            rate_tax="net",
            base="50138",
            base_currency="ct",
            base_period="year",
            base_tax="gross",
            vat="19",
        )
        prices, meta = tariff_prices(f, "MWh")
        self.assertEqual(prices["rate"], Decimal("119"))
        self.assertEqual(prices["base"].quantize(Decimal(".01")), Decimal("41.78"))
        self.assertEqual(
            meta["base"], dict(value="50138", currency="ct", basis="year", tax="gross")
        )

    def test_gross_unchanged(self):
        from price_units import tariff_prices

        prices, _ = tariff_prices(dict(rate="12,065", base="41,78", vat="19"), "kWh")
        self.assertEqual(
            prices,
            dict(rate=Decimal("12.065"), base=Decimal("41.78"), wastewater=None, capacity=None),
        )

    def test_net_base(self):
        from price_units import tariff_prices

        prices, _ = tariff_prices(dict(base="100", base_tax="net", vat="19"), "kWh")
        self.assertEqual(prices["base"], Decimal("119"))

    def test_net_requires_vat(self):
        from price_units import tariff_prices

        with self.assertRaises(ValueError):
            tariff_prices(dict(rate="10", rate_tax="net"), "kWh")

    def test_roundtrip_metadata(self):
        from price_units import tariff_prices

        prices, meta = tariff_prices(
            dict(
                rate="12,065",
                rate_currency="ct",
                rate_unit="kWh",
                base="501,38",
                base_period="year",
                vat="19",
            ),
            "MWh",
        )
        f = {"vat": "19"}
        for k, v in meta.items():
            f.update(
                {
                    k: v["value"],
                    k + "_currency": v["currency"],
                    k + "_tax": v["tax"],
                    k + ("_unit" if k == "rate" else "_period"): v["basis"],
                }
            )
        self.assertEqual(tariff_prices(f, "MWh"), (prices, meta))

    def test_additional_prices(self):
        from price_units import tariff_prices

        p, m = tariff_prices(
            dict(
                wastewater="250",
                wastewater_currency="ct",
                wastewater_tax="net",
                vat="19",
                capacity="120",
                capacity_period="year",
                capacity_tax="net",
            ),
            "m³",
        )
        self.assertEqual(p["wastewater"], Decimal("2.975"))
        self.assertEqual(p["capacity"], Decimal("11.9"))
        self.assertEqual(m["capacity"]["basis"], "year")


class CapacityTest(unittest.TestCase):
    def test_kw(self):
        from price_units import tariff_prices

        p, m = tariff_prices(
            dict(capacity="50.88", capacity_period="year", capacity_scope="kw", capacity_kw="20"),
            "MWh",
        )
        self.assertEqual(p["capacity"], Decimal("84.8"))
        self.assertEqual(m["capacity"]["kw"], "20")

    def test_invalid_kw(self):
        from price_units import tariff_prices

        with self.assertRaises(ValueError):
            tariff_prices(dict(capacity="50", capacity_scope="kw", capacity_kw="0"), "MWh")

    def test_separate_vat(self):
        from price_units import tariff_prices

        p, m = tariff_prices(
            dict(
                rate="2",
                rate_tax="net",
                vat="7",
                wastewater="3.21",
                wastewater_tax="net",
                wastewater_vat="0",
            ),
            "m³",
        )
        self.assertEqual(p["rate"], Decimal("2.14"))
        self.assertEqual(p["wastewater"], Decimal("3.21"))
