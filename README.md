> Aktuelle Update- und Freigabehinweise: [RELEASE-CHECK.md](RELEASE-CHECK.md). Die nachfolgenden dev-Abschnitte sind historische Entwicklungsnotizen.

# MeterBalance v0.1.0 – Entwicklungsprototyp

Nicht produktionsreif. Eigenständige Implementierung, BottleBalance konnte nicht geklont werden. Keine privaten Excel-Daten enthalten.

## Installation zum Testen
1. Dateien in neues Repository michaele1410/MeterBalance übernehmen.
2. Tag v0.1.0 pushen; GitHub Actions baut das Image. GHCR-Paket öffentlich machen oder Registry-Zugang in Portainer konfigurieren.
3. Portainer: Stack aus portainer-stack.yml erstellen. DB_PASSWORD, SECRET_KEY, ADMIN_PASSWORD (mindestens 12 Zeichen), API_TOKEN als unterschiedliche zufällige Geheimnisse setzen. HTTPS verwenden. Nur für lokalen HTTP-Test COOKIE_SECURE=false setzen.
4. Port 2123 öffnen, Login admin mit ADMIN_PASSWORD. Passwort wird nur beim ersten Start gesetzt. Nicht öffentlich exponieren: Login-Rate-Limit und 2FA fehlen.
5. Excel-Import: Blatt 2026 prüfen. Bei unklaren Zählernummern oder fortgeschriebenen Werten nicht bestätigen. OLD und Jahresübersicht werden noch nicht importiert. Fernwärme MWh ist eine Annahme. Wechsel werden als Unterbrechung der Differenzberechnung behandelt, fehlende Ausbau-/Einbauwerte nicht geschätzt.

## HA (nur lesende REST-API vorhanden)
GET /api/v1/meters mit Authorization: Bearer <API_TOKEN> liefert aktuelle Stände. MQTT Discovery, HA-Datenübernahme und automatische Ablesung fehlen noch. Entity-ID ist reserviert, ohne Funktion.

## Offene Funktionen
BottleBalance-Design/Login, 2FA, Rollen, Audit, Sammelablesung, Korrekturen, vollständiger historischer Import, Vertragsvorbelegung, exakte Wechselbilanz, Tarifkosten, Diagramme, Temperatur, MQTT, HA-Import, Erinnerungen, Fotos, PDF/XLSX-Export, Migrationen, Backup-Oberfläche, automatisierte Tests. CSV-Export vorhanden. Datenbank per pg_dump sichern. Docker-Laufzeit nicht getestet.

## v0.3.0-beta.1-dev14
Zwischenversion: kompakte Karten, deutsche Zahlen und Datumsformate, Sammelablesung. Keine Schemaänderungen. Vor Update PostgreSQL sichern. Stack-Port 2128, bestehendes Volume behalten. GitHub Actions manuell mit v0.3.0-beta.1-dev14 starten und nach erfolgreichem Build Image-Tag in Portainer ändern. Noch keine Übernahme des BottleBalance-Logins, kein MQTT, kein historischer Import. Keine Laufzeitfreigabe ohne Test.

## alpha.2
Grafische Auswertung je Zähler, Monats-/Quartals-/Jahresvergleich, Zählerstandsverlauf, PNG-Export. Lokales Canvas-JavaScript ohne CDN. Differenzen nach Abschlussdatum, keine interpolierten Kalenderwerte. Kein Schemawechsel. Vor Update PostgreSQL sichern. Docker-Laufzeittest noch offen. Kosten-, Temperatur-, MQTT- und historische Import-Erweiterungen sind noch nicht enthalten.

## Alpha.3 – Entwicklungsstand
Neue Tabellen werden beim Start mit create_all ergänzt; keine bestehende Tabelle wird gelöscht. SECRET_KEY unverändert sichern (verschlüsselte TOTP-Geheimnisse). Historische Nummern sind Platzhalter; Übergang zu 2026 und Wechsel prüfen. OLD importiert nur Jahre vor 2026; Jahresübersicht ist aggregiert. Kosten sind ausschließlich variable Teilkosten, keine Abrechnung. Canvas bleibt vorerst erhalten. Kein PostgreSQL-/Browser-/2FA-Laufzeittest in der Erstellungsumgebung.

### Alpha.4
Separate Vertragsstammdaten, Bruttotarife und Abschlagshistorie. Bestehende Nettotarife werden beim Start einmalig in neue Tabellen übernommen (fehlende MwSt. wird wie bisher als 0 behandelt). Alte Spalten bleiben erhalten. Kostenansicht verwendet den Bruttotarif am Ablesetag; Grund-/Leistungspreise und Abschläge sind noch nicht in der Kostenrechnung enthalten. Keine exakte zeitanteilige Abrechnung. Vor Update Datenbank sichern und SECRET_KEY beibehalten.

### Alpha.5 (Teilstand)
HA_URL und HA_TOKEN als Container-Umgebungsvariablen setzen. Unter Home Assistant Entitäten laden, Zählerrollen und automatische Ablesung konfigurieren. Extern täglich `docker exec meterbalance-web flask --app app ha-sync` ausführen. Neue Konfigurationstabelle wird durch init-db erstellt. Vor Update PostgreSQL sichern. Die Tagesverteilung zwischen Ablesungen ist eine Schätzung. Keine vollständige Beta: MQTT, interner Scheduler, Backup-UI, vollständiger Import, Zählerwechsel-Assistent, Chart.js und weitere geplante Funktionen fehlen. Nachkommastellen werden gespeichert, noch nicht überall angewendet.

