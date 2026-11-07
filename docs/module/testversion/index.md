# Testversion

**Aktuelle Version:** — (noch kein Code)

**Status:** ○ geplant · **Art:** App (nur im Produkt `demo_empfang`) · **Repository:** eigenes,
sobald es Code gibt

Der **Empfang** für Interessenten: ein Formular unter `demo.<domain>`, das je Interessent eine
eigene WebSuite mit Demo-Daten startet, die Zugangsdaten zeigt, den Interessenten als Lead ins
CRM schreibt und die Demo nach 24 Stunden löscht. Was der Core dafür braucht, steht in
[Testversion (Demo-Modus)](../../roadmap/v1-3/testversion.md).

## Ablauf

1. Der Interessent öffnet einen Link, z. B.
   `https://demo.<domain>/testversion?vorname=Kai&firma=Acme&utm_source=newsletter`.
2. Das Formular ist aus dem Link vorausgefüllt: Vorname, Nachname, E-Mail, Firma, Telefon
   (optional), Einwilligung zum Datenschutz (Pflicht). `utm_*` laufen unsichtbar mit.
3. „Testversion starten“ zeigt „Ihre Testversion wird vorbereitet …“ (etwa 20–40 Sekunden). In
   dieser Zeit:
   - startet ein Container `demo-<id>`,
   - legt `manage.py demo_setup` ein Admin-Konto mit Zufallspasswort und die Demo-Daten an,
   - schreibt der Empfang den Lead ins CRM.
4. Danach erscheinen die Zugangsdaten mit Knopf „Testversion öffnen“
   (`https://<id>.demo.<domain>/login?username=…`). Dazu kommt ein Kunden-Portal-Zugang, damit
   man auch die Kundensicht sieht.
5. Nach 24 Stunden löscht der Empfang den Container.

## Grenzen gegen Missbrauch

- Höchstens `DEMO_MAX` Demos gleichzeitig (Vorgabe 15); darüber „gerade ausgelastet, bitte
  später“.
- Je IP höchstens 3 Starts in 24 Stunden, je E-Mail eine laufende Demo.
- Ein verstecktes Feld (Honeypot) gegen Bots.
- Die Zugangsdaten bekommt nur der Browser, der gestartet hat, und nur einmal. Gespeichert wird
  das Passwort nicht.
- TLS-Zertifikate gibt es nur für laufende Demos (`tls-ask` für Caddy).

## Lead im CRM

Jeder Start legt in der echten WebSuite Organisation (Firma), Kontakt (Name, E-Mail, Telefon) und
Lead an.

- Quelle ist „Testversion“, UTM und Link der Demo stehen in den Notizen.
- Angebunden über `CRM_URL` und einen API-Schlüssel mit Schreibzugriff (Einstellungen →
  Schnittstellen in der echten WebSuite).
- Schlägt die Übertragung fehl, versucht der Empfang es beim nächsten Aufräumen erneut.

## Betrieb

Ein Linux-Server mit Docker; nur für die Testversion, weil der Empfang Docker steuert.

- **DNS:** `demo.<domain>` und `*.demo.<domain>` auf den Server.
- **`deploy/demo/`:** `compose.yaml` (Caddy, Empfang), `Caddyfile`, `.env` mit `DEMO_DOMAIN`,
  `CRM_URL`, `CRM_API_KEY`, `DEMO_HOURS=24`, `DEMO_MAX=15`, `ACME_EMAIL`,
  `MODULSTACK_STORE_CATALOG`.
- **Start:** `docker compose up -d`. Das Aufräumen läuft alle 10 Minuten im Empfang
  (`manage.py testversion_cleanup`).

Was geplant ist: [Roadmap](roadmap/index.md).
