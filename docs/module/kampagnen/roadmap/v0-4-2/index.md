# Kampagnen 0.4.2 — ohne Leads

**Status:** ✅ fertig (29.10.2026). Braucht [CRM 0.9](../../../crm/roadmap/v0-9/index.md) (ohne Lead-Modell).

## Neu in dieser Version

- **Geändert:** **Herkunft mit Person:** Jede Einsendung steht an der Organisation und nennt die Person, die schrieb – ohne Lead dazwischen.
- **Geändert:** **Erster Kontakt an der Organisation:** Kampagne und Medium des ersten Kontakts setzt die erste Einsendung einer Organisation; spätere ändern sie nicht.

### Backend

- **Geändert:** **Herkunft:** `kampagnen_attributions` trägt `contact_id` statt `lead_id` und kein `lead_status` mehr (Migration `0010`, gefüllt aus dem Kontakt des Leads). Der Webhook antwortet mit `contact_id` statt `lead_id`; `public.lead_attributions` ist entfallen, `organization_attributions` nennt `contact_id`.
- **Behoben:** **Weg nur sichtbarer Organisationen:** Bei getrennter Kundenkartei liefert der Weg aus Umami nur noch Organisationen, die das Konto sieht (sonst 404) – wie `/api/db`.
- **Geändert:** **Umami (`kampagnen.umami` 0.2.0):** die alte Adresse `GET /api/kampagnen/journey/{lead}` ist entfallen; der Weg kommt nur noch je Organisation (`…/journey/organisation/{id}`).
- **Geändert:** **Sicherung:** eine alte Datei mit `lead_id` statt `organization_id` wird über die alte Lead-Kennung (`LeadAlias`) zugeordnet.

| Punkt | Status |
|---|---|
| `Attribution.lead` → `contact` (Migration `0010`, vor dem Entfernen der Leads) | ✅ |
| Erster Kontakt per `set_organization_attributes`, nur bei der ersten Herkunft | ✅ |
| Umami: `LeadJourney.lead` entfernt (Migration `0003`), Adresse je Lead entfernt | ✅ |
| Sicherung alter Dateien über `organization_for_lead` | ✅ |

Erledigt: 29.10.2026.
