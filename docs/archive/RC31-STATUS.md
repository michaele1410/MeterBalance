# RC31 – Modultrennung

`extensions.py` bleibt der Registrierungs-Einstiegspunkt. Security-Modell und 2FA-Routen liegen in `security_routes.py`, Vertragsverwaltung und Ablesungskorrektur in `management_routes.py`, Bilanzberechnung in `balance_service.py`. Registrierungsreihenfolge und Flask-Endpunktnamen bleiben erhalten. Keine beabsichtigte Änderung an Datenbank, Berechnungen oder Oberfläche.

117 bestehende Unit-Tests und compileall erfolgreich. AST-Vergleich der ausgelagerten Klassen/Funktionen mit RC30 erfolgreich. Flask/PostgreSQL/Browser/ARM64-Laufzeit nicht geprüft (Flask-Abhängigkeiten fehlen lokal). Weitere Refactorings: app.py, Migrationen, CSS/JS, Integrationstests, Dokumentation.