### Entwicklungsstand beta.1-dev1
Optionaler Scheduler: Dienst aus scheduler-compose.yml unter services ergänzen. HA_SYNC_TIME ist lokale Uhrzeit (Standard 00:05). Nach Neustart wird nach Fälligkeit erneut geprüft; bestehende Tagesablesungen werden übersprungen. Nur ein Scheduler-Dienst vorgesehen. Excel-Export enthält Ablesungen, keine vollständige Datenbanksicherung. HA-Vorschau zeigt umgerechnete Werte. Kein vollständiger Beta-Funktionsumfang; MQTT, Backup/Restore, SMTP, Zählerwechsel-Assistent, vollständiger historischer Import und Chart.js bleiben offen. Keine Live-Tests.

### dev4
Optionale monatliche E-Mail-Erinnerung: `REMINDER_DAY=1` bis `28` im Scheduler setzen (0 deaktiviert). Versand beim täglichen Scheduler-Lauf ab dem gewählten Monatstag, bei Erfolg in PostgreSQL protokolliert. SMTP muss im Scheduler konfiguriert sein. Bei Versandfehler erneuter Versuch beim nächsten täglichen Lauf. Bei Prozessabbruch zwischen Versand und Commit ist eine doppelte Mail möglich.
Jahreshochrechnung in Bilanz & Kosten: lineare Hochrechnung aus mindestens 30 bewerteten Tagen des laufenden Jahres, keine saisonale oder tarifbasierte Zukunftsprognose.

### Strombilanz (dev5)
`ENERGY_AC_CONFIRMED=true` erst setzen, wenn PV und BKW getrennte AC-Erzeugungszähler sind und alle sechs Messpunkte dieselbe Bilanzgrenze haben. `ENERGY_SOLAR_ONLY=true` zusätzlich nur bei ausschließlich solarer Speicherladung und Einspeisung. Nettoquoten sind Intervallschätzungen; Speicherverluste und Ladezustandsänderungen werden nicht separat erfasst. Standardmäßig bleiben unbestätigte Kennzahlen leer.

## v0.3.0-beta.1-dev14
MQTT-Ausgabe vollständig entfernt; HA-REST-Ablesung bleibt erhalten. Alte MQTT-Variablen können aus Portainer entfernt werden. Bereits veröffentlichte retained Discovery-Nachrichten werden nicht automatisch gelöscht. Historische Arbeitspreise werden zusätzlich als lokale SVG-Diagramme angezeigt (keine Chart.js-Abhängigkeit). Backup/Restore, vollständiger historischer Import und saisonale Prognose bleiben offen. Vor Update Datenbank sichern.

### Datensicherung (dev7)
Unter System → Datensicherung können Anwendungsdaten als JSON gesichert und ersetzt werden. Anmeldung, 2FA und Umgebungsvariablen bleiben unverändert. Sicherungen bis 9 MiB; größere Datenbanken mit pg_dump sichern. Vor Wiederherstellung Scheduler stoppen und keine parallelen Änderungen vornehmen. PostgreSQL-Integrationstest steht aus.

### dev11 – Tarif-Eingabe
Arbeits- und Grundpreis unabhängig in Cent/Euro und netto/brutto eingeben. Nur Nettopreise werden mit der angegebenen MwSt. hochgerechnet. Die Originaleingaben werden in `tariff.input_prices` gespeichert; vorhandene Bruttopreise werden nicht umgerechnet. Beim Start ergänzt die PostgreSQL-Migration die JSON-Spalte. Vor dem Update sichern. Alte JSON-Sicherungen ohne diese Spalte werden akzeptiert. Grundpreise werden weiterhin intern auf Monatscent gerundet. Abwasser und Leistungspreis bleiben brutto. PostgreSQL-Migration und Restore noch nicht live getestet.

## v0.3.0-beta.1-dev16
Auswertungen: responsive Übersicht aller aktiven Zähler, Jahresvergleich, Kalenderintervalle mit Messabdeckung, Temperaturmittelwerte, Einzelansicht und PNG-Export. Keine Schemaänderung. Kosten bleiben unter Bilanz & Kosten. Lokale Canvas-Diagramme ohne CDN. Teilperioden sind keine vollständigen Kalenderwerte.

## v0.3.0-beta.1-dev17
- Einzelablesungsformular aus dem Dashboard entfernt; Ablesung weiterhin im eigenen Tab.

## v0.3.0-beta.1-dev18

Zähler hinzufügen in Zähler & Verträge verschoben; nach dem Anlegen Rückkehr zur Verwaltung.

## v0.3.0-beta.1-dev20
Energieübersicht mit gemeinsamen Messtagen und bedingtem Hausverbrauch. Keine direkten PV-Flüsse abgeleitet.

## v0.3.0-beta.1-dev21
Auswertungsfilter gelten auch für Kosten und PV. Die Jahresprognose bleibt auf das aktuelle Kalenderjahr beschränkt. CI prüft PostgreSQL und ARM64 unter QEMU vor Veröffentlichung. Keine neue Datenbankmigration.
