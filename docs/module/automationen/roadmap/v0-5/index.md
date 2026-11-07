# Automationen 0.5 — Frappe einbinden

**Status:** 🚧 Beta (27.10.2026, gegen ein nachgebautes Frappe 16 getestet). Gewünscht am 26.10.2026:
Die Automationen aus Frappe (ERPNext, Frappe CRM, Helpdesk, HR …) sollen im Automations-Werkzeug der
WebSuite mitlaufen — an einer Stelle sehen und schalten, was automatisch passiert, und Frappe als
Auslöser und Ziel eigener Regeln nutzen. Braucht Core 1.3 und
[Frappe 0.1](../../../frappe/roadmap/v0-1/index.md) (Verbindung `frappe`).

## Neu in dieser Version

- **Neu:** **Automationen aus Frappe:** Was in Frappe selbst automatisch läuft – Benachrichtigungen, Zuweisungsregeln, Wiederholungen, Workflows, Server-Skripte und Zeitpläne – steht unter Automationen im Abschnitt „In Frappe angelegt“, mit App und letztem Lauf. Benachrichtigungen, Zuweisungsregeln, Wiederholungen und Zeitpläne schalten Sie dort ein und aus; „In Frappe bearbeiten“ öffnet sie in Frappe.
- **Neu:** **Frappe als Auslöser:** Unter Automationen → Einstellungen wählen Sie DocType und Ereignis (etwa „Sales Invoice · gebucht“). Die WebSuite legt dafür in Frappe einen signierten Webhook an; jede Rechnung, jedes Ticket wird ein Ereignis für Regeln, n8n und Activepieces.
- **Neu:** **Aktionen nach Frappe:** Aktionen nach Frappe in Regeln: Dokument anlegen, Feld ändern, buchen, kommentieren. DocTypes und Felder schlägt das Formular aus Ihrer Frappe-Instanz vor.
- **Neu:** **Drei neue Vorlagen:** „Organisation wird Kunde – Kunde in ERPNext“, „Rechnung gebucht – Mail“ und „Neues Ticket im Helpdesk – Mail“. Sie laufen als Regel in der WebSuite, ohne n8n.
- **Neu:** **Webhooks erneuern:** „Geheimnis erneuern“ würfelt Adresse und Geheimnis der Webhooks neu und schreibt sie in Frappe um.
- **Geändert:** **Neuen Lead begrüßen:** Die Vorlage (n8n und Activepieces, 1.1.0) startet bei einer neuen Organisation und schreibt deren Ansprechpartner an – seit [CRM 0.9](../../../crm/roadmap/v0-9/index.md) gibt es keine Leads mehr.

## Was Frappe an Automationen hat

| In Frappe | Was | In der WebSuite |
|---|---|---|
| **Webhook** (DocType „Webhook“) | bei Anlegen, Ändern, Buchen, Löschen eines Dokuments eine Anfrage nach außen | **Auslöser:** Frappe-Ereignisse kommen als Ereignisse `frappe.<doctype>.<ereignis>` (z.B. `frappe.sales_invoice.on_submit`) in den Ereignisspeicher — für eigene Regeln, n8n, Activepieces und Kennzahlen. Die Erweiterung legt die Webhooks in Frappe selbst an (mit Geheimnis, geprüft beim Empfang) |
| **Notification** | Mail, System-Nachricht oder Slack bei Ereignis oder Datum, mit Bedingung | in der Liste der Automationen sichtbar, ein/aus, „In Frappe öffnen“ |
| **Assignment Rule** | Dokumente automatisch zuteilen (Reihum, Last) | sichtbar, ein/aus |
| **Auto Repeat** | Dokumente wiederholt anlegen (Abo-Rechnung) | sichtbar, ein/aus — Leistungen nutzen es für wiederkehrende Rechnungen ([Leistungen 0.3](../../../leistungen/roadmap/v0-3/index.md)) |
| **Workflow** | Status-Übergänge mit Rollen | sichtbar (nur lesen), „In Frappe öffnen“ |
| **Server Script** (Python im Sandkasten) | Logik bei Ereignissen, eigene API, Zeitplan | sichtbar (nur lesen), „In Frappe öffnen“ — bearbeitet wird in Frappe |
| **Scheduled Job** | Zeitpläne der Apps | sichtbar mit letztem Lauf und Fehler |
| **Dokument anlegen/ändern** (REST) | — | **Aktion** in eigenen Regeln: „In Frappe anlegen“, „Feld ändern“, „Buchen“, „Kommentar“ — etwa: Organisation wird Kunde → Kunde in ERPNext anlegen |

## Wie es gebaut wird

Als **Erweiterung `automationen.frappe`** (`depends_on: frappe`), nach dem Muster von n8n und
Activepieces: sie meldet sich als Anbieter (`register_provider`) an.

