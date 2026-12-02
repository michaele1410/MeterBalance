> Historisches Entwicklungsprotokoll. Aktueller Prüf- und Freigabestand: [RELEASE-CHECK.md](../../RELEASE-CHECK.md).

# dev3
Auf Basis des hochgeladenen dev2. Neu: Gunicorn gthread, HTTP-Healthcheck mit DB-Prüfung, Scheduler wartet auf Web-Healthcheck, gemeinsames Speichern der HA-Zuordnungen, Vertragsanhänge (neue Tabelle, max. 5 MB). Einzelablesung aus HA-Konfigurationsseite vorerst entfernt; Sammelablesung bleibt. Vor Update pg_dump erstellen.
Offen: MQTT-Kosten/Verfügbarkeit, Speicherkennzahlen, Kostenprognosen, Chart.js, vollständiger historischer Import, Backup/Restore-Oberfläche, integrierte Erinnerungsplanung. Keine Live-Tests mit PostgreSQL, HA, MQTT oder ARM64.

## dev4
Lineare Jahreshochrechnung und monatliche SMTP-Erinnerung ergänzt. Offen bleiben saisonale/tarifbasierte Prognosen, MQTT-Erweiterung, Speicherkennzahlen, Chart.js, vollständiger Excel-Import und Backup/Restore. Keine Live-Tests.

## dev5
AC-Bilanz mit expliziter Freigabe, bedingte Nettoquoten, Netzbezug/Einspeisung in Bilanz, historische Tarifwertetabelle. Offen: Chart.js/Tarifdiagramme, MQTT-Kosten/Verfügbarkeit, vollständiger Excel-Import, Backup/Restore, differenzierte Prognosen. Keine Live-Tests.

## dev6
MQTT entfällt auf Wunsch. Lokale Arbeitspreisdiagramme ergänzt. Offen: vollständiger Excel-Import, Backup/Restore, differenzierte Prognosen, weitere Diagramme. Keine Live-Tests.

## dev9
Tarifeingabe in Cent oder Euro, Energiebezugsmenge auswählbar, Grundpreis monatlich oder jährlich. Bestehende Tarife unverändert; Speicherung weiterhin in Euro je Zählereinheit und Euro pro Monat (2 Dezimalstellen). Excel-Import: kurze OLD-Zeilen abgesichert. Keine Live-Tests.

## dev10
Saisonale Jahresprognose mit vollständigem Vorjahresprofil, sonst linearer Verbrauch; zukünftige hinterlegte Tarife tagesgenau. Keine Prognose bei Lücken seit Jahresbeginn oder fehlenden zukünftigen Tarifen. Gartenwasseranteil geschätzt. Keine Live-Tests.

## dev12
Grundpreis mit acht Nachkommastellen; bestehende Werte bleiben unverändert. Jahresgrundpreis aus Originaleingabe wird bei konsistentem gespeicherten Wert ohne Cent-Rundung zeitanteilig berechnet. Alte gerundete Tarife können durch erneutes Speichern aktualisiert werden. GitHub Actions führt vor Image-Build Tests und zweimalige PostgreSQL-Initialisierung aus. CI noch nicht ausgeführt; lokale PostgreSQL-/ARM64-Prüfung fehlt.

## dev13
Abwasser und Gesamtleistungspreis unterstützen Cent/Euro und Netto/Brutto; Leistungspreis monatlich oder jährlich. Kein automatischer kW-Multiplikator. Kapazitätsspalte auf acht Nachkommastellen erweitert. Rundungstest prüft Centgenauigkeit. PostgreSQL und Backup-Laufzeittests weiterhin offen.

## dev14
Leistungspreis pro kW oder Gesamtanschluss; Anschlussleistung je Tarif in input_prices gespeichert. Eigener Abwasser-MwSt.-Satz optional. Unabhängige Abwasser-Tarifhistorie noch offen. Keine Live-Tests.

## dev16
Dashboard: gemeinsame Bilanzberechnung, monatliche Kosten/Einnahmen und Sollabschläge, Prognose und Differenz, getrennte Wasserbeträge und Gartenwasserersparnis, monatliche PV-/Speicherkennzahlen. Finanz- und Energieansichten bleiben monatlich unabhängig vom Verbrauchsfilter. Keine neue Datenbankmigration. Eigenständige Abwassertarife und Meldefrist noch offen. 34 Tests erfolgreich, Backup-Modul lokal nicht importierbar (Flask fehlt); keine Live- oder Browserprüfung.

## v0.3.0-beta.1-dev17
- Einzelablesungsformular aus dem Dashboard entfernt; Ablesung weiterhin im eigenen Tab.

## v0.3.0-beta.1-dev18

Zähler hinzufügen in Zähler & Verträge verschoben; nach dem Anlegen Rückkehr zur Verwaltung.

## v0.3.0-beta.1-dev20
Energiebilanzgrafik unter Auswertungen; keine Schemaänderung.

## dev20
- Custom date ranges for consumption charts only; financial and energy charts retain calendar-year selection.
- Independent wastewater rate history with legacy fallback; new tables created by init-db. Old backups accept missing new tables.
- Optional scheduler environment GARDEN_REMINDER_DAYS=15,25 (November, SMTP required).
- Annual forecast progress bar, not a monthly forecast curve.
- PostgreSQL/ARM64/browser tests remain pending.

## dev21
- Gemeinsamer Datumsfilter für Verbrauch, Kosten und PV in Auswertungen; Kosten/PV monatlich.
- Monatliche Restkostenprognose für das aktuelle Kalenderjahr, bei lückenloser Bewertung ab Januar.
- PostgreSQL- und ARM64-QEMU-Smoke-Tests in CI ergänzt, lokal nicht ausgeführt.
- 44 lokale Unit-Tests, Syntaxprüfungen erfolgreich. Browserprüfung und native ARM64-Prüfung offen.
