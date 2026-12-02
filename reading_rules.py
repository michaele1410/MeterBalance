"""Counter continuity and energy-unit conversion shared by readers and reports."""

from decimal import Decimal

from reading_values import reading_value

ENERGY_UNITS = {"Wh": Decimal("0.001"), "kWh": Decimal(1), "MWh": Decimal(1000)}


def counter_delta(previous, current):
    if current.reset or previous.number != current.number or current.value < previous.value:
        return None
    return current.value - previous.value


def convert_reading(raw, source, target, *, signed=False):
    value = Decimal(str(raw).replace(",", "."))
    if source != target:
        if source not in ENERGY_UNITS or target not in ENERGY_UNITS:
            raise ValueError("Inkompatible Einheiten")
        value = value * ENERGY_UNITS[source] / ENERGY_UNITS[target]
    return reading_value(value, signed)
