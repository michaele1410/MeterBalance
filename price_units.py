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

def taxed(value, mode, vat):
    if mode not in ('net','gross'):
        raise ValueError('Ungültige Steuerart')
    if mode == 'net':
        if vat is None or vat > 100:
            raise ValueError('MwSt. für Nettopreis erforderlich')
        return value * (1 + vat / 100)
    return value

def tariff_prices(form, unit):
    vat = number(form['vat']) if form.get('vat') else None
    if vat is not None and vat > 100:
        raise ValueError('MwSt. prüfen')
    meta = {}
    result = {}
    for key in ('rate','base'):
        currency = form.get(key+'_currency','EUR')
        mode = form.get(key+'_tax','gross')
        basis = form.get('rate_unit',unit) if key=='rate' else form.get('base_period','month')
        raw = form.get(key,'').strip()
        if not raw:
            result[key] = None
            continue
        n = number(raw)
        converted = rate(raw,currency,basis,unit) if key=='rate' else monthly(rate(raw,currency,'EUR','EUR'),basis)
        result[key] = taxed(converted,mode,vat)
        meta[key] = {'value':format(n,'f'),'currency':currency,'basis':basis,'tax':mode}
    return result, meta
