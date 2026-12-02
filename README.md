# MeterBalance

**Selbst gehostete Zählerverwaltung, Verbrauchsanalyse und Energiekostenübersicht für Privathaushalte.**

[![Docker Build](https://github.com/michaele1410/MeterBalance/actions/workflows/docker.yml/badge.svg)](https://github.com/michaele1410/MeterBalance/actions/workflows/docker.yml)
![Version](https://img.shields.io/badge/version-v0.3.0--beta.1--rc1-orange)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-blue)
![Docker](https://img.shields.io/badge/Docker-amd64%20%7C%20arm64-blue)

MeterBalance ersetzt die manuelle Verwaltung von Zählerständen in Tabellenkalkulationen durch eine zentrale Webanwendung. Strom, Wasser, Fernwärme, Photovoltaik und Batteriespeicher lassen sich gemeinsam auswerten. Historische Tarife, Abschläge und Zählerwechsel ermöglichen eine nachvollziehbare Kostenübersicht. Home Assistant kann Messwerte automatisch liefern, ist aber keine Voraussetzung für manuelle Ablesungen.

> **Status:** Release Candidate `v0.3.0-beta.1-rc1`. Die Anwendung befindet sich vor der endgültigen Beta-Freigabe. Die vorgesehenen PostgreSQL-, Browser- und ARM64-Integrationstests müssen noch erfolgreich ausgeführt und der Betrieb auf dem Zielsystem abgenommen werden. Siehe [RELEASE-CHECK.md](RELEASE-CHECK.md).

## Inhaltsverzeichnis

- [Funktionen](#funktionen)
- [Installation](#installation)
- [Konfiguration](#konfiguration)
- [Erste Schritte](#erste-schritte)
- [Home Assistant](#home-assistant)
- [Auswertungen und Berechnungen](#auswertungen-und-berechnungen)
- [E-Mail-Erinnerungen](#e-mail-erinnerungen)
- [Import und Export](#import-und-export)
- [Datensicherung](#datensicherung)
- [REST-API](#rest-api)
- [Updates](#updates)
- [Sicherheit](#sicherheit)
- [Fehlerbehebung](#fehlerbehebung)
- [Entwicklung und Tests](#entwicklung-und-tests)
- [Lizenz](#lizenz)

## Funktionen

| Bereich | Funktionen |
| --- | --- |
| Dashboard | Aktuelle Zählerstände, letzte Ablesung, Verbrauchsdifferenzen |
| Ablesung | Manuelle Einzel- und Sammelerfassung, historische Werte, Korrekturen |
| Zähler & Verträge | Stammdaten, Archivierung, Zählerwechsel, Verträge, Tarif- und Abschlagshistorie |
| Auswertungen | Responsive Diagramme, Vorjahresvergleich, Zeitfilter, Monats-, Quartals- und Jahresansichten, PNG-Export der Verbrauchsdiagramme |
| Finanzen | Arbeits-, Grund- und Leistungspreise, Kosten, Einspeiseerlöse, Sollabschläge und Jahresprognosen |
| Wasser | Separate Abwassergebühren, Gartenwasserabzug und berechnete Ersparnis |
| PV & Speicher | Erzeugung, Netzbezug, Einspeisung, Batterieladung und -entladung, bedingte Energiebilanz |
| Home Assistant | REST-Abfrage, Entitätszuordnung, Einheitenumrechnung, automatische Ablesung |
| System | JSON-Sicherung und Wiederherstellung, Anhänge, SMTP-Test, Erinnerungen |
| Sicherheit | Einzelner Administrator, Passwortschutz, optionale TOTP-Zwei-Faktor-Authentifizierung |
| Daten | Excel-Import für unterstützte Vorlagen, CSV- und XLSX-Export |

Die Oberfläche ist deutschsprachig, für Desktop und Smartphone ausgelegt und unterstützt den systemabhängigen Dark Mode. Diagramme werden lokal ohne externen JavaScript-CDN dargestellt. MQTT, Cloud-Konto, Mehrbenutzerverwaltung und PDF-Berichte sind nicht Bestandteil des Projekts.

## Installation

### Voraussetzungen

- Docker Engine mit Docker Compose oder Portainer (Docker-Standalone-Stack).
- Zugriff auf GitHub Container Registry (GHCR) oder lokal gebautes Image.
- Persistenter Speicher für PostgreSQL 15.
- HTTPS über einen Reverse Proxy für den regulären Betrieb.
- Optional: Home Assistant und SMTP-Server.

Der Workflow ist für `linux/amd64` und `linux/arm64` konfiguriert. Native ARM64-Abnahme steht für diesen Release Candidate noch aus.

### Portainer

1. In Portainer **Stacks → Add stack** öffnen.
2. Inhalt von [portainer-stack.yml](portainer-stack.yml) übernehmen.
3. Die Pflichtvariablen aus dem folgenden Abschnitt unter Environment variables setzen.
4. Für automatische Ablesungen und Erinnerungen den Dienst aus [scheduler-compose.yml](scheduler-compose.yml) unter dem bestehenden `services:`-Block ergänzen (keinen zweiten `services:`-Block anlegen).
5. Stack bereitstellen. Bei einem privaten GHCR-Paket zuvor Registry-Zugang konfigurieren.
6. Weboberfläche über `http://SERVER-IP:2128` bzw. die konfigurierte HTTPS-Adresse öffnen.

Bei lokalem HTTP-Test muss `COOKIE_SECURE=false` gesetzt sein. Für regulären HTTPS-Betrieb den Standard `true` beibehalten.

### Docker Compose

```bash
git clone https://github.com/michaele1410/MeterBalance.git
cd MeterBalance
```

Eine lokale `.env` erstellen (nicht committen):

```dotenv
DB_PASSWORD=HIER_EIGENES_DATENBANKPASSWORT
SECRET_KEY=HIER_EIGENER_ZUFAELLIGER_SCHLUESSEL
ADMIN_PASSWORD=HIER_EIGENES_ADMINPASSWORT
API_TOKEN=HIER_EIGENER_API_TOKEN
COOKIE_SECURE=true
```

Für einen zufälligen Schlüssel beispielsweise `openssl rand -hex 32` ausführen; für jedes Geheimnis einen eigenen Wert erzeugen. Das Adminpasswort muss mindestens 12 Zeichen lang sein.

```bash
# Nur Webanwendung und Datenbank
docker compose -f portainer-stack.yml up -d

# Alternativ zusätzlich den Scheduler starten
docker compose -f portainer-stack.yml -f scheduler-compose.yml up -d
```

Die Beispiele setzen voraus, dass das im Stack referenzierte RC1-Image erfolgreich veröffentlicht wurde. Falls es noch nicht verfügbar ist, zunächst den GitHub-Workflow ausführen oder das Image lokal bauen.

### Architektur

```mermaid
flowchart LR
    Browser -->|HTTPS via Reverse Proxy| Web[Flask / Gunicorn]
    Web --> DB[(PostgreSQL 15)]
    Scheduler --> DB
    Web -->|REST| HA[Home Assistant]
    Scheduler -->|REST| HA
    Scheduler -->|STARTTLS| SMTP[SMTP-Server]
    Web -->|Testmail| SMTP
```

Der Webcontainer lauscht intern auf Port 5000; der Stack veröffentlicht Port 2128. Die Datenbank wird nicht auf einen Host-Port veröffentlicht. Der optionale Scheduler ist ein separater Prozess ohne Web-Port.

## Konfiguration

### Pflichtvariablen und Datenbank

| Variable | Standard / Beispiel | Bedeutung |
| --- | --- | --- |
| `DB_PASSWORD` | eigener Wert | Stack-Variable für PostgreSQL; wird als `DB_PASS` an die Anwendung weitergegeben |
| `SECRET_KEY` | eigener Zufallswert | Flask-Sitzungen und Verschlüsselung der TOTP-Geheimnisse; dauerhaft beibehalten |
| `ADMIN_PASSWORD` | eigener Wert, mindestens 12 Zeichen | Passwort bei erstmaliger Initialisierung |
| `API_TOKEN` | eigener Zufallswert | Bearer-Token für die optionale REST-API; ohne Token ist der API-Zugriff deaktiviert |
| `DB_HOST` | `meterbalance-db` | Datenbankhost im Anwendungscontainer |
| `DB_USER` | `meterbalance` | Datenbankbenutzer |
| `DB_NAME` | `meterbalance` | Datenbankname |
| `DB_PASS` | `${DB_PASSWORD}` | Datenbankpasswort im Anwendungscontainer |
| `DATABASE_URL` | nicht gesetzt | Alternative vollständige SQLAlchemy-Verbindungs-URL; hat Vorrang |
| `ADMIN_USER` | `admin` | Benutzername bei erstmaliger Initialisierung; bei Bedarf explizit durchreichen |
| `COOKIE_SECURE` | `true` | Sichere Sitzungscookies; `false` nur für vertrauenswürdige lokale HTTP-Tests |
| `TZ` | `Europe/Berlin` | Zeitzone, insbesondere für den Scheduler |

`ADMIN_PASSWORD` und `ADMIN_USER` ändern einen bereits angelegten Benutzer nicht automatisch. Der Standardstack reicht `ADMIN_USER` und `DATABASE_URL` nicht durch; bei Bedarf im jeweiligen Dienst ergänzen.

### Optionale Variablen

| Variable | Standard | Dienst / Bedeutung |
| --- | --- | --- |
| `HA_URL` | leer | Web + Scheduler; Basis-URL von Home Assistant |
| `HA_TOKEN` | leer | Web + Scheduler; langlebiges HA-Zugriffstoken |
| `HA_SYNC_TIME` | `00:05` | Scheduler; tägliche lokale Ablesezeit |
| `REMINDER_DAY` | `0` | Scheduler; monatlicher Erinnerungstag 1–28, 0 deaktiviert |
| `GARDEN_REMINDER_DAYS` | leer | Scheduler; November-Tage, z. B. `15,25` |
| `SMTP_HOST` | leer | SMTP-Server |
| `SMTP_PORT` | `587` | SMTP-Port für STARTTLS |
| `SMTP_USER` | leer | Optionaler SMTP-Benutzer |
| `SMTP_PASSWORD` | leer | SMTP-Passwort bei Authentifizierung |
| `SMTP_FROM` | leer | Absenderadresse |
| `SMTP_TO` | leer | Empfängeradresse |
| `ENERGY_AC_CONFIRMED` | `false` | Web; kompatible AC-Messpunkte bestätigt |
| `ENERGY_SOLAR_ONLY` | `false` | Web; ausschließlich solare Ladung und Einspeisung bestätigt |

SMTP-Variablen im Scheduler für Erinnerungen und im Webcontainer für Testmails setzen. Variablen müssen im `environment:`-Block des jeweiligen Dienstes tatsächlich weitergegeben werden; allein das Anlegen in Portainer genügt nicht.

## Erste Schritte

1. Mit `admin` und dem initialen Adminpasswort anmelden.
2. Unter **Zähler & Verträge** die benötigten Zähler mit Name, Einheit und Nummer anlegen.
3. Unter **Home Assistant** die passenden Rollen und gegebenenfalls Entitäten zuordnen.
4. Verträge, Gültigkeitszeiträume, Tarife und Abschläge erfassen.
5. Unter **Ablesung** die ersten Werte erfassen oder HA-Ablesung auslösen.
6. Unter **Auswertungen** Zeitraum und Zähler auswählen.
7. Unter **Sicherheit** optional TOTP aktivieren und unter **System** eine Datensicherung erstellen.

### Zählerrollen

| Rolle | Typische Einheit |
| --- | --- |
| Strombezug | kWh |
| Stromeinspeisung | kWh |
| PV-Erzeugung | kWh |
| Balkonkraftwerk | kWh |
| Batterie geladen | kWh |
| Batterie entladen | kWh |
| Wasser | m³ |
| Wasser außen | m³ |
| Fernwärme | kWh oder MWh |
| Außentemperatur | °C |
| Sonstiger Zähler | passend zum Messgerät |

Für kumulative Zähler werden absolute Stände erfasst, nicht der Verbrauch seit der letzten Ablesung. Temperatur ist ein Messwert, kein kumulativer Verbrauchszähler. Bei einem Zählerwechsel neue Nummer und Wechselkennzeichnung erfassen; ein nicht belegbarer Verbrauch über die Wechselgrenze wird nicht geschätzt.

## Home Assistant

1. In Home Assistant im Benutzerprofil ein langlebiges Zugriffstoken erstellen.
2. `HA_URL` (z. B. `http://homeassistant:8123`, sofern erreichbar) und `HA_TOKEN` in MeterBalance konfigurieren.
3. Webcontainer und gegebenenfalls Scheduler neu bereitstellen.
4. Unter **Home Assistant** die Entitäten laden, Zählerrollen und passende Sensoren auswählen und die automatische Ablesung je Zähler aktivieren.
5. Vorschau und erste Ablesung kontrollieren.

MeterBalance liest die Zustände über `/api/states`. Für Verbrauchszähler kumulative Energie- bzw. Volumensensoren verwenden, keine momentanen Leistungswerte in Watt. Wh, kWh und MWh werden bei kompatiblen Energieeinheiten umgerechnet. Nicht numerische oder inkompatible Werte werden abgewiesen. Bereits vorhandene Tagesablesungen werden beim regulären automatischen Lauf übersprungen.

Manueller CLI-Lauf:

```bash
docker exec meterbalance-web flask --app app ha-sync
```

Der Scheduler prüft ungefähr minütlich, ob die tägliche Ausführung fällig ist. Ein PostgreSQL-Advisory-Lock schützt vor parallelen Scheduler-Läufen. Nur einen Scheduler-Dienst betreiben. Keine zusätzlichen HA-Automationen oder MQTT-Broker erforderlich; MeterBalance schreibt keine Messwerte nach Home Assistant zurück.

## Auswertungen und Berechnungen

### Verbrauch und Kosten

Die Auswertungen unterstützen Kalenderjahre, aktuelle und letzte Monate, die letzten 365 Tage und benutzerdefinierte Zeiträume. Kosten- und PV-Diagramme verwenden Monatsintervalle. Verbrauch zwischen zwei gültigen Ablesungen wird gleichmäßig auf die dazwischenliegenden Tage verteilt. Das ist eine Interpolation, keine tatsächliche tägliche Messung. Fehlende Messintervalle sind keine Nullwerte.

Tarife werden historisch mit Gültigkeitsdatum hinterlegt. Arbeits- und Fixpreise können in Cent oder Euro, netto oder brutto und mit passenden Energiebezugsgrößen bzw. Zeiträumen erfasst werden. Nur Nettopreise erhalten den angegebenen Steueraufschlag. Bei Fernwärme kann der Leistungspreis für den gesamten Anschluss oder pro vertraglichem kW erfasst werden.

Abschläge sind hinterlegte Sollzahlungen, kein Bankabgleich. Einspeiseerlöse werden anhand des individuell erfassten Tarifs berechnet; MeterBalance ermittelt keine gesetzlichen EEG-Sätze automatisch. Jahresprognosen verwenden geeignete historische Profile oder lineare Hochrechnung und bekannte Tarife. Die monatliche Prognose ist auf das laufende Kalenderjahr und geeignete Mess- und Tarifabdeckung beschränkt.

### Wasser und Abwasser

Den Hauptwasserzähler als Rolle **Wasser**, den Gartenunterzähler als **Wasser außen** konfigurieren. Der Unterzähler erhält keinen zusätzlichen Trinkwassertarif. Abwassergebühren können unabhängig vom Trinkwassertarif historisch erfasst werden. Bestehende Abwasserpreise im Trinkwassertarif dienen als Rückfallwerte.

Die berechnete Abwassermenge berücksichtigt den Gartenwasserabzug. Die tatsächliche Anerkennung und Meldefrist richten sich nach dem örtlichen Gebührenbescheid; die Anwendung ersetzt keine behördliche Abrechnung.

### PV und Batteriespeicher

Nur kompatible, überschneidungsfreie AC-Messpunkte mit gemeinsamer Bilanzgrenze erlauben die Berechnung des Hausverbrauchs:

```text
Hausverbrauch = PV + Balkonkraftwerk + Netzbezug - Einspeisung
                - Batterieladung + Batterieentladung
```

Die Auswertung verwendet gemeinsame Messtage. `ENERGY_AC_CONFIRMED=true` erst setzen, wenn diese Voraussetzungen tatsächlich erfüllt sind. `ENERGY_SOLAR_ONLY=true` zusätzlich nur setzen, wenn Speicherladung und Einspeisung ausschließlich solar erfolgen. Autarkie und Netto-Eigenverbrauch sind Intervallschätzungen; Speicherverluste und Ladezustandsänderungen werden nicht separat ermittelt. Es werden keine direkten PV-zu-Batterie-Flüsse oder Live-Leistungen aus kumulativen Ständen abgeleitet. PV und Balkonkraftwerk nicht doppelt zählen; Einspeisevergütung nur dem tatsächlich vergüteten Netzeinspeisezähler zuordnen.

## E-Mail-Erinnerungen

Für SMTP STARTTLS konfigurieren und unter **System → SMTP** eine Testmail versenden. Beispiel für zusätzliche Stack-Variablen:

```dotenv
SMTP_HOST=smtp.example.org
SMTP_PORT=587
SMTP_USER=benutzer@example.org
SMTP_PASSWORD=EIGENES_SMTP_PASSWORT
SMTP_FROM=benutzer@example.org
SMTP_TO=empfaenger@example.org
REMINDER_DAY=1
GARDEN_REMINDER_DAYS=15,25
```

Der Scheduler versendet monatliche Erinnerungen sowie optional Erinnerungen an den konfigurierten November-Tagen. Die Versandhistorie liegt in PostgreSQL. Bei einem Prozessabbruch zwischen Mailversand und Datenbank-Commit kann eine Nachricht doppelt versendet werden. Die November-Termine sind keine automatische Prüfung kommunaler Fristen.

## Import und Export

- **Import:** Excel-Dateien im projektspezifischen Layout mit Arbeitsblättern `2026` und/oder `OLD`. Kein universeller Excel-Importer. Vorschau, Zählernummern, Einheiten und Wechsel vor Bestätigung prüfen. Historische Nummern können Platzhalter sein; aggregierte Jahresübersichten werden nicht importiert.
- **CSV / Excel:** Export der Ablesungen für eigene Analysen. Kein vollständiger Datenbankexport.
- **PNG:** Export unterstützter Verbrauchsdiagramme.
- **Anhänge:** Unter System Dateien zu Zählern und Verträgen hochladen (maximal 5 MiB je Datei).

## Datensicherung

### Anwendungsdaten (JSON)

Unter **System → Datensicherung und Wiederherstellung** kann eine JSON-Sicherung bis 9 MiB erstellt werden. Sie enthält Anwendungsdaten, ersetzt jedoch keine vollständige PostgreSQL-Sicherung. Benutzeranmeldung, TOTP und externe Konfiguration werden dadurch nicht wiederhergestellt.

Vor einer Wiederherstellung den Scheduler stoppen, parallele Änderungen vermeiden und eine aktuelle Sicherung erstellen. Die Wiederherstellung ersetzt die vorhandenen Anwendungsdaten; sie ist kein zusammenführender Import.

### Vollständiger PostgreSQL-Dump

```bash
docker exec meterbalance-db pg_dump -U meterbalance -d meterbalance -Fc > meterbalance.dump
```

Die Datei sicher und getrennt vom Server aufbewahren. Zusätzlich Stack-Konfiguration und Geheimnisse, insbesondere `SECRET_KEY`, geschützt sichern. Für eine vollständige Wiederherstellung den Dump zunächst in einer separaten Testdatenbank prüfen. Web und Scheduler vor einem produktiven Restore stoppen. Niemals das Datenbankvolume ungesichert löschen.

## REST-API

Lesender Endpunkt für aktuelle Stände aktiver Zähler:

```bash
curl -H "Authorization: Bearer $API_TOKEN" \
  https://meterbalance.example.org/api/v1/meters
```

Beispielantwort (fiktive Daten):

```json
[
  {"id": 1, "name": "Strombezug", "unit": "kWh", "value": "1234.500000", "date": "2026-01-01"}
]
```

`value` ist eine Dezimalzahl als Zeichenkette; bei fehlender Ablesung sind Wert und Datum `null`. Fehlender oder falscher Token führt zu HTTP 401. Die API ist nicht für schreibende Ablesungen vorgesehen.

`GET /healthz` dient der Container-Gesundheitsprüfung einschließlich Datenbankzugriff.

## Updates

1. PostgreSQL-Dump und Stack-Konfiguration sichern.
2. Gewünschten Quellstand inklusive `.github/` ins Repository übernehmen.
3. Versionstag erstellen oder Workflow **Docker** manuell mit der gewünschten Version starten.
4. Erfolgreiche Tests und Veröffentlichung in GHCR abwarten; Browser-Artefakt `browser-results` prüfen.
5. Image-Tag in Web- und Scheduler-Dienst gemeinsam ändern und Stack aktualisieren.
6. Anmeldung, Zählerstände, Tarife, HA-Ablesung, Auswertungen und Sicherung kontrollieren.

Aktueller Kandidat:

```yaml
image: ghcr.io/michaele1410/meterbalance:v0.3.0-beta.1-rc1
```

Gegenüber dev21 sind keine neuen Pflichtvariablen oder Schemaänderungen vorgesehen. Die Initialisierung legt fehlende Tabellen an und führt die vorhandenen Tarifmigrationen aus. Das bestehende Datenbankvolume, den Stack-Namen und `SECRET_KEY` beibehalten. Bei einem Rückwechsel beachten, dass ältere Versionen möglicherweise nicht mit neueren Datenbankschemata kompatibel sind; bei Bedarf den passenden gesicherten Dump wiederherstellen.

## Sicherheit

MeterBalance ist für einen einzelnen privaten Haushalt und einen Administrator konzipiert. Passwörter werden gehasht, Formulare verwenden CSRF-Schutz, Sitzungen HttpOnly- und SameSite-Cookies. Optionale TOTP-Authentifizierung schützt die Anmeldung zusätzlich. Kein öffentlich erreichbares Deployment ohne geeignete Schutzmaßnahmen; ein anwendungsseitiges Login-Rate-Limit ist nicht implementiert.

HTTPS, Netzwerkzugriffsbeschränkung bzw. VPN und gegebenenfalls Rate-Limiting am Reverse Proxy verwenden. Keine Zugangsdaten, `.env`, Datenbankdumps, privaten Excel-Dateien oder HA-Tokens ins Repository einchecken. Sicherungen können persönliche Daten enthalten.

## Fehlerbehebung

| Problem | Prüfung |
| --- | --- |
| Anmeldung funktioniert über HTTP nicht | `COOKIE_SECURE` prüfen; für lokalen Test `false`, für HTTPS `true` |
| Image kann nicht geladen werden | GitHub Actions, exakten Tag und GHCR-Berechtigungen prüfen |
| Webcontainer startet nicht | Datenbank-Healthcheck, `DB_PASS`, `SECRET_KEY` und Logs prüfen |
| HA-Entitäten fehlen | Erreichbarkeit, Basis-URL und Token aus dem Container prüfen |
| Automatische Ablesung fehlt | Scheduler, Uhrzeit, Zeitzone und automatische Zuordnung prüfen |
| Ablesung übersprungen | Prüfen, ob für den Tag bereits ein Wert existiert |
| Energiebilanz unvollständig | Rollen, Einheiten, gemeinsame Messtage und bestätigte Messgrenzen prüfen |
| Prognose fehlt | Messlücken, Zeitraum und gültige zukünftige Tarife prüfen |
| E-Mail fehlt | SMTP-Konfiguration, STARTTLS, Empfänger und Scheduler-Logs prüfen |

```bash
docker logs --tail 100 meterbalance-web
docker logs --tail 100 meterbalance-db
docker compose -f portainer-stack.yml -f scheduler-compose.yml logs --tail 100 meterbalance-scheduler
curl -f http://localhost:2128/healthz
```

## Entwicklung und Tests

Technik: Python 3.12, Flask, SQLAlchemy, PostgreSQL, Gunicorn, Jinja, lokales JavaScript/CSS, openpyxl und pyotp.

| Datei / Verzeichnis | Aufgabe |
| --- | --- |
| `app.py` | Anwendung, Datenmodelle, Ablesungen, Import/Export und API |
| `extensions.py`, `tariffs.py`, `price_units.py` | Verträge, Tarife und Kostenberechnung |
| `energy.py`, `dashboard.py`, `ranges.py`, `forecasting.py` | Energie- und Verbrauchsauswertungen, Zeiträume und Prognosen |
| `integration.py`, `scheduler.py` | Home Assistant und zeitgesteuerte Ausführung |
| `extras.py`, `backup.py` | Anhänge, SMTP, Sicherung und Wiederherstellung |
| `historical.py` | Import historischer Excel-Daten |
| `templates/`, `static/` | Weboberfläche und Diagramme |
| `tests/`, `scripts/` | Unit-, Integrations- und Browserprüfungen |
| `.github/workflows/docker.yml` | CI und Multiarch-Image-Veröffentlichung |

Lokale Entwicklung mit separater PostgreSQL-Testdatenbank:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL='postgresql+psycopg://meterbalance:TESTPASSWORT@localhost:5432/meterbalance'
export SECRET_KEY="$(openssl rand -hex 32)"
export ADMIN_PASSWORD='EIGENES_TESTPASSWORT'
export COOKIE_SECURE=false
python -m unittest discover -s tests
flask --app app init-db
flask --app app run
```

Nur für lokale Entwicklung; produktiv Gunicorn und HTTPS einsetzen. Alternativ lokal ein Image bauen:

```bash
docker build -t ghcr.io/michaele1410/meterbalance:v0.3.0-beta.1-rc1 .
```

### CI/CD und Prüfstatus

Der Workflow wird durch Tags `v*` oder manuell ausgelöst. Er sieht Unit-Tests, wiederholte PostgreSQL-Initialisierung, Smoke-Tests, Chromium-Browserprüfungen mit Playwright und ARM64-Smoke-Tests unter QEMU vor. Erst danach wird das Multiarch-Image mit dem GitHub-Token in GHCR veröffentlicht.

Für RC1 dokumentiert [RELEASE-CHECK.md](RELEASE-CHECK.md) 45 erfolgreiche lokale Unit-Tests und Syntaxprüfungen. Die tatsächlichen CI-Läufe, visuelle Abnahme und native ARM64-Prüfung sind noch nicht bestätigt. Ein QEMU-Test ersetzt keine native Abnahme.

Fehlerberichte bitte über [GitHub Issues](https://github.com/michaele1410/MeterBalance/issues) mit Version, Architektur, reproduzierbaren Schritten und bereinigten Logs melden. Keine Geheimnisse oder privaten Messdaten veröffentlichen.

## Lizenz

Im vorliegenden Quellstand ist keine Lizenzdatei enthalten. Eine ausdrückliche Lizenzierung muss durch den Repository-Inhaber erfolgen. Bis dahin wird keine Open-Source-Lizenz zugesichert.
Jahreshochrechnung in Bilanz & Kosten: lineare Hochrechnung aus mindestens 30 bewerteten Tagen des laufenden Jahres, keine saisonale oder tarifbasierte Zukunftsprognose.

Der Workflow ist für `linux/amd64` und `linux/arm64` konfiguriert. Native ARM64-Abnahme steht für diesen Release Candidate noch aus.

### Portainer

1. In Portainer **Stacks → Add stack** öffnen.
2. Inhalt von [portainer-stack.yml](portainer-stack.yml) übernehmen.
3. Die Pflichtvariablen aus dem folgenden Abschnitt unter Environment variables setzen.
4. Für automatische Ablesungen und Erinnerungen den Dienst aus [scheduler-compose.yml](scheduler-compose.yml) unter dem bestehenden `services:`-Block ergänzen (keinen zweiten `services:`-Block anlegen).
5. Stack bereitstellen. Bei einem privaten GHCR-Paket zuvor Registry-Zugang konfigurieren.
6. Weboberfläche über `http://SERVER-IP:2128` bzw. die konfigurierte HTTPS-Adresse öffnen.

Bei lokalem HTTP-Test muss `COOKIE_SECURE=false` gesetzt sein. Für regulären HTTPS-Betrieb den Standard `true` beibehalten.

### Docker Compose

```bash
git clone https://github.com/michaele1410/MeterBalance.git
cd MeterBalance
```

Eine lokale `.env` erstellen (nicht committen):

```dotenv
DB_PASSWORD=HIER_EIGENES_DATENBANKPASSWORT
SECRET_KEY=HIER_EIGENER_ZUFAELLIGER_SCHLUESSEL
ADMIN_PASSWORD=HIER_EIGENES_ADMINPASSWORT
API_TOKEN=HIER_EIGENER_API_TOKEN
COOKIE_SECURE=true
```

Für einen zufälligen Schlüssel beispielsweise `openssl rand -hex 32` ausführen; für jedes Geheimnis einen eigenen Wert erzeugen. Das Adminpasswort muss mindestens 12 Zeichen lang sein.

```bash
# Nur Webanwendung und Datenbank
docker compose -f portainer-stack.yml up -d

# Alternativ zusätzlich den Scheduler starten
docker compose -f portainer-stack.yml -f scheduler-compose.yml up -d
```

Die Beispiele setzen voraus, dass das im Stack referenzierte RC1-Image erfolgreich veröffentlicht wurde. Falls es noch nicht verfügbar ist, zunächst den GitHub-Workflow ausführen oder das Image lokal bauen.

### Architektur

```mermaid
flowchart LR
    Browser -->|HTTPS via Reverse Proxy| Web[Flask / Gunicorn]
    Web --> DB[(PostgreSQL 15)]
    Scheduler --> DB
    Web -->|REST| HA[Home Assistant]
    Scheduler -->|REST| HA
    Scheduler -->|STARTTLS| SMTP[SMTP-Server]
    Web -->|Testmail| SMTP
```

Der Webcontainer lauscht intern auf Port 5000; der Stack veröffentlicht Port 2128. Die Datenbank wird nicht auf einen Host-Port veröffentlicht. Der optionale Scheduler ist ein separater Prozess ohne Web-Port.

## Konfiguration

### Pflichtvariablen und Datenbank

| Variable | Standard / Beispiel | Bedeutung |
| --- | --- | --- |
| `DB_PASSWORD` | eigener Wert | Stack-Variable für PostgreSQL; wird als `DB_PASS` an die Anwendung weitergegeben |
| `SECRET_KEY` | eigener Zufallswert | Flask-Sitzungen und Verschlüsselung der TOTP-Geheimnisse; dauerhaft beibehalten |
| `ADMIN_PASSWORD` | eigener Wert, mindestens 12 Zeichen | Passwort bei erstmaliger Initialisierung |
| `API_TOKEN` | eigener Zufallswert | Bearer-Token für die optionale REST-API; ohne Token ist der API-Zugriff deaktiviert |
| `DB_HOST` | `meterbalance-db` | Datenbankhost im Anwendungscontainer |
| `DB_USER` | `meterbalance` | Datenbankbenutzer |
| `DB_NAME` | `meterbalance` | Datenbankname |
| `DB_PASS` | `${DB_PASSWORD}` | Datenbankpasswort im Anwendungscontainer |
| `DATABASE_URL` | nicht gesetzt | Alternative vollständige SQLAlchemy-Verbindungs-URL; hat Vorrang |
| `ADMIN_USER` | `admin` | Benutzername bei erstmaliger Initialisierung; bei Bedarf explizit durchreichen |
| `COOKIE_SECURE` | `true` | Sichere Sitzungscookies; `false` nur für vertrauenswürdige lokale HTTP-Tests |
| `TZ` | `Europe/Berlin` | Zeitzone, insbesondere für den Scheduler |

`ADMIN_PASSWORD` und `ADMIN_USER` ändern einen bereits angelegten Benutzer nicht automatisch. Der Standardstack reicht `ADMIN_USER` und `DATABASE_URL` nicht durch; bei Bedarf im jeweiligen Dienst ergänzen.

### Optionale Variablen

| Variable | Standard | Dienst / Bedeutung |
| --- | --- | --- |
| `HA_URL` | leer | Web + Scheduler; Basis-URL von Home Assistant |
| `HA_TOKEN` | leer | Web + Scheduler; langlebiges HA-Zugriffstoken |
| `HA_SYNC_TIME` | `00:05` | Scheduler; tägliche lokale Ablesezeit |
| `REMINDER_DAY` | `0` | Scheduler; monatlicher Erinnerungstag 1–28, 0 deaktiviert |
| `GARDEN_REMINDER_DAYS` | leer | Scheduler; November-Tage, z. B. `15,25` |
| `SMTP_HOST` | leer | SMTP-Server |
| `SMTP_PORT` | `587` | SMTP-Port für STARTTLS |
| `SMTP_USER` | leer | Optionaler SMTP-Benutzer |
| `SMTP_PASSWORD` | leer | SMTP-Passwort bei Authentifizierung |
| `SMTP_FROM` | leer | Absenderadresse |
| `SMTP_TO` | leer | Empfängeradresse |
| `ENERGY_AC_CONFIRMED` | `false` | Web; kompatible AC-Messpunkte bestätigt |
| `ENERGY_SOLAR_ONLY` | `false` | Web; ausschließlich solare Ladung und Einspeisung bestätigt |

SMTP-Variablen im Scheduler für Erinnerungen und im Webcontainer für Testmails setzen. Variablen müssen im `environment:`-Block des jeweiligen Dienstes tatsächlich weitergegeben werden; allein das Anlegen in Portainer genügt nicht.

## Erste Schritte

1. Mit `admin` und dem initialen Adminpasswort anmelden.
2. Unter **Zähler & Verträge** die benötigten Zähler mit Name, Einheit und Nummer anlegen.
3. Unter **Home Assistant** die passenden Rollen und gegebenenfalls Entitäten zuordnen.
4. Verträge, Gültigkeitszeiträume, Tarife und Abschläge erfassen.
5. Unter **Ablesung** die ersten Werte erfassen oder HA-Ablesung auslösen.
6. Unter **Auswertungen** Zeitraum und Zähler auswählen.
7. Unter **Sicherheit** optional TOTP aktivieren und unter **System** eine Datensicherung erstellen.

### Zählerrollen

| Rolle | Typische Einheit |
| --- | --- |
| Strombezug | kWh |
| Stromeinspeisung | kWh |
| PV-Erzeugung | kWh |
| Balkonkraftwerk | kWh |
| Batterie geladen | kWh |
| Batterie entladen | kWh |
| Wasser | m³ |
| Wasser außen | m³ |
| Fernwärme | kWh oder MWh |
| Außentemperatur | °C |
| Sonstiger Zähler | passend zum Messgerät |

Für kumulative Zähler werden absolute Stände erfasst, nicht der Verbrauch seit der letzten Ablesung. Temperatur ist ein Messwert, kein kumulativer Verbrauchszähler. Bei einem Zählerwechsel neue Nummer und Wechselkennzeichnung erfassen; ein nicht belegbarer Verbrauch über die Wechselgrenze wird nicht geschätzt.

## Home Assistant

1. In Home Assistant im Benutzerprofil ein langlebiges Zugriffstoken erstellen.
2. `HA_URL` (z. B. `http://homeassistant:8123`, sofern erreichbar) und `HA_TOKEN` in MeterBalance konfigurieren.
3. Webcontainer und gegebenenfalls Scheduler neu bereitstellen.
4. Unter **Home Assistant** die Entitäten laden, Zählerrollen und passende Sensoren auswählen und die automatische Ablesung je Zähler aktivieren.
5. Vorschau und erste Ablesung kontrollieren.

MeterBalance liest die Zustände über `/api/states`. Für Verbrauchszähler kumulative Energie- bzw. Volumensensoren verwenden, keine momentanen Leistungswerte in Watt. Wh, kWh und MWh werden bei kompatiblen Energieeinheiten umgerechnet. Nicht numerische oder inkompatible Werte werden abgewiesen. Bereits vorhandene Tagesablesungen werden beim regulären automatischen Lauf übersprungen.

Manueller CLI-Lauf:

```bash
docker exec meterbalance-web flask --app app ha-sync
```

Der Scheduler prüft ungefähr minütlich, ob die tägliche Ausführung fällig ist. Ein PostgreSQL-Advisory-Lock schützt vor parallelen Scheduler-Läufen. Nur einen Scheduler-Dienst betreiben. Keine zusätzlichen HA-Automationen oder MQTT-Broker erforderlich; MeterBalance schreibt keine Messwerte nach Home Assistant zurück.

## Auswertungen und Berechnungen

### Verbrauch und Kosten

Die Auswertungen unterstützen Kalenderjahre, aktuelle und letzte Monate, die letzten 365 Tage und benutzerdefinierte Zeiträume. Kosten- und PV-Diagramme verwenden Monatsintervalle. Verbrauch zwischen zwei gültigen Ablesungen wird gleichmäßig auf die dazwischenliegenden Tage verteilt. Das ist eine Interpolation, keine tatsächliche tägliche Messung. Fehlende Messintervalle sind keine Nullwerte.

Tarife werden historisch mit Gültigkeitsdatum hinterlegt. Arbeits- und Fixpreise können in Cent oder Euro, netto oder brutto und mit passenden Energiebezugsgrößen bzw. Zeiträumen erfasst werden. Nur Nettopreise erhalten den angegebenen Steueraufschlag. Bei Fernwärme kann der Leistungspreis für den gesamten Anschluss oder pro vertraglichem kW erfasst werden.

Abschläge sind hinterlegte Sollzahlungen, kein Bankabgleich. Einspeiseerlöse werden anhand des individuell erfassten Tarifs berechnet; MeterBalance ermittelt keine gesetzlichen EEG-Sätze automatisch. Jahresprognosen verwenden geeignete historische Profile oder lineare Hochrechnung und bekannte Tarife. Die monatliche Prognose ist auf das laufende Kalenderjahr und geeignete Mess- und Tarifabdeckung beschränkt.

### Wasser und Abwasser

Den Hauptwasserzähler als Rolle **Wasser**, den Gartenunterzähler als **Wasser außen** konfigurieren. Der Unterzähler erhält keinen zusätzlichen Trinkwassertarif. Abwassergebühren können unabhängig vom Trinkwassertarif historisch erfasst werden. Bestehende Abwasserpreise im Trinkwassertarif dienen als Rückfallwerte.

Die berechnete Abwassermenge berücksichtigt den Gartenwasserabzug. Die tatsächliche Anerkennung und Meldefrist richten sich nach dem örtlichen Gebührenbescheid; die Anwendung ersetzt keine behördliche Abrechnung.

### PV und Batteriespeicher

Nur kompatible, überschneidungsfreie AC-Messpunkte mit gemeinsamer Bilanzgrenze erlauben die Berechnung des Hausverbrauchs:

```text
Hausverbrauch = PV + Balkonkraftwerk + Netzbezug - Einspeisung
                - Batterieladung + Batterieentladung
```

Die Auswertung verwendet gemeinsame Messtage. AC-Freigabe in der Bilanz (oder ENV als Vorgabe) erst setzen, wenn diese Voraussetzungen tatsächlich erfüllt sind. Solar-Freigabe zusätzlich nur setzen, wenn Speicherladung und Einspeisung ausschließlich solar erfolgen. Autarkie und Netto-Eigenverbrauch sind Intervallschätzungen; Speicherverluste und Ladezustandsänderungen werden nicht separat ermittelt. Es werden keine direkten PV-zu-Batterie-Flüsse oder Live-Leistungen aus kumulativen Ständen abgeleitet. PV und Balkonkraftwerk nicht doppelt zählen; Einspeisevergütung nur dem tatsächlich vergüteten Netzeinspeisezähler zuordnen.

## E-Mail-Erinnerungen

Für SMTP STARTTLS konfigurieren und unter **System → SMTP** eine Testmail versenden. Beispiel für zusätzliche Stack-Variablen:

```dotenv
SMTP_HOST=smtp.example.org
SMTP_PORT=587
SMTP_USER=benutzer@example.org
SMTP_PASSWORD=EIGENES_SMTP_PASSWORT
SMTP_FROM=benutzer@example.org
SMTP_TO=empfaenger@example.org
REMINDER_DAY=1
GARDEN_REMINDER_DAYS=15,25
```

Der Scheduler versendet monatliche Erinnerungen sowie optional Erinnerungen an den konfigurierten November-Tagen. Die Versandhistorie liegt in PostgreSQL. Bei einem Prozessabbruch zwischen Mailversand und Datenbank-Commit kann eine Nachricht doppelt versendet werden. Die November-Termine sind keine automatische Prüfung kommunaler Fristen.

## Import und Export

- **Import:** Excel-Dateien im projektspezifischen Layout mit Arbeitsblättern `2026` und/oder `OLD`. Kein universeller Excel-Importer. Vorschau, Zählernummern, Einheiten und Wechsel vor Bestätigung prüfen. Historische Nummern können Platzhalter sein; aggregierte Jahresübersichten werden nicht importiert.
- **CSV / Excel:** Export der Ablesungen für eigene Analysen. Kein vollständiger Datenbankexport.
- **PNG:** Export unterstützter Verbrauchsdiagramme.
- **Anhänge:** Unter System Dateien zu Zählern und Verträgen hochladen (maximal 5 MiB je Datei).

## Datensicherung

### Anwendungsdaten (JSON)

Unter **System → Datensicherung und Wiederherstellung** kann eine JSON-Sicherung bis 9 MiB erstellt werden. Sie enthält Anwendungsdaten, ersetzt jedoch keine vollständige PostgreSQL-Sicherung. Benutzeranmeldung, TOTP und externe Konfiguration werden dadurch nicht wiederhergestellt.

Vor einer Wiederherstellung den Scheduler stoppen, parallele Änderungen vermeiden und eine aktuelle Sicherung erstellen. Die Wiederherstellung ersetzt die vorhandenen Anwendungsdaten; sie ist kein zusammenführender Import.

### Vollständiger PostgreSQL-Dump

```bash
docker exec meterbalance-db pg_dump -U meterbalance -d meterbalance -Fc > meterbalance.dump
```

Die Datei sicher und getrennt vom Server aufbewahren. Zusätzlich Stack-Konfiguration und Geheimnisse, insbesondere `SECRET_KEY`, geschützt sichern. Für eine vollständige Wiederherstellung den Dump zunächst in einer separaten Testdatenbank prüfen. Web und Scheduler vor einem produktiven Restore stoppen. Niemals das Datenbankvolume ungesichert löschen.

## REST-API

Lesender Endpunkt für aktuelle Stände aktiver Zähler:

```bash
curl -H "Authorization: Bearer $API_TOKEN" \
  https://meterbalance.example.org/api/v1/meters
```

Beispielantwort (fiktive Daten):

```json
[
  {"id": 1, "name": "Strombezug", "unit": "kWh", "value": "1234.500000", "date": "2026-01-01"}
]
```

`value` ist eine Dezimalzahl als Zeichenkette; bei fehlender Ablesung sind Wert und Datum `null`. Fehlender oder falscher Token führt zu HTTP 401. Die API ist nicht für schreibende Ablesungen vorgesehen.

`GET /healthz` dient der Container-Gesundheitsprüfung einschließlich Datenbankzugriff.

## Updates

1. PostgreSQL-Dump und Stack-Konfiguration sichern.
2. Gewünschten Quellstand inklusive `.github/` ins Repository übernehmen.
3. Versionstag erstellen oder Workflow **Docker** manuell mit der gewünschten Version starten.
4. Erfolgreiche Tests und Veröffentlichung in GHCR abwarten; Browser-Artefakt `browser-results` prüfen.
5. Image-Tag in Web- und Scheduler-Dienst gemeinsam ändern und Stack aktualisieren.
6. Anmeldung, Zählerstände, Tarife, HA-Ablesung, Auswertungen und Sicherung kontrollieren.

Aktueller Kandidat:

```yaml
image: ghcr.io/michaele1410/meterbalance:v0.3.0-beta.1-rc3
```

Gegenüber dev21 sind keine neuen Pflichtvariablen oder Schemaänderungen vorgesehen. Die Initialisierung legt fehlende Tabellen an und führt die vorhandenen Tarifmigrationen aus. Das bestehende Datenbankvolume, den Stack-Namen und `SECRET_KEY` beibehalten. Bei einem Rückwechsel beachten, dass ältere Versionen möglicherweise nicht mit neueren Datenbankschemata kompatibel sind; bei Bedarf den passenden gesicherten Dump wiederherstellen.

## Sicherheit

MeterBalance ist für einen einzelnen privaten Haushalt und einen Administrator konzipiert. Passwörter werden gehasht, Formulare verwenden CSRF-Schutz, Sitzungen HttpOnly- und SameSite-Cookies. Optionale TOTP-Authentifizierung schützt die Anmeldung zusätzlich. Kein öffentlich erreichbares Deployment ohne geeignete Schutzmaßnahmen; ein anwendungsseitiges Login-Rate-Limit ist nicht implementiert.

HTTPS, Netzwerkzugriffsbeschränkung bzw. VPN und gegebenenfalls Rate-Limiting am Reverse Proxy verwenden. Keine Zugangsdaten, `.env`, Datenbankdumps, privaten Excel-Dateien oder HA-Tokens ins Repository einchecken. Sicherungen können persönliche Daten enthalten.

## Fehlerbehebung

| Problem | Prüfung |
| --- | --- |
| Anmeldung funktioniert über HTTP nicht | `COOKIE_SECURE` prüfen; für lokalen Test `false`, für HTTPS `true` |
| Image kann nicht geladen werden | GitHub Actions, exakten Tag und GHCR-Berechtigungen prüfen |
| Webcontainer startet nicht | Datenbank-Healthcheck, `DB_PASS`, `SECRET_KEY` und Logs prüfen |
| HA-Entitäten fehlen | Erreichbarkeit, Basis-URL und Token aus dem Container prüfen |
| Automatische Ablesung fehlt | Scheduler, Uhrzeit, Zeitzone und automatische Zuordnung prüfen |
| Ablesung übersprungen | Prüfen, ob für den Tag bereits ein Wert existiert |
| Energiebilanz unvollständig | Rollen, Einheiten, gemeinsame Messtage und bestätigte Messgrenzen prüfen |
| Prognose fehlt | Messlücken, Zeitraum und gültige zukünftige Tarife prüfen |
| E-Mail fehlt | SMTP-Konfiguration, STARTTLS, Empfänger und Scheduler-Logs prüfen |

```bash
docker logs --tail 100 meterbalance-web
docker logs --tail 100 meterbalance-db
docker compose -f portainer-stack.yml -f scheduler-compose.yml logs --tail 100 meterbalance-scheduler
curl -f http://localhost:2128/healthz
```

## Entwicklung und Tests

Technik: Python 3.12, Flask, SQLAlchemy, PostgreSQL, Gunicorn, Jinja, lokales JavaScript/CSS, openpyxl und pyotp.

| Datei / Verzeichnis | Aufgabe |
| --- | --- |
| `app.py` | Anwendung, Datenmodelle, Ablesungen, Import/Export und API |
| `extensions.py`, `tariffs.py`, `price_units.py` | Verträge, Tarife und Kostenberechnung |
| `energy.py`, `dashboard.py`, `ranges.py`, `forecasting.py` | Energie- und Verbrauchsauswertungen, Zeiträume und Prognosen |
| `integration.py`, `scheduler.py` | Home Assistant und zeitgesteuerte Ausführung |
| `extras.py`, `backup.py` | Anhänge, SMTP, Sicherung und Wiederherstellung |
| `historical.py` | Import historischer Excel-Daten |
| `templates/`, `static/` | Weboberfläche und Diagramme |
| `tests/`, `scripts/` | Unit-, Integrations- und Browserprüfungen |
| `.github/workflows/docker.yml` | CI und Multiarch-Image-Veröffentlichung |

Lokale Entwicklung mit separater PostgreSQL-Testdatenbank:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export DATABASE_URL='postgresql+psycopg://meterbalance:TESTPASSWORT@localhost:5432/meterbalance'
export SECRET_KEY="$(openssl rand -hex 32)"
export ADMIN_PASSWORD='EIGENES_TESTPASSWORT'
export COOKIE_SECURE=false
python -m unittest discover -s tests
flask --app app init-db
flask --app app run
```

Nur für lokale Entwicklung; produktiv Gunicorn und HTTPS einsetzen. Alternativ lokal ein Image bauen:

```bash
docker build -t ghcr.io/michaele1410/meterbalance:v0.3.0-beta.1-rc3 .
```

### CI/CD und Prüfstatus

Der Workflow wird durch Tags `v*` oder manuell ausgelöst. Er sieht Unit-Tests, wiederholte PostgreSQL-Initialisierung, Smoke-Tests, Chromium-Browserprüfungen mit Playwright und ARM64-Smoke-Tests unter QEMU vor. Erst danach wird das Multiarch-Image mit dem GitHub-Token in GHCR veröffentlicht.

Für RC2 dokumentiert [RELEASE-CHECK.md](RELEASE-CHECK.md) 51 erfolgreiche lokale Unit-Tests und Syntaxprüfungen. Die tatsächlichen CI-Läufe, visuelle Abnahme und native ARM64-Prüfung sind noch nicht bestätigt. Ein QEMU-Test ersetzt keine native Abnahme.

Fehlerberichte bitte über [GitHub Issues](https://github.com/michaele1410/MeterBalance/issues) mit Version, Architektur, reproduzierbaren Schritten und bereinigten Logs melden. Keine Geheimnisse oder privaten Messdaten veröffentlichen.

## Lizenz

Im vorliegenden Quellstand ist keine Lizenzdatei enthalten. Eine ausdrückliche Lizenzierung muss durch den Repository-Inhaber erfolgen. Bis dahin wird keine Open-Source-Lizenz zugesichert.

### Änderungen in RC2

- Messwerte werden vor der Prüfung auf sechs Dezimalstellen gerundet (Datenbankgenauigkeit). Anzeige-Nachkommastellen bleiben unabhängig.
- Manuelle HA-Abfragen nutzen gespeicherte Entitäten unabhängig vom Automatik-Häkchen; Einzelabfrage je Zähler möglich. Erst Zuordnungen speichern.
- Bilanz zeigt fehlende Rollen, Messtage und Einzelenergien; unter Bilanz können AC- und Solar-Voraussetzungen gespeichert werden. Gespeicherte Einstellungen haben Vorrang vor den optionalen ENVs.
- Keine neuen verpflichtenden ENVs. `init-db` legt die zusätzliche Einstellungstabelle an; ältere JSON-Sicherungen bleiben importierbar.

### rc3 – Datenverwaltung und universeller Import

Unter Datenverwaltung können Ablesungen nach Zähler, Datum und Quelle gelöscht oder von Wh/kWh/MWh in die konfigurierte Einheit umgerechnet werden. Vorher JSON-Sicherung erstellen. Vollständiges Löschen eines Zählers entfernt auch seine Verträge und Anhänge. Der Import erwartet das Blatt `Ablesungen` bzw. UTF-8-CSV mit Semikolon und den Spalten Datum, Zähler, Zählernummer, Zählerstand, Einheit, Zählerwechsel, Bemerkung. Nummern als Text; Datum ISO oder Excel-Datum; Wechsel Ja/Nein. Vorhandene Datensätze werden anhand Datum und Nummer erkannt. Export verwendet dasselbe Format; Quelle wird beim Import als excel gespeichert. Für Fernwärme zuerst den Zielzähler in kWh anlegen. Keine neuen ENVs.
