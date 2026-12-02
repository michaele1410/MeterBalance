import os

def flags(row=None):
    if row is not None:
        return bool(row.ac), bool(row.ac and row.solar)
    ac = os.getenv('ENERGY_AC_CONFIRMED') == 'true'
    return ac, ac and os.getenv('ENERGY_SOLAR_ONLY') == 'true'
