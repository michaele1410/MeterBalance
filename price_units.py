from decimal import Decimal, InvalidOperation

from reading_rules import ENERGY_UNITS as ENERGY


def number(value):
    try:
        n = Decimal(str(value).strip().replace(",", "."))
    except InvalidOperation:
        raise ValueError("Ungültiger Preis") from None
    if not n.is_finite() or n < 0:
        raise ValueError("Preis muss endlich und nicht negativ sein")
    return n


def rate(value, currency, source, target):
    if currency not in ("EUR", "ct"):
        raise ValueError("Ungültige Währungseinheit")
    n = number(value) / (100 if currency == "ct" else 1)
    if source == target:
        return n
    if source not in ENERGY or target not in ENERGY:
        raise ValueError("Preiseinheit passt nicht zum Zähler")
    return n * ENERGY[target] / ENERGY[source]


def monthly(value, period):
    if period not in ("month", "year"):
        raise ValueError("Ungültiger Grundpreiszeitraum")
    return number(value) / (12 if period == "year" else 1)


def taxed(value, mode, vat):
    if mode not in ("net", "gross"):
        raise ValueError("Ungültige Steuerart")
    if mode == "net":
        if vat is None or vat > 100:
            raise ValueError("MwSt. für Nettopreis erforderlich")
        return value * (1 + vat / 100)
    return value


def tariff_prices(form, unit):
    vat = number(form["vat"]) if form.get("vat") else None
    if vat is not None and vat > 100:
        raise ValueError("MwSt. prüfen")
    meta = {}
    result = {}
    for key in ("rate", "base", "wastewater", "capacity"):
        currency = form.get(key + "_currency", "EUR")
        mode = form.get(key + "_tax", "gross")
        basis = (
            form.get("rate_unit", unit)
            if key == "rate"
            else form.get(key + "_period", "month")
            if key in ("base", "capacity")
            else unit
        )
        raw = form.get(key, "").strip()
        if not raw:
            result[key] = None
            continue
        n = number(raw)
        converted = (
            rate(raw, currency, basis, unit)
            if key in ("rate", "wastewater")
            else monthly(rate(raw, currency, "EUR", "EUR"), basis)
        )
        tax_vat = (
            number(form["wastewater_vat"])
            if key == "wastewater" and form.get("wastewater_vat")
            else vat
        )
        if key == "capacity":
            scope = form.get("capacity_scope", "total")
            if scope not in ("total", "kw"):
                raise ValueError("Ungültiger Leistungsbezug")
            if scope == "kw":
                kw = number(form.get("capacity_kw", ""))
                if kw <= 0:
                    raise ValueError("Anschlussleistung muss positiv sein")
                converted *= kw
        result[key] = taxed(converted, mode, tax_vat)
        meta[key] = {"value": format(n, "f"), "currency": currency, "basis": basis, "tax": mode}
        if key == "capacity" and scope == "kw":
            meta[key].update(scope=scope, kw=format(kw, "f"))
        if key == "wastewater" and form.get("wastewater_vat"):
            meta[key]["vat"] = format(tax_vat, "f")
    return result, meta


def daily_fixed(tariff, day):
    """Prorate monthly charges; preserve exact annual input when consistent."""
    import calendar

    days = Decimal(calendar.monthrange(day.year, day.month)[1])
    base = tariff.base or Decimal(0)
    meta = (getattr(tariff, "input_prices", None) or {}).get("base", {})
    if meta.get("basis") == "year":
        try:
            annual = taxed(
                rate(meta["value"], meta["currency"], "EUR", "EUR"), meta["tax"], tariff.vat
            )
            # Old rounded values remain unchanged until explicitly saved again.
            if abs(annual / 12 - base) <= Decimal("0.000000005"):
                base = annual / 12
        except (ValueError, KeyError, TypeError):
            pass
    return (base + (tariff.capacity or Decimal(0))) / days
