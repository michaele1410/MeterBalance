"""Bounded, credential-free HA synchronization diagnostics."""


def outcome(message):
    if message == "Gespeichert" or message.startswith("Gespeichert:"):
        return "Gespeichert"
    if message == "Übersprungen" or message.startswith("Übersprungen:"):
        return "Übersprungen"
    return "Fehler"


def counts(results):
    result = {k: 0 for k in ("Gespeichert", "Übersprungen", "Fehler")}
    for _, message in results:
        result[outcome(message)] += 1
    return result