| Punkt | Aufwand | Status |
|---|---|---|
| Liste aller Automationen aus Frappe (Notification, Assignment Rule, Auto Repeat, Workflow, Server Script, Scheduled Job) neben n8n und Activepieces: Name, Art, App, an/aus, letzter Lauf; ein/aus schalten, „In Frappe öffnen“ | 1½ Tage | ✅ |
| Frappe als **Auslöser**: Webhooks in Frappe anlegen für gewählte DocTypes und Ereignisse; Empfang mit Signatur (HMAC des Webhook-Geheimnisses), Ereignisse `frappe.<doctype>.<ereignis>` im Ereignisspeicher | 1½ Tage | ✅ |
| Frappe als **Aktion** in eigenen Regeln: Dokument anlegen, Feld ändern, buchen, kommentieren — DocTypes und Felder aus den Meta-Daten der Instanz zur Auswahl | 2 Tage | ✅ |
| Vorlagen: „Organisation wird Kunde → Kunde in ERPNext“, „Rechnung gebucht → Mail“, „Ticket im Helpdesk → Mail“ | 1 Tag | ✅ |
| Sicherheit: Aktionen laufen mit dem Schlüssel der Verbindung und nur mit dem Recht der Regel-Anlegerin; Webhooks nur mit gültiger Signatur, Bremse; was Frappe schickt, ist Text, nie Code | in den Punkten | ✅ |
| Sicherheits-Review 27.10.2026: Aktionen nach Frappe nur auf erlaubte DocTypes (feste Sperrliste heikler DocTypes, DocType und Name vollständig kodiert) — [unten](#sicherheits-review-vom-27102026) | ½ Tag | ✅ |
| Webhook aus Frappe: Schutz gegen erneut eingespielte Anfragen (Zeitstempel oder Kennung je Anfrage) | ½ Tag | ○ |
| Erlaubt-Liste der DocTypes für Aktionen in den Einstellungen der Erweiterung (Ändern frisch angemeldet, nur mit Sitzung) — zusätzlich zur festen Sperrliste | ½ Tag | ○ |
| Später: „Rechnung gebucht → Leistung auf bezahlt prüfen“ und „Ticket im Helpdesk → Chronik im CRM“ — brauchen die Zuordnung Kunde in ERPNext ↔ Organisation im CRM als Platzhalter der Regel (heute nur im Modul Buchhaltung) | 1 Tag | ○ |

Erledigt: 27.10.2026 — Erweiterung `automationen.frappe` (`modules/automationen/extensions/frappe/`):

- **Liste:** `Provider.external` und `set_external_enabled` im Modul (`GET /api/automationen/external`,
  `PUT …/external/{programm}/{kennung}`, frisch angemeldet); Frappe liefert sechs DocTypes mit ihrem
  eigenen Schalter (`listing.py`), 60 Sekunden zwischengespeichert. Workflows und Server-Skripte nur
  ansehen.
- **Auslöser:** `triggers.py` legt je Paar einen Webhook „WebSuite: <DocType> <Ereignis>“ an
  (`enable_security`, Geheimnis, nur einfache Felder), zieht nach und löscht abgewählte; buchen und
  stornieren nur bei buchbaren DocTypes. Empfang unter `POST /api/automationen/frappe/hook/{token}/{ereignis}`:
  Token in der Adresse, Signatur `X-Frappe-Webhook-Signature` (base64 HMAC-SHA256 des Rumpfs), Bremse
  600/min je Token, höchstens 256 KB, nur gewählte Ereignisse, nur Text und Zahlen. Eingetragen in
  `ANONYMOUS` des Sicherheitsvertrags. Einstellungen nur mit Sitzung (`session_only`), Ändern und
  „Geheimnis erneuern“ nur frisch angemeldet; Token und Geheimnis gibt keine Antwort heraus.
- **Aktionen:** Werkzeuge `frappe_insert`, `frappe_set_value`, `frappe_submit`, `frappe_comment` mit
  dem Schlüssel der Verbindung; das Regel-Formular nimmt Argumente vom Typ `object` (Feld → Wert) und
  holt Vorschläge aus `x-options` (`/api/automationen/frappe/meta/…`).
- **Vorlagen** als eigene Regeln (`Provider.extra["rules"]`, `public.add_rule`): `vorlage.json` plus
  `regel.json`; `frappe_triggers` legt den nötigen Webhook beim Hinzufügen an.
- **Aus heißt aus:** Router, Webhook, Programm, Vorlagen, Liste und Werkzeuge tragen
  `automationen.frappe`; abgeschaltet antwortet der Webhook 404 und Regeln rufen Frappe nicht mehr
  (`test_frappe_automationen.py`).

**Grenze:** Bearbeitet werden Server Scripts, Workflows und Notifications in Frappe selbst — die
WebSuite baut den Editor von Frappe nicht nach ([Grundsatz der Kacheln](../../../frappe/roadmap/v0-2/index.md)).

## Sicherheits-Review vom 27.10.2026

Erledigt: 27.10.2026 — die vier Aktionen nach Frappe (anlegen, Feld ändern, buchen, kommentieren)
prüfen den DocType im Handler, also für Regeln und MCP gleich: kein Pfad, keine Steuerzeichen und
nicht in der festen Sperrliste (`BLOCKED_DOCTYPES` in `actions.py`: Skripte, Konten, Rollen und
Rechte, Schema, Webhooks, Benachrichtigungen, Druckformate, Berichte, Zeitpläne, Einstellungen,
Importe). Die Auswahl im Formular zeigt gesperrte DocTypes nicht. Fehlermeldungen aus Frappe
kommen ohne interne Einzelheiten an (Modul Frappe).

