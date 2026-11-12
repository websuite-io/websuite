# Buchhaltung (mit ERPNext)

**Aktuelle Version:** v0.1.1 (Beta)

**Status:** ✅ in Betrieb (Kunden und Rechnungen lesen, 19.10.2026) · **Art:** App · **Code:** `modules/erpnext/` (eigenes Repository folgt)

**Das Modul heisst nach seiner Aufgabe: Buchhaltung.** ERPNext ist keine App im App-Menü, sondern
die [Verbindung](../../backend/verbindungen.md) dahinter (entschieden am 19.10.2026). Intern heisst
das Modul weiter `erpnext` (Tabellen, Adresse `/erpnext`), bis es nach dem Plan
[Anbieter](../../roadmap/v1-3/anbieter.md) zum Modul `buchhaltung` mit der Erweiterung
`buchhaltung.erpnext` wird.

**ERPNext erledigt die Fachlogik, die WebSuite ist die Oberfläche.** Rechnungen, Angebote,
Buchhaltung, Artikel, Personal und Zeiten rechnet und speichert ERPNext — mit allem, was es dafür
schon kann (Steuern, Nummernkreise, Mahnwesen, Lohn). Gearbeitet wird in der WebSuite: an der
Organisation im CRM, am Ticket, am Projekt, im Kunden-Portal. Doppelt gepflegt wird nichts.

!!! note "Geplant: ERPNext als Anbieter"
    Auf Dauer ist ERPNext kein eigenes Modul, sondern Anbieter für die Module **Buchhaltung** und
    **HR**, als Erweiterungen `buchhaltung.erpnext` und `hr.erpnext`. Zum Steuerberater geht es über
    ERPNext nach DATEV ([0.6](roadmap/v0-6/index.md), statt Lexware Office). Diese Module
    arbeiten auch ohne ERPNext. Siehe [Module für Aufgaben, Apps als Anbieter](../../roadmap/v1-3/anbieter.md).

## Was dazugehört

- **Kunden abgleichen:** jede Organisation im CRM ist ein *Customer* in ERPNext (Verweis in
  beide Richtungen, Name und Adresse aus dem CRM).
- **Rechnungen** (*Sales Invoice*): an der Organisation alle Rechnungen mit Stand (Entwurf,
  offen, bezahlt, überfällig) und PDF; eine neue Rechnung aus der WebSuite — frei, aus einem
  Projekt oder aus erfassten Zeiten —, gebucht wird in ERPNext.
- **Angebote** (*Quotation*) an einem Lead oder einer Organisation, aus dem Angebot die Rechnung.
- **Im Kunden-Portal:** der Kunde sieht seine Rechnungen und lädt sie als PDF.
- **Personal** (App *HRMS* von ERPNext): Mitarbeiter, Abwesenheiten (Urlaub, Krankheit),
  Schichten und Personalplanung — als Seiten der WebSuite, gespeichert in ERPNext.
- **Zeiten:** erfasste Zeiten an Projekten und Tickets werden *Timesheets* und daraus Rechnungen.

## Was es heute gibt (0.1)

