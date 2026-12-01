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
