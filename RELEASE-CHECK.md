# MeterBalance v0.3.0-beta.1

Quellrelease auf Basis von RC31 mit Dockerfile, Compose-Dateien, CI, Tests und Betriebsdokumentation. Die Zielversion steht im Web-Footer, in beiden Compose-Dateien und im Workflow. Der Workflow ist für die Veröffentlichung eines Multiarch-Images nach erfolgreicher CI konfiguriert.

## Änderungen gegenüber RC31

- PostgreSQL-Modelle zentralisiert. Die Initialisierung führt Schema-Upgrades, Alttarife, Audit-Trigger und die Ersteinrichtung des Administrators in einer gesperrten Transaktion aus. JSON-Wiederherstellung setzt ID-Sequenzen transaktional zurück.
- Ablesung, Zählerverwaltung, Import/Export und Auswertungsrouten ausgegliedert. Einzel- und Sammelerfassung, Import und Berichte teilen Regeln für Zählerkontinuität und Energieeinheiten. Konkurrierende Ablesungen sperren den betroffenen Zähler.
- REST- und WebSocket-Endpunkte für Home Assistant gemeinsam validiert. Weiterleitungen werden abgelehnt. REST prüft das Antwortformat und verwendet bereinigte Verbindungsfehler.
- JavaScript aus Templates ausgelagert, CSS in statische Stylesheets verschoben und Template-Kopfbereich vereinheitlicht. Bestätigungsdialoge verwenden einen gemeinsamen Handler.
- Content Security Policy, Referrer-Policy, MIME- und Frame-Schutz ergänzt. HTML wird ohne Cache ausgeliefert. Formelähnliche CSV-Textfelder erhalten ein Apostroph. XLSX bewahrt den Originaltext als Textzelle. Flask, Requests und Cryptography aktualisiert.

## Prüfstand

| Prüfung | Ergebnis |
| --- | --- |
| Python | 124 Unit-Tests, Kompilierung und Prüfung auf undefinierte Namen erfolgreich |
| PostgreSQL | 15.20 und 16.2 auf x86-64 geprüft. Wiederholte Initialisierung sowie JSON-Sicherung und Wiederherstellung erfolgreich |
| Flask-Integration | Fünf zusätzliche Regressionstests für Migration, Anmeldung und CSRF, konkurrierende Ablesungen, HA-Messwerte mit simuliertem Sensor sowie CSV-/XLSX-Datenaustausch |
| Browser | Chromium 158 mit Playwright auf 1440 × 1000 und 390 × 844 geprüft. Anmeldung, Navigation, Rendering, Diagramm-/Tabellenansicht, Zählerauswahl und Browserfehler geprüft |
| RC31-Schnittstellen | Die Signaturen aller 43 Flask-Routen einschließlich statischer Dateien und das generierte PostgreSQL-DDL aller 19 Tabellen stimmen mit RC31 überein |
| Paketprüfung | pip-audit meldete für die frisch installierten Abhängigkeiten keine bekannten Schwachstellen. JavaScript- und Jinja-Syntax geprüft |
| ARM64 | Alle 31 Abhängigkeiten für Python 3.12 unter Linux AArch64 mit Binärpaketen aufgelöst. Die 23 Shared Objects sind AArch64-Binärdateien. Container-Smoke-Test unter QEMU im CI-Workflow vorgesehen. Laufzeit unter QEMU und native Abnahme stehen aus |
| Externe Systeme | HA-Livebetrieb, SMTP-Zustellung und GHCR-Veröffentlichung stehen aus |

## Funktionsabdeckung

Die folgende Zuordnung wurde aus den mit RC31 gelieferten Routen, Modulen und Dokumenten abgeleitet. Sie enthält 20 Funktionsbereiche. Eine separate Liste der ursprünglichen Vereinbarung war im Archiv nicht enthalten.

| Bereich | Erhaltener Zugang oder Prüfnachweis |
| --- | --- |
| 1. Anmeldung und Zwei-Faktor-Schutz | Login, Logout, Passwortänderung, TOTP und Wiederherstellungscodes |
| 2. Zählerstammdaten | Anlegen, Bearbeiten, Archivieren und Sortierung |
| 3. Manuelle Ablesung | Einzel- und Sammelerfassung mit gemeinsamer Plausibilitätsprüfung |
| 4. Historie und Zählerwechsel | Verlauf, Ausbau/Einbau und Ablesungskorrekturen |
| 5. Vertrags- und Tarifverwaltung | Zeiträume sowie Arbeits-, Grund-, Leistungs- und Abwasserpreise |
| 6. Abschlagshistorie | Zeitabhängige Abschläge und Sollbeträge in der Finanzansicht |
| 7. Verbrauchsauswertung | Zeitfilter, Vergleichsreihen, Diagramme, Tabellen und PNG |
| 8. Finanzen und Prognosen | Kosten, Erlöse, Abschläge und Restkostenprognose |
| 9. Versorgerabrechnungen | Erfassen, bearbeiten, löschen und vergleichen |
| 10. Wasser und Gartenwasser | Trinkwasser, Abwasser, Gartenabzug und Ersparnis |
| 11. PV, Speicher und Strombilanz | Messrollen, gemeinsame Messtage und AC-Bilanz |
| 12. Wärme und Klima | Temperaturverläufe, Heizgradtage und Wettervergleich |
| 13. HA-Livewerte und Zuordnung | Liveabfrage, Entitätstest, Einheitenprüfung und gespeicherte Zuordnung |
| 14. HA-Synchronisation | Einzel-, Sammel- und Scheduler-Ablesung mit Laufstatus |
| 15. HA-Historie | Vorschau, Zeitzonen/Einheiten und bestätigter Statistikimport |
| 16. Datei- und REST-Schnittstellen | XLSX-/CSV-Vorlage, -Import und -Export sowie Bearer-API |
| 17. Datenverwaltung und Qualität | Konvertierung, Löschvorschau und Plausibilitätsberichte |
| 18. Dokumente | Anhänge für Zähler und Verträge |
| 19. Sicherung und Änderungsprotokoll | JSON, Löschsicherungen, Audit-Anzeige und Export |
| 20. Zeitgesteuerte Erinnerungen | SMTP-Test, monatliche Ablesung und November-Termine |

## Installation und Abnahme

1. Vor dem Upgrade PostgreSQL-Dump, Stack-Konfiguration und den bestehenden SECRET_KEY sichern.
2. Quellstand inklusive .github/ übernehmen und den Tag v0.3.0-beta.1 verwenden. Der Workflow prüft PostgreSQL, Chromium und den ARM64-Container unter QEMU vor der Image-Veröffentlichung.
3. Web und Scheduler gemeinsam auf dieselbe Version umstellen. Den bestehenden Datenbankdienst samt Volume weiterverwenden.
4. Anmeldung, Auswertungen, HA-Ablesung und Sicherung mit den tatsächlichen Betriebsdaten kontrollieren. Für den nativen ARM64-Nachweis den Container auf dem Zielgerät starten und Healthcheck, Anmeldung und HA-Verbindung prüfen.
5. Rückwechsel mit dem zuvor eingesetzten Image und bei Bedarf dem passenden gesicherten Dump durchführen.

Die [README](README.md) beschreibt die vollständige Konfiguration. Historische RC-Notizen liegen unter [docs/archive](docs/archive).
