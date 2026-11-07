# CRM 0.5 — Für die Kampagnen

**Status:** ✅ fertig (19.10.2026). Braucht Core 1.3. Gebraucht von
[Kampagnen 0.1](../../../kampagnen/roadmap/v0-1/index.md).

## Neu in dieser Version

- **Neu:** **Leads aus Formularen:** Leads aus Formularen der Webseite kommen von selbst ins CRM – schreibt jemand ein zweites Mal, steht seine Nachricht als Notiz am bekannten Lead.
- **Neu:** **Herkunft des Leads:** Auf der Seite eines Leads steht, woher er kam (mit dem Modul Kampagnen).
- **Neu:** **Quelle in der Lead-Liste:** Die Lead-Liste zeigt die Quelle – und mit dem Modul Kampagnen auch Kampagne und Medium, filterbar, auch beim Abtelefonieren.

| Punkt | Status |
|---|---|
| `lead_from_form()` in `modules/crm/public/`: Lead aus einem Formular, bekannter Kontakt über die E-Mail | ✅ |
| `lead_summary()` in `modules/crm/public/` | ✅ |
| `lead_outcomes()` und `CUSTOMER_STATUSES` in `modules/crm/public/`: Termin und Kunde je Lead (für Kampagnen 0.3) | ✅ |
| Platz `crm.lead` auf der Lead-Seite für Beiträge anderer Module | ✅ |
| Spalten und Filter anderer Module in der Lead-Liste (`listFields` unter `crm.leads`), Merkmale in `Lead.attributes`, gesetzt mit `set_lead_attributes()` | ✅ |
| Spalte „Quelle“ in der Lead-Liste | ✅ |
| `organization_by_external_value()`, `external_value_of_organization()` in `public/`: Organisation über ein Feld aus NocoDB an ihren Leads (für das Kunden-Label in Deck, `Organisations-URL`) | ✅ |

✅ **Erledigt** (19.10.2026):

- `lead_from_form(user=…, first_name, last_name, company, email, phone, role, message, source)`:
  gibt es einen Kontakt mit der E-Mail, bekommt sein jüngster Lead eine Notiz, sonst entstehen
  Organisation (gleicher Name wird gefunden), Kontakt und Lead mit Status „Lead“. Telefon wie
  beim Anlegen von Hand (`split_phone`). Alles in einer Transaktion und mit `acting_as(user)`,
  die Chronik schreibt sich also wie sonst.
- Lead-Seite: `<Contributions name="crm.lead" props={{ leadId }} />` unter dem Kopf.
- Lead-Liste: Felder anderer Module als Spalte und Filter („enthält“), auch in der Anrufrunde;
  `Lead.attributes` ist über `/api/db` nur lesbar und per `json_filter` filterbar
  (`attributes.kampagnen.utm_campaign=ilike.herbst`). Neu dazu die Spalte „Quelle“.
