# Frappe 0.1 — eine Instanz, Apps nach Wahl

**Status:** 🚧 in Arbeit (Beta), erste Lieferung am 26.10.2026 — gegen eine lokale Instanz geprüft (Frappe 16.53, CRM 1.89, Helpdesk 1.31, Insights 3.15). Gewünscht am 20.10.2026. Braucht Core 1.3
([Verbindungen](../../../../backend/verbindungen.md), Schritte der Module in der Einrichtung) und
[Libre Workspace 0.2](../../../libreworkspace/roadmap/v0-2/index.md#app-aus-einer-vorlage-installieren).
Wie es gedacht ist: [Frappe](../../index.md). Wofür das Fundament gebraucht wird:
**[ERPNext als Rückgrat](erpnext-rueckgrat.md)** (Projekte, Warenwirtschaft, Buchhaltung).

| Punkt | Aufwand | Status |
|---|---|---|
| Verbindungsart `frappe` für alle Erweiterungen — seit 26.10.2026 meldet das Modul `frappe` sie zuerst an (Prüfung über `get_logged_user`), CRM und Helpdesk mit gleichen Feldern weiter; die Buchhaltung (`erpnext`) nutzt sie seit 26.10.2026 ebenfalls (alte Verbindungen der Art `erpnext` per Migration umgestellt) | Stunden | ✅ |
| Image `websuite-frappe` (Repository `websuite-io/websuite-frappe`) mit Frappe 16, ERPNext 16, HRMS 16, Frappe CRM, Helpdesk, Insights 3; veröffentlicht als `forgejo.bit-tag.com/websuite-io/websuite-frappe:16` (amd64 und arm64); Einrichtung ohne Assistent (Firma, SKR03/SKR04, EUR, Deutsch), Dienstbenutzer mit API-Schlüssel im Volume `keys`; Compose-Vorlage | 2–3 Tage | 🚧 Image ✅ (26.10.2026); „Eigene App“ in Libre Workspace offen |
| Frappe-App `modulstack_base`: `api.info`, Konten anlegen, sperren, Rollen, Anmeldung über Libre Workspace | 1–2 Tage | ○ |
| Erweiterungen melden ihre Frappe-Apps über `public/` (`require_apps`); die Einstellungsseite zeigt je App „vorhanden / fehlt“ (installierte Apps über `get_versions`); Installation leitet die App-Liste daraus ab | 1 Tag | 🚧 Anmelden und Anzeigen ✅ |
| Nachinstallieren beim Einschalten einer Erweiterung: `install-app`, `migrate`, Sicherung davor, als Aufgabe | 1 Tag | 🚧 Hinweis bei „fehlt“ ✅, Ausführen offen |
| Schritt in der Einrichtung: aus den gewählten Anbietern ([Core: Anbieter je Modul](../../../../roadmap/v1-3/anbieter.md#was-der-core-dafür-braucht)) die Frappe-Apps ableiten, Firma und Demo-Daten fragen | 1 Tag | ○ |
| **ERPNext** im Image (`apps.json`) ✅; `modulstack_base` und Einbetten (`frame-ancestors`) offen | 1 Tag | 🚧 |
| **Ein Frappe-Client** in `public/` (aus `FrappeCrm`: Blättern, `quote`, Fehlerklassen, `url(doctype, name)` aus `public_url`); Buchhaltung, Frappe CRM und Helpdesk nutzen ihn | 1–2 Tage | 🚧 `FrappeClient` in `public/` ✅; Umzug von CRM, Helpdesk, Buchhaltung offen |
| **Liste aus Beschreibung** in `public/`: DocType, Spalten, Filter, live mit Blättern und Suche in der Datentabelle des Core; Beschriftungen aus den Meta-Daten; Proxy nur für DocTypes, die ein Modul anmeldet | 2 Tage | ○ |
| **Öffnen in ERPNext**: Knopf an Zeilen und Seiten, Tab oder Fenster (Einstellung „Frappe-Apps öffnen als“), im Fenster „Zu … springen“ | ½ Tag | ○ |
| `tickets.helpdesk` ([Ticket 0.3](../../../tickets/roadmap/v0-3/index.md#frappe-helpdesk-als-quelle)) und `crm.frappe_crm` ([CRM 0.6](../../../crm/roadmap/v0-6/index.md)) | — | ✅ |

**Fertig, wenn** eine Frappe-Instanz mit genau den Apps der gewählten Erweiterungen auf
Libre Workspace läuft, die Verbindung `frappe` steht und eine später eingeschaltete Erweiterung
ihre Apps nachinstalliert.

## Sicherheits-Review vom 27.10.2026

Erledigt: 27.10.2026 — der Client (`backend/client.py`) kodiert DocType und Namen in der Adresse
vollständig und lehnt `.`/`..` ab; Fehlermeldungen aus Frappe nach außen nur als Satz für Menschen
(`_server_messages`, sonst `message`), Ausnahmen und Tracebacks nur ins Protokoll. Der Helpdesk
nutzt denselben Baustein (`frappe_message` in `public/`).

## Firmen der Instanz und Unternehmen der WebSuite

Erledigt: 27.10.2026, für [Core 1.3.5 Stufe 5](../../../../roadmap/v1-3-5/index.md#stufe-5-erpnext-je-unternehmen).
Die Firma, die das Image beim ersten Start anlegt (`FRAPPE_COMPANY`, Kontenrahmen
`FRAPPE_CHART_OF_ACCOUNTS`), bekommt das erste Unternehmen der WebSuite von selbst, solange sie die
einzige ist. Weitere Companies legt die [Buchhaltung](../../../erpnext/roadmap/v0-1-1/index.md) über
die Verbindung `frappe` an – mit demselben Kontenrahmen, EUR und Deutschland; das Modul Frappe
braucht dafür nichts Neues (Client und `frappe_message` aus `public/`). Eine Site für alle
Unternehmen: in ERPNext sind Companies dafür gemacht, Kunden und Artikel teilen sie sich.

## Offen

- **Grösse:** jede Frappe-App braucht Platz und Speicher. Ab ERPNext 4 GB RAM und mehr, nur CRM
  oder Helpdesk deutlich weniger. Der Store prüft vor dem Installieren.
- **Mehrere Kunden auf einem Server:** eine Site je Kunde auf derselben Bench wäre möglich. Bis es
  gebraucht wird, gilt eine Site je Server; mehrere Unternehmen *eines* Kunden sind Companies in
  derselben Site (siehe oben).
