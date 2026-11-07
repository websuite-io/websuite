# Eine Liste: Organisationen mit Status statt Leads

**Status:** ✅ fertig (29.10.2026, [CRM 0.9](../v0-9/index.md)). Gewünscht am 26.10.2026: „Ein Lead ist eine Organisation. Das ist die
Lead-Liste. Die haben nur unterschiedliche Status — Kunde, Lead und so weiter.“

## Heute

Das CRM führt zwei Dinge: die **Organisation** (Name, Adresse, Kontakte, Chronik) und daran einen
oder mehrere **Leads** (Status in der Pipeline, Quelle, zuständig, zuletzt kontaktiert, die Zeile
aus NocoDB, Merkmale anderer Module). Die Lead-Liste und die Organisationsliste sind zwei Seiten,
die fast dasselbe zeigen.

Stand der Entwicklungsdaten am 26.10.2026: 3307 Organisationen, 3421 Leads. 107 Organisationen
haben mehr als einen Lead, fast immer einen je Person aus dem NocoDB-Import (77-mal „Lead“ +
„Lead“, 17-mal „Lead“ + „Unqualifiziert“). Ein zweiter Lead ist dort also keine zweite
Verkaufschance, sondern ein zweiter Ansprechpartner.

## Ziel

- **Die Organisation trägt den Status.** Status, Quelle, zuständig, zuletzt kontaktiert,
  NocoDB-Zeile und Merkmale wandern vom Lead an die Organisation, dazu ein **Ansprechpartner**
  (der Kontakt, der heute am Lead hängt).
- **Eine Liste.** Die Seite „Organisationen“ ist die bisherige Lead-Liste: Status als Spalte und
  Filter, Pipeline-Ansicht, Anrufen von dort. „Leads“ in der Seitenleiste ist ein gespeicherter
  Filter dieser Liste (offene Status), „Kunden“ ein zweiter.
- **Eine Seite.** Die Lead-Seite geht in der Organisationsseite auf; `/crm/lead/<id>` leitet auf
  die Organisation weiter, damit alte Links und Lesezeichen gehen.

## In zwei Stufen

Lead-IDs stecken in vielen Stellen außerhalb des CRM: Fremdschlüssel in Kampagnen und Umami,
die Zuordnung der NocoDB-Zeilen (eine Zeile je Person = ein Lead), Frappe, der Ereignisverlauf
der Kennzahlen (`crm.lead.*`), Vorlagen für n8n und Activepieces. Darum zwei Stufen, jede für
sich lauffähig:

1. **Die Organisation führt.** Status, Quelle, zuständig, zuletzt kontaktiert und Ansprechpartner
   stehen an der Organisation und sind die Wahrheit. Die Leads bleiben im Hintergrund als
   „Person aus NocoDB“ und werden abgeglichen: Ändert jemand den Status der Organisation,
   bekommen ihn alle ihre Leads (so schreibt NocoDB weiter zurück, Ereignisse feuern weiter);
   ändert sich der Status eines Leads (Anruf, Import, Frappe), rechnet die Organisation ihren
   Status nach der Regel unten neu. Die Oberfläche zeigt eine Liste und eine Seite.
2. **Lead entfällt.** Kampagnen, Umami, NocoDB, Frappe, Kennzahlen und Vorlagen zeigen auf die
   Organisation; danach wird das Lead-Modell entfernt ([CRM 0.9](../v0-9/index.md), erledigt 29.10.2026).

## Zusammenführen

Bei einer Organisation mit mehreren Leads:

| Feld | Regel |
|---|---|
| Status | der am weitesten gekommene: Kunde, Partner, Gekündigt vor der Pipeline (Closing … Quali-Call, Lead); Unqualifiziert, Doppelt, Defekt nur, wenn alle Leads so stehen |
| Ansprechpartner | der Kontakt des Leads, dessen Status gewonnen hat |
| Quelle, zuständig | vom gewinnenden Lead, sonst vom jüngsten mit Wert |
| zuletzt kontaktiert | der jüngste Wert |
| Notizen | aneinandergehängt, jeweils mit Titel des Leads |
| NocoDB-Zeile, Merkmale | je Schlüssel der erste Wert; abweichende Werte bleiben unter `merged` erhalten |
| Chronik | bleibt, sie hängt schon an der Organisation |

Die alten Lead-Kennungen bleiben in einer Tabelle `LeadAlias` (alte ID → Organisation), damit
Verweise anderer Module, Links und Webhook-Empfänger weiter aufgelöst werden.

## Andere Module und Erweiterungen

