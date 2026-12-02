# Historische README-Änderungsnotizen

### Änderungen in RC2

- Messwerte werden vor der Prüfung auf sechs Dezimalstellen gerundet (Datenbankgenauigkeit). Anzeige-Nachkommastellen bleiben unabhängig.
- Manuelle HA-Abfragen nutzen gespeicherte Entitäten unabhängig vom Automatik-Häkchen; Einzelabfrage je Zähler möglich. Erst Zuordnungen speichern.
- Bilanz zeigt fehlende Rollen, Messtage und Einzelenergien; unter Bilanz können AC- und Solar-Voraussetzungen gespeichert werden. Gespeicherte Einstellungen haben Vorrang vor den optionalen ENVs.
- Keine neuen verpflichtenden ENVs. `init-db` legt die zusätzliche Einstellungstabelle an; ältere JSON-Sicherungen bleiben importierbar.

### rc3 – Datenverwaltung und universeller Import

Unter Datenverwaltung können Ablesungen nach Zähler, Datum und Quelle gelöscht oder von Wh/kWh/MWh in die konfigurierte Einheit umgerechnet werden. Vorher JSON-Sicherung erstellen. Vollständiges Löschen eines Zählers entfernt auch seine Verträge und Anhänge. Der Import erwartet das Blatt `Ablesungen` bzw. UTF-8-CSV mit Semikolon und den Spalten Datum, Zähler, Zählernummer, Zählerstand, Einheit, Zählerwechsel, Bemerkung. Nummern als Text; Datum ISO oder Excel-Datum; Wechsel Ja/Nein. Vorhandene Datensätze werden anhand Datum und Nummer erkannt. Export verwendet dasselbe Format; Quelle wird beim Import als excel gespeichert. Für Fernwärme zuerst den Zielzähler in kWh anlegen. Keine neuen ENVs.

### rc4 – Historische HA-Ablesungen
Unter Home Assistant → Historische HA-Daten importieren: Zeitraum, Intervall und gespeicherte Entitäten auswählen. Die WebSocket-API nutzt HA_URL und HA_TOKEN, keine neuen Pflichtvariablen. Stündliche Langzeitstatistik `state` zur Tagesgrenze, bei Temperatur `mean` der letzten Stunde. Keine Verwendung von `sum` als Zählerstand. Vorschau ist 30 Minuten gültig, Änderungen seit Vorschau verhindern den Import. Nur HA-Historie kann optional ersetzt werden. Bekannte Zählerwechsel und abweichende Nummern werden konservativ blockiert; fehlende Historie wird nicht rekonstruiert. Maximal fünf Jahre je Anfrage; bei Timeout kürzere Zeiträume verwenden. Keine Schemaänderung.

### rc5 – HA-Statistikeinheiten

Statistikeinheiten aus aktuellen und älteren Metadatenfeldern werden unterstützt. Fehlende Einheiten werden nicht geraten; die Vorschau zeigt empfangene und erwartete Einheiten sowie die Anzahl der Statistikstunden und passenden Zeitgrenzen. Keine neuen ENVs.

### RC6 – Historienvorschau

Ausklappbare Vorschau pro Zähler mit verfügbarem Zeitraum, fehlenden Terminen und Konfliktvergleich. Temperatur optional als vollständiges lokales Tagesmittel (23/24/25 Stunden); unvollständige Tage werden ausgelassen. Bei Wochen-/Monatsintervall wird nur der ausgewählte Stichtag gemittelt. Die Strombilanz-Vorprüfung zählt gemeinsame Ablesedaten, nicht gültige Verbrauchsintervalle. Der Abruf zeigt einen unbestimmten Ladeindikator. Keine neuen Umgebungsvariablen oder Datenbankmigrationen.

### RC7
Kosten unterscheiden Tage vor Vertragsbeginn, außerhalb eines Vertrags und fehlende Bewertungen. Die Prognose kann ab Vertragsbeginn bzw. gewähltem Zeitraum bis zum Ende innerhalb des aktuellen Kalenderjahrs laufen, sofern mindestens 30 zusammenhängende bewertete Tage vorhanden sind. Keine automatische Prognose über Kalenderjahresgrenzen. Summen sind Teilbeträge. Die Energiebilanz zeigt erste und letzte gemeinsame Verbrauchstage. Eintagesintervalle und über mehrere Tage verteilte Mengen werden getrennt ausgewiesen. Wärme/Klima zeigt gemeinsame Tage und Heizgradtage (20/15); keine witterungsabhängige Prognose. Keine neuen ENVs oder Datenbankmigrationen.

### RC8: Abrechnungszeitraum und Wärmeprognose

Unter Bilanz & Kosten kann ein individueller Zeitraum über den Jahreswechsel gewählt werden. Auswertungen übernehmen den gewählten Zeitraum beim Wechsel zur Bilanz. Prognosen benötigen mindestens 30 zusammenhängende bewertete Tage ab Zeitraum- bzw. Vertragsbeginn und gültige zukünftige Tarife. Monatswerte sind nach Jahr und Monat getrennt.

Die Wärmeprognose nutzt bei genau einem Celsius-Temperaturzähler ein einfaches Heizgradmodell (20 °C Raumtemperatur, 15 °C Heizgrenze). Mindestens zehn warme und zwanzig kalte gemeinsame Tage sind erforderlich. Für zukünftige Tage dienen vorhandene Temperaturen des Vorjahres als Näherung, keine Wettervorhersage. Bei fehlenden Temperaturen oder ungeeignetem Modell wird auf die bisherige saisonale bzw. lineare Methode zurückgegriffen. Temperaturmessungen sollten Tagesmittel sein. Keine neuen ENVs oder Datenbankmigrationen.

### RC9 – Navigation und Auswertungen
Startseite ist die Auswertung; vier Hauptmenüpunkte und vier Analysebereiche. Einstellungen bündeln bestehende Verwaltungsseiten. Tages- und Wochenauflösung für Verbrauch; Soll-Abschlagsvergleich bei vollständiger Prognose; Wärme-Modellvoraussetzungen sichtbar. Bestehende URLs bleiben erreichbar. Keine Datenmigration. Weitere UX-Wünsche (u.a. Auditlog, automatische Backups, Einzugs-/Abrechnungszeiträume und vollständige Modellvisualisierung) sind noch offen.

### RC10
Wärme & Klima zeigt Modellparameter, warme/kalte Tage und gemeinsame tägliche Wärme-/Temperaturdiagramme. Finanzen zeigt den rechnerischen monatlichen Durchschnittsabschlag bei vollständigen Kalendermonaten und vorhandener Prognose. Auswertungszeitraum und Auflösung werden in der Sitzung gespeichert. Keine Schemaänderung.

### RC11 – CI-Korrektur
Der Smoke-Test prüft die beabsichtigte Weiterleitung von `/` nach `/analytics` und den erfolgreichen Aufruf der Zielseite. Die Einstellungsseite wird ebenfalls geprüft. GitHub Actions für Checkout, Python und Artefakte wurden aktualisiert. Keine neuen ENVs oder Datenbankmigrationen.