| Wo | Was |
|---|---|
| Seite der Organisation im CRM | Beitrag „Rechnungen“ (Platz `crm.organization`): Rechnungen mit Datum, Betrag, Stand und PDF, frisch geholt beim Öffnen. Ohne Zuordnung wählt ein Admin den Kunden in ERPNext (Vorschlag nach Namen) oder legt ihn dort an (+) |
| `/erpnext` | Offene Posten über alle Kunden, älteste Fälligkeit zuerst, mit Summe |
| `/erpnext/einstellungen` | Verbindung (seit 26.10.2026 die Verbindung `frappe` des Moduls Frappe oder eine eigene der Art `frappe`) und, ab zwei Unternehmen, die Company in ERPNext je Unternehmen – wählen oder neu anlegen (nur Admins, [0.1.1](roadmap/v0-1-1/index.md)) |
| Aufgabe | `erpnext.sync` stündlich: Rechnungen aller zugeordneten Kunden ([Zeitpläne](../../backend/zeitplaene.md)) |
| API | `/api/erpnext/settings`, `…/customers`, `…/organizations/{id}` (`?refresh=true`), `…/organizations/{id}/customer`, `…/invoices/{name}/pdf`, `…/open`; `…/companies` (nur Sitzung, frisch angemeldet) |
| Unternehmen | Jede Rechnung gehört dem Unternehmen ihrer Company in ERPNext; gelesen wird nur, was das Konto gerade sieht (Umschalter, `X-Company`). Ein Kunde gilt für alle Unternehmen – in ERPNext ist ein *Customer* firmenübergreifend ([0.1.1](roadmap/v0-1-1/index.md#entschieden-am-27102026)) |

Gespeichert werden nur die Zuordnungen Organisation ↔ Kunde (`CustomerLink`) und Unternehmen ↔
Company (`ErpCompany`) und ein Zwischenspeicher der Rechnungen (`Invoice`); gebucht und nummeriert wird in ERPNext. Das PDF
reicht die WebSuite durch, der Browser spricht nie mit ERPNext.

## Verbinden oder installieren

Wie jede App ([Apps: verbinden oder installieren](../../roadmap/v1-3/apps.md)):

- **Verbinden:** Verbindung der Art `frappe` (Modul [Frappe](../frappe/index.md); bis 26.10.2026 eigene Art `erpnext`, per Migration umgestellt) — Adresse und API-Schlüssel mit Geheimnis
  (ERPNext → Benutzer → API-Zugang); ersatzweise Benutzer und Passwort.
  Ohne unsere Frappe-Apps gibt es Kunden, Rechnungen, offene Posten und den Absprung, aber keine
  Anmeldung über Libre Workspace und keine Seiten der Branchenpakete.
- **Installieren** (geplant, [0.2](roadmap/v0-2/index.md)): ein Knopf in der Buchhaltung
  installiert über Libre Workspace das Standard-ERPNext mit unserer Grundausstattung, auf Wunsch
  mit Branchenpaket und Demo-Daten, richtet es deutsch ein, meldet über Libre Workspace an und
  legt die Verbindung an. Braucht 4 GB RAM und mehr.
- **Angepasst wird nicht ERPNext selbst**, sondern mit eigenen Frappe-Apps darauf:
  Grundausstattung, Branchenpakete, je Kunde — siehe [ERPNext anpassen](roadmap/v0-2/anpassen.md).
- **Öffnen** (geplant, 0.2): ein Knopf unten in der Seitenleiste und an jedem Beleg führt in
  ERPNext selbst; ERPNext steht trotzdem nicht im App-Menü.

## Schnittstelle

ERPNext (Frappe) spricht REST: `GET/POST/PUT /api/resource/<DocType>` mit Filtern als JSON,
Anmeldung mit `Authorization: token <schlüssel>:<geheimnis>`; Buchen eines Belegs über
`docstatus`, PDF über `frappe.utils.print_format.download_pdf`. **Geprüft gegen ERPNext 16**
(`frappe/erpnext:v16`, 19.10.2026): Anmeldung, Firmen, Kunde anlegen, Rechnung anlegen und
buchen, Rechnungen lesen. Das PDF scheiterte in der Docker-Testinstanz an deren eigenem
Druckdienst (wkhtmltopdf erreicht die Site nicht) — auf einem eingerichteten ERPNext ist das
Standard; die Weiterleitung durch die WebSuite ist getestet.

**Für andere Module** (`modules/erpnext/public/`, seit 25.10.2026): `customer_invoices(organisation, company_id=…)`
und `customer_invoice_pdf(organisation, nummer, company_id=…)` – nur gebuchte Rechnungen der Organisation aus der Company des Unternehmens, das PDF
nur, wenn es eines ist (`%PDF-`), Fehler ohne Einzelheiten (`InvoiceNotFound`, `InvoiceUnavailable`).
Genutzt von *Rechnungen im Portal* ([Kunden-Portal](../kunden-portal/index.md)). Demo-Rechnungen ohne
ERPNext: `manage.py erpnext_demo --organization <id>`.

**Für KI-Chat und MCP** (seit 8.11.2026, nur lesen): `erpnext_invoices` (Rechnungen einer Organisation, wahlweise
nur offene) und `erpnext_open_items` (offene Posten über alle Kunden), je höchstens 50 – mit dem Recht
„Rechnungen sehen“ (`erpnext.invoices`), nur Unternehmen und Organisationen, die das Konto sieht (`backend/mcp_tools.py`).

## Offen

- Gibt es schon ein ERPNext (welche Version, wo, mit HRMS)? Sonst Installation per Docker.
- Wer ist für Kunden führend — das CRM (Vorschlag) oder ERPNext?
- Welche Firma, Währung und Steuervorlagen in ERPNext; Kleinunternehmer?
- Personalplanung: Schichten (HRMS) oder eigene Planung in der WebSuite, gespeichert in ERPNext?
- Welche Branchenpakete nach der Werkstatt, und wer pflegt die Apps einzelner Kunden?

Was geplant ist: [Roadmap](roadmap/index.md).
