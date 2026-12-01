from decimal import Decimal, InvalidOperation

ENERGY = {'Wh': Decimal('0.001'), 'kWh': Decimal(1), 'MWh': Decimal(1000)}

def number(value):
    try:
        n = Decimal(str(value).strip().replace(',', '.'))
    except InvalidOperation:
        raise ValueError('Ungültiger Preis') from None
    if not n.is_finite() or n < 0:
        raise ValueError('Preis muss endlich und nicht negativ sein')
    return n

def rate(value, currency, source, target):
    if currency not in ('EUR', 'ct'):
        raise ValueError('Ungültige Währungseinheit')
    n = number(value) / (100 if currency == 'ct' else 1)
    if source == target:
        return n
    if source not in ENERGY or target not in ENERGY:
        raise ValueError('Preiseinheit passt nicht zum Zähler')
    return n * ENERGY[target] / ENERGY[source]

def monthly(value, period):
    if period not in ('month', 'year'):
        raise ValueError('Ungültiger Grundpreiszeitraum')
    return number(value) / (12 if period == 'year' else 1)
