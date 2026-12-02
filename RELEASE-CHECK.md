# MeterBalance v0.3.0-beta.1-rc2

Funktionsstand auf Basis dev21. Keine neue Schemaänderung gegenüber dev21. Die Freigabe ist ein Release Candidate, kein Nachweis eines erfolgreichen Produktionsbetriebs.

## Installation
1. PostgreSQL-Dump und bisherige Stack-Konfiguration sichern; SECRET_KEY unverändert behalten (2FA).
2. Quellcode einschließlich verstecktem Ordner .github in GitHub übernehmen, Tag v0.3.0-beta.1-rc2 erstellen.
3. GitHub Actions abwarten. Tests, PostgreSQL-Initialisierung, Backup/Restore, Browserprüfungen und ARM64-QEMU-Smoke-Test müssen erfolgreich sein, bevor das Image veröffentlicht wird.
4. Screenshots aus dem Workflow-Artefakt browser-results kontrollieren. Web und Scheduler gemeinsam auf den neuen Tag umstellen. Datenbankcontainer und Volume unverändert lassen.
5. Healthcheck, Anmeldung, Zählerstände, HA-Ablesung, Auswertungen und Tarife prüfen. Bei Fehlern alten Tag wieder einsetzen; bei Bedarf gesicherten DB-Dump wiederherstellen.
6. Nach erfolgreicher Abnahme denselben Quellstand als v0.3.0-beta.1 taggen. Der Footer des Kandidaten trägt rc2; für die endgültige Version die Versionsangaben in Footer und Compose anpassen.

## ENV / externe Konfiguration
Keine neue Pflichtvariable. Bestehende Werte beibehalten. Optional im Scheduler: GARDEN_REMINDER_DAYS=15,25 (November), REMINDER_DAY=0 bis 28, HA_SYNC_TIME=00:05. Für Mail SMTP_HOST, SMTP_PORT (587), SMTP_FROM, SMTP_TO sowie ggf. SMTP_USER und SMTP_PASSWORD im Scheduler setzen; SMTP mit STARTTLS. Für Testmail auch im Webcontainer. Die Variable muss im environment-Block des Dienstes weitergereicht werden, nicht nur in Portainer definiert sein. Die mitgelieferte scheduler-compose.yml enthält dies nun. Bei bestätigten kompatiblen AC-Messpunkten ENERGY_AC_CONFIRMED=true im Webcontainer; ENERGY_SOLAR_ONLY=true nur bei ausschließlich solarer Ladung und Einspeisung. Kein MQTT und keine neuen HA-Entitäten erforderlich; bestehende Zuordnungen bleiben erhalten. Keine Änderung an DB_PASSWORD, DB_PASS, SECRET_KEY, ADMIN_PASSWORD, API_TOKEN, COOKIE_SECURE, HA_URL oder HA_TOKEN erforderlich.

## Grenzen und Prüfstatus
Lokal: 51 Unit-Tests, Python-, Jinja-, JavaScript- und YAML-Syntax geprüft. Flask und PostgreSQL-Treiber fehlen lokal; Installation aus Paketindex nicht möglich. Kein Docker oder PostgreSQL-Server vorhanden. CI-Browser-, PostgreSQL- und ARM64-Tests sind implementiert, aber nicht ausgeführt. Native ARM64-Abnahme und Sichtprüfung bleiben extern erforderlich. Kosten beruhen auf interpolierten Messintervallen; fehlende Tage sind keine Nullwerte. Prognosen nur bei geeigneter Datengrundlage. SMTP kann bei Abbruch zwischen Versand und Commit doppelt senden. JSON-Backup maximal 9 MiB, kein Ersatz für vollständigen pg_dump.

RC2: Neue Tabelle energy_settings wird beim Webstart per init-db angelegt. Keine neuen ENVs. Vor Update sichern; Web und Scheduler auf rc2 aktualisieren. HA-Test prüft die eingegebene Entität ohne Speicherung; Einzelabfrage verwendet gespeicherte Zuordnung. Messzeitpunkte sind weiterhin nur kalendertaggenau; bei Ablesungen zu unterschiedlichen Uhrzeiten sind Tagesbilanzen Näherungen.
