import os


def flags(row=None):
    if row is not None:
        return bool(row.ac), bool(row.ac and row.solar)
    ac = os.getenv("ENERGY_AC_CONFIRMED") == "true"
    return ac, ac and os.getenv("ENERGY_SOLAR_ONLY") == "true"


def return_filters(values):
    """Only known analytics parameters, never an arbitrary redirect target."""
    return {k: values[k] for k in ("year", "period", "range", "meter", "from", "to") if k in values}
