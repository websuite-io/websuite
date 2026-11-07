# CRM 0.6 — Frappe CRM

**Status:** 🚧 in Arbeit (Beta) — Erweiterung Frappe CRM ✅, mit den echten Daten geprüft ✅ (20.10.2026). Braucht Core 1.3 ([Verbindungen](../../../../backend/verbindungen.md#eine-art-für-mehrere-module),
[Zeitpläne](../../../../backend/zeitplaene.md)).

## Neu in dieser Version

- **Neu:** **Frappe CRM:** Ihr CRM in Frappe CRM: Organisationen, Kontakte und Leads stehen dort mit, Leads als Deals in einer Pipeline mit Ihren Status. Wer einen Deal in Frappe CRM weiterschiebt, ändert den Status des Leads hier.
- **Neu:** **In Frappe CRM öffnen:** Knopf an jeder Organisation und jedem Lead.
- **Neu:** **Aktivitäten in Frappe CRM:** Anrufe, E-Mails und Notizen an einem Lead stehen in Frappe CRM als Notizen am Deal; wer den Lead hat, ist dort Verantwortlicher.
- **Neu:** **Frappe CRM einrichten:** Sie richten es unter CRM → Einstellungen ein – mit derselben Verbindung wie den Helpdesk der Tickets.
- **Neu:** **Automationen:** Neue Organisationen, Kontakte und Leads, Statuswechsel und Aktivitäten können Automationen auslösen, etwa in n8n.

**Entschieden am 20.10.2026: Die WebSuite führt.** Gearbeitet wird im CRM der WebSuite wie bisher
(mit NocoDB). Frappe CRM bekommt eine Kopie für Pipeline, E-Mail und Aufgaben. Aus Frappe CRM
zurück kommt nur der Status eines Deals; anderes, was dort geändert wird, überschreibt der nächste
Abgleich.

| WebSuite | Frappe CRM |
|---|---|
| Organisation | *CRM Organization* — gleiche Namen bekommen die Kennung dazu („Acme GmbH (O12)“); gibt es sie drüben schon und gehört sie keiner anderen, wird sie übernommen |
| Kontakt | *Contact* mit E-Mail, Telefon, Rolle und Organisation |
| Lead | *CRM Deal* an der Organisation, mit dem Kontakt; Status = Status der WebSuite |
| Anruf, E-Mail, Notiz an einem Lead | *FCRM Note* am Deal: Titel wie „Anruf · Quali-Call · erreicht · Termin vereinbart“, Inhalt mit Datum, Autor, Notiz, Skript, Dauer; Aktivitäten ohne Lead bleiben hier (Frappe CRM zeigt Notizen nur an Deals) |
| Zugeteilt an | `deal_owner` - das Konto drüben mit derselben E-Mail, sonst leer |
| Status des Leads | *CRM Deal Status*, beim ersten Abgleich angelegt: Lead offen, Kunde gewonnen, Zulieferer/Partner pausiert, Unqualifiziert/Gekündigt/Doppelt/Defekt verloren (mit gleichnamigem Verlustgrund), alle anderen laufend |

| Punkt | Status |
|---|---|
| `public/`: Signal `record_changed` (Organisation, Kontakt, Lead angelegt, geändert, gelöscht), `changed_records`, `record_export`, `set_lead_status`, `LEAD_STATUSES` | ✅ |
| Plätze `crm.settings` (Einstellungen), `crm.organization.actions` und `crm.lead.actions` (Knöpfe in der Kopfzeile) | ✅ |
| Erweiterung `crm.frappe_crm` (0.1.0, Beta): Pipeline anlegen, schicken sofort (Warteschlange) und planmässig in Stücken, Umbenennen und Löschen, Status zurück, Knopf „In Frappe CRM öffnen“ | ✅ |
| Mit den echten Daten (3304 Organisationen, 3385 Kontakte, 3415 Leads aus NocoDB), lokal gegen Frappe CRM 1.88 | ✅ |
| Aktivitäten (Anrufe, E-Mails, Notizen) als Notizen am Deal | ✅ |
| Verantwortliche: `assigned_to` → `deal_owner`, wenn es drüben ein Konto mit derselben E-Mail gibt | ✅ |
| Abgelehnte Sätze halten den Abgleich nicht auf: gezählt, mit Grund in den Einstellungen, bis zu dreimal neu versucht, nach einer Änderung wieder von vorn | ✅ |
| Ereignisse für [Automationen](../../../automationen/index.md) und Webhooks ([Core 1.3](../../../../roadmap/v1-3/ereignisse.md)): `crm.organization.created`, `crm.contact.created`, `crm.lead.created`, `crm.lead.status_changed`, `crm.activity.created` — nicht beim Import aus NocoDB (`backend/webhook_events.py`) | ✅ |

✅ **Erledigt** (20.10.2026): `modules/crm/extensions/frappe_crm/` — `frappecrm.py` (REST von Frappe),
`sync.py`, `hooks.py`, `api.py` (`/api/crm/frappe/settings`, `…/sync`, `…/link`); Oberfläche
`FrappeCrmSettings`, `OpenInFrappeCrm`. Geprüft gegen Frappe CRM 1.88 auf Frappe 16 (lokal, mit dem
Image aus [Frappe](../../../frappe/index.md)): Status und Verlustgründe anlegen, Organisation (auch
doppelt), Kontakt, Deal mit Kontakt, Status aus der Pipeline zurück, verloren mit Grund. Tests gegen
einen nachgebauten Frappe CRM (`backend/test_frappe_crm.py`).

### Probe mit den echten Daten (20.10.2026)

Eine Kopie der Entwicklungsdatenbank gegen eine lokale Instanz: alles in rund drei Minuten
(etwa 60 Organisationen je Sekunde), danach ein regulärer Lauf ohne Arbeit. Gefunden und behoben:

| Fund | Behoben |
|---|---|
| Eine Website als lange Google-Weiterleitung (über 140 Zeichen) | Websites nur mit `http`/`www` und bis 140 Zeichen, sonst keine |
| Ein abgelehnter Satz hielt den ganzen Abgleich an | Ablehnungen (400, 409, 417) werden gezählt und übersprungen; nur Netz und Anmeldung halten an |
| `<IT>rockt!`: Frappe verbietet `<` und `>` in Namen (`NameError` mit Status 409, nicht Dublette) | `<` → `(`, `>` → `)`; als Dublette gilt nur `DuplicateEntryError` |
| Telefonnummern gingen als `tel:`-Link hinüber (über 300 Kontakte abgelehnt) | `public/` gibt die Nummer (`+49301234567`, Durchwahl mit `-`) |
| Mit dem Kontakt scheiterte auch sein Lead | der Deal geht ohne Kontakt |
| Umlaute in E-Mail-Adressen (`bäckerei-müller.de`) | Domain als Punycode, Umlaut vor dem `@`: ohne E-Mail |
| Der Administrator heißt in Frappe nicht wie seine E-Mail | Konto über das Feld E-Mail gesucht |