| Wer | Was sich ändert |
|---|---|
| `public/` des CRM | `lead_summary`, `lead_outcomes`, `set_lead_attributes`, `set_lead_status`, `lead_from_form` nehmen eine Organisation; alte Lead-IDs gehen über `LeadAlias` noch eine Version lang. Neue Namen `organization_*`, die alten bleiben als Umleitung |
| Kampagnen, Umami | Erstkontakt und Journey zeigen auf die Organisation (eigene Migration im Modul über `LeadAlias`) |
| Skript, Anrufe | „nächster Lead“ wird „nächste Organisation“ aus der gefilterten Liste; Status aus dem Skript setzt den Status der Organisation |
| NocoDB | in NocoDB bleibt eine Zeile je Person. Holen: Zeilen werden nach der Regel oben zusammengeführt. Zurückschreiben: der Status geht an alle Zeilen der Organisation |
| Frappe CRM | Frappe trennt Lead und Organisation selbst; gespiegelt wird die Organisation, der Status als Lead-Status der zugehörigen Frappe-Leads — prüfen beim Bau |
| KPI, Automationen | Kennzahlen und Auslöser „Statuswechsel“ zählen Organisationen |
| Kunden-Portal | „Kunde“ ist der Status der Organisation — vorher war es „hat einen Lead mit Status Kunde“ |
| MCP, Sicherung, Webhooks | `lead` als Art bleibt eine Version lang lesbar (aus der Organisation erzeugt), danach entfällt sie |

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| **Stufe 1 Backend:** Status, Quelle, zuständig, zuletzt kontaktiert, Ansprechpartner an der Organisation; Migration mit der Regel oben (`rollup.py`); Abgleich in beide Richtungen (Organisation → alle Leads per `save`, ein Chronik-Eintrag; Lead → Organisation neu rechnen per `update`); Tabelle `crm_organizations`, Sicherung, MCP, `set_organization_status` in `public/`, Ereignis `crm.organization.status_changed` | 1 Tag | ✅ |
| **Stufe 1 Oberfläche:** eine Liste auf `/crm` (Filter „Leads“ = offene Status, „Kunden“ in der Seitenleiste mit Zahl), Massenänderung; Organisationsseite mit Status, Ansprechpartner, zuständig, Quelle; `/crm/lead/<id>` und `/crm/organisationen` leiten weiter; Anrufe (auch ohne Lead mit `organization_id`), Handy-Liste, NocoDB, Frappe, Widget | 1 Tag | ✅ |
| Probe der Migration auf einer Kopie der Beta-Daten vor dem nächsten Update der Beta | Stunden | ○ |
| **Stufe 2:** Merkmale an der Organisation (`attributes`, Migration 0011), Spalten Kampagne/Medium über `listFields('crm.organizations')`; Kampagnen-Herkunft und Umami-Weg aller Leads auf der Organisationsseite (Platz `crm.organization`, darunter `kampagnen.organization`); „Lead → Kunde“ nach dem Status der Organisation; Vertriebstrichter auf `crm.organization.*`; Vorlagen n8n/Activepieces 1.1.0 (`lead_gewonnen`, `lead_ohne_kontakt`); MCP `crm_list_organizations`, `crm_update_organization`, Lead-Werkzeuge als veraltet | 1½ Tage | ✅ |
| Vor dem Entfernen: `Attribution.lead` und `LeadJourney.lead` auf die Organisation (über `LeadAlias`), NocoDB-Zuordnung und `external_data` an der Organisation, Frappe, `organization_*`-Gegenstücke zu `lead_from_form`/`lead_summary`/`set_lead_status`, abweichende Merkmale unter `merged`, Kampagnen-Seite „Leads“ umbenennen und je Organisation zählen | 1½ Tage |✅ |
| Lead-Modell und Umleitungen entfernen (CRM 0.9): Spalten `lead` an Herkunft, Weg und NocoDB-Verknüpfung; NocoDB-Import und Zurückschreiben über die Zeilen in `external_data.rows`; Frappe mit einem Deal je Organisation; `Activity.lead`, `crm.lead.*`, Lead-Werkzeuge in MCP, `crm_leads`, `/api/crm/leads`; Aliase vorher auffüllen | 1½ Tage | ✅ |

Erledigt: Stufe 1 und 2 und „Vor dem Entfernen“ am 26.10.2026 (Entwicklungsdaten: 2922 Lead, 361 Unqualifiziert, 13 Kunde,
jede Organisation mit einem Lead hat genau dessen Status). Alte Lead-Kennungen führen über `LeadAlias` zur
Organisation. Die NocoDB-Zeilen stehen an der Organisation als `{"rows": [...]}`, eine je Person
(die des gewinnenden Leads zuerst), weil NocoDB eine Zeile je Person behält. Die Kampagnen-Seite
„Leads“ heißt jetzt „Einsendungen“ (`/kampagnen/einsendungen`, die alte Adresse leitet weiter).
Notizen und Titel einzelner Leads zeigt die Oberfläche nicht mehr.

Erledigt: das Entfernen des Lead-Modells am 29.10.2026 in [CRM 0.9](../v0-9/index.md) – mit Probe auf
Kopien der Entwicklungsdaten (vor und nach dem Umbau); die Notizen und Titel der Leads stehen seitdem am
Kontakt (ohne Kontakt an der Organisation), die alten Kennungen in `LeadAlias`.
