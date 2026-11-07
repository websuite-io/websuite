# ERPNext 0.1 — Verbindung, Kunden, Rechnungen lesen

**Status:** ✅ fertig (19.10.2026). Braucht Core 1.3 ([Verbindungen](../../../../backend/verbindungen.md),
[Zeitpläne](../../../../backend/zeitplaene.md)) und [CRM 0.5](../../../crm/roadmap/v0-5/index.md).

## Neu in dieser Version

- **Neu:** **Neue App ERPNext:** die App **ERPNext** mit den offenen Posten aller Kunden.
- **Neu:** **Rechnungen im CRM:** an jeder Organisation im CRM ihre Rechnungen aus ERPNext – mit Stand und PDF; ein Admin ordnet sie dem Kunden in ERPNext zu oder legt ihn dort an.

| Punkt | Status |
|---|---|
| Modul `modules/erpnext/` (Label `erpnext`, `depends_on: ["crm"]`, Berechtigung `network`) | ✅ |
| Verbindungsart `erpnext` (Adresse, API-Schlüssel, Geheimnis) mit Prüfung (Version, Firma) | ✅ |
| Kunden abgleichen: Organisation ↔ *Customer*; anlegen in ERPNext, wenn es den Kunden nicht gibt; Vorschlag nach Namen | ✅ (Zuordnung in der WebSuite gespeichert; ein Feld mit der Kennung `O12` in ERPNext folgt, wenn es gebraucht wird) |
| Rechnungen je Organisation lesen (Nummer, Datum, Betrag, offen, Stand), zwischengespeichert, stündlich und beim Öffnen | ✅ |
| PDF einer Rechnung über die WebSuite (ohne direkten Zugang zu ERPNext) | ✅ |
| Beitrag zur Seite der Organisation im CRM („Rechnungen“); App „ERPNext“ mit offenen Posten | ✅ |

**Fertig, wenn** an jeder Organisation im CRM ihre Rechnungen aus ERPNext mit Stand und PDF stehen.

✅ **Erledigt** (19.10.2026): `client.py` (REST, Fehlermeldungen von Frappe), `sync.py`
(Kunden, Vorschlag, Anlegen, Rechnungen mit Entfernen verschwundener), `api.py`, Aufgabe
`erpnext.sync`; Oberfläche `OrganizationInvoices`, `OpenItemsPage`, `ErpSettingsPage`. Gegen ein
echtes ERPNext 16 geprüft (siehe [Modulseite](../../index.md#schnittstelle)); Tests gegen ein
nachgebautes ERPNext mit denselben Antworten (`backend/test_erpnext.py`).

