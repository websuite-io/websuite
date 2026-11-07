# Buchhaltung 0.1.1 — Company in ERPNext je Unternehmen

**Status:** ✅ fertig (27.10.2026). Braucht Core 1.3.5 ([Mehrere Unternehmen, Stufe 5](../../../../roadmap/v1-3-5/index.md#stufe-5-erpnext-je-unternehmen)),
[Frappe 0.1](../../../frappe/roadmap/v0-1/index.md) und [CRM 0.8](../../../crm/index.md).

## Neu in dieser Version

- **Neu:** **Company je Unternehmen:** Unter Buchhaltung → Einstellungen ordnen Sie jedem Unternehmen seine Company in ERPNext zu – oder legen sie dort mit einem Klick neu an (Euro, Deutschland, Kontenrahmen wie die vorhandene).
- **Geändert:** **Rechnungen je Unternehmen:** Offene Posten, Rechnungen an der Organisation und das PDF zeigen nur Rechnungen des gewählten Unternehmens; unter „Alle“ alle Ihrer Unternehmen, mit Spalte „Unternehmen“.
- **Geändert:** **Kunden-Portal:** Ihre Kunden sehen im Portal nur die Rechnungen des Unternehmens, bei dem sie angemeldet sind – auch wenn sie bei zwei Ihrer Unternehmen kaufen.
- **Geändert:** **Rechnungen an Leistungen:** Zu einer Leistung stehen nur Rechnungen aus der Company ihres Unternehmens zur Wahl.

### Backend

- **Neu:** **Zuordnung:** Tabelle `ErpCompany` (Unternehmen ↔ Company, beide eindeutig); `Invoice.company` und `Invoice.erp_company` (Migrationen `0003`/`0004`). Die bisherige Firma der Einstellungen (`ErpSettings.company`, entfällt) wird die Company des ersten Unternehmens.
- **Neu:** **`/api/erpnext/companies`:** Liste (Admins) und `PUT …/{unternehmen}` mit `erp_company` oder `create: {name, abbr}` – nur Admins, nur mit Sitzung (`session_only`, im Sicherheitsvertrag unter `MUST_NEED_SESSION`), frisch angemeldet.
- **Geändert:** **`modules/erpnext/public/`:** `customer_invoices(organisation, company_id=…)` und `customer_invoice_pdf(organisation, nummer, company_id=…)` – ohne Unternehmen keine Rechnung.

| Punkt | Status |
|---|---|
| Company je Unternehmen wählen oder in ERPNext anlegen (Kürzel, EUR, Germany, Kontenrahmen der vorhandenen Companies, sonst `SKR03 mit Kontonummern`); eine Company gehört höchstens einem Unternehmen | ✅ |
| Abgleich: nur Rechnungen zugeordneter Companies (Filter `company` in ERPNext), jede mit dem Unternehmen ihrer Company; ohne jede Zuordnung alles beim ersten Unternehmen, und genau eine Company in ERPNext wird ihm von selbst zugeordnet | ✅ |
| Lesen über `/api/erpnext` (Organisation, offene Posten, PDF) nur für die Unternehmen, die das Konto gerade sieht (Umschalter, `X-Company`), und nur sichtbare Organisationen (getrennte Kundenkartei) | ✅ |
| Kunden-Portal und KI im Portal: Rechnungen nur aus der Company des Zugangs | ✅ |
| Zuordnung ändern leert den Zwischenspeicher des Unternehmens und holt neu | ✅ |
| Demo-Rechnungen: `erpnext_demo --unternehmen` | ✅ |

## Entschieden am 27.10.2026

| Frage | Entscheidung |
|---|---|
| Kunden je Company? | **Ein Kunde je Organisation, für alle Unternehmen.** Ein *Customer* ist in ERPNext firmenübergreifend: er hat kein Feld `company`, nur je Company eine eigene Zeile für das Forderungskonto (Tabelle *Accounts*, leer: das Standardkonto der Company) und optional *Allowed To Transact With*. Die Company steht an der Rechnung. Bei gemeinsamer Kundenkartei ist eine Organisation also *ein* Customer, der bei zwei Companies kauft; getrennt wird über `company` der Rechnung. Zwei Customers für dieselbe Firma hätten in ERPNext doppelte Stammdaten erzeugt. Geprüft gegen ERPNext 16: eine gebuchte Rechnung desselben Customers in einer zweiten Company |
| Ohne Zuordnung | Alles gehört dem ersten Unternehmen – wie vor Stufe 5. Sobald ein Unternehmen eine Company hat, gilt nur noch die Zuordnung: ein Unternehmen ohne Company sieht keine Rechnungen, Rechnungen einer Company ohne Unternehmen holt der Abgleich nicht |
| Wer stellt es ein | Admins, unter Buchhaltung → Einstellungen → Unternehmen (erst ab zwei Unternehmen sichtbar). Wer wo Rechnungen sieht, hängt daran – also frisch angemeldet und nie mit API-Schlüssel |
| Rechnungen anlegen | Kann das Modul noch nicht ([0.3](../v0-3/index.md)); dann mit der Company des Unternehmens |
| Leistung ↔ Rechnung | Das Formular bietet nur Rechnungen aus der Company der Leistung an; das Portal zeigt ohnehin nur Rechnungen der Company des Zugangs, auch wenn eine fremde Nummer an einer Leistung stünde |

**Geprüft gegen ERPNext 16** (lokale Instanz, 27.10.2026): Companies lesen, Company mit Kontenrahmen
anlegen (170 Konten), doppelter Name (Meldung von ERPNext ohne Interna), Rechnungen je Company filtern,
derselbe Customer mit Rechnungen in zwei Companies.
