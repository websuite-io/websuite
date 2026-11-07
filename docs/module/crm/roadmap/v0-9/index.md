# CRM 0.9 — ohne Lead-Modell

**Status:** 🚧 Beta seit 29.10.2026 — der letzte Schritt aus [Eine Liste statt Leads](../v0-7/organisationen.md):
Kampagnen, Umami, NocoDB, Frappe CRM, Kennzahlen und Vorlagen zeigen nur noch auf die Organisation, das
Lead-Modell ist entfernt. Braucht Core [1.3.8](../../../../roadmap/v1-3-8/index.md) wie [0.8](../v0-8/index.md).

## Neu in dieser Version

- **Geändert:** **Ein Lead ist eine Organisation:** Es gibt keine Leads mehr hinter den Organisationen. Status, Quelle, zuständig und Ansprechpartner stehen nur noch an der Organisation; alte Links auf einen Lead führen weiter zu ihr.
- **Geändert:** **Notizen aus NocoDB beim Kontakt:** Die Notizen einer Person aus NocoDB stehen jetzt an ihrem Kontakt, nicht mehr an einem unsichtbaren Lead; eine Person ohne Kontakt gibt sie an die Organisation.
- **Geändert:** **Person anlegen:** „Person anlegen“ legt Organisation und Kontakt an; Status, Quelle und zuständig gehen an die Organisation, die Person wird Ansprechpartner, wenn es noch keinen gibt.
- **Geändert:** **Frappe CRM:** Jede Organisation hat dort genau einen Deal mit ihrem Status; an der Organisation öffnen zwei Knöpfe die Organisation und ihren Deal in Frappe CRM.
- **Geändert:** **Anrufe:** Ein Anruf gilt der Organisation und ihrem Ansprechpartner.
- **Neu:** **Unbestätigte Adressen aus dem Kunden-Portal:** Legt ein Kunde im Portal einen Zugang für eine Adresse an, steht der Kontakt mit einem gelben Punkt da. Mails und Formulare von dieser Adresse landen erst bei der Organisation, wenn Sie die Adresse am Kontakt bestätigen.

### Backend

- **Geändert:** **Lead-Modell entfernt:** Tabelle `crm_leads`, `Activity.lead`, `POST /api/crm/leads` (jetzt `POST /api/crm/people`), `GET /api/crm/leads/{id}/organization` (jetzt `GET /api/crm/lead-aliases/{id}`), die Lead-Werkzeuge in MCP (`crm_list_leads`, `crm_get_lead`, `crm_create_lead`, `crm_update_lead`) und die alten Namen in `public/` (`lead_summary`, `lead_from_form`, `lead_outcomes`, `set_lead_attributes`, `set_lead_status`, `visible_leads`, `LEAD_STATUSES`, `lead_status_changed`).
- **Neu:** **Für Programme:** Signal `organization_status_changed` (statt `lead_status_changed`), `write_organization_state` und `combine_people` in `public/`; `record_export("organization")` trägt Status, Quelle, Ansprechpartner und zuständig.
- **Geändert:** **Ereignisse:** `crm.organization.created` geht nach dem Speichern hinaus, mit dem Ansprechpartner aus demselben Zug. `crm.lead.created` und `crm.lead.status_changed` kommen bis CRM 1.0 noch als Alias mit den Ereignissen der Organisation (deren Inhalt, dazu `title`, `organization_id`, `organization_name`); `crm.activity.created` ohne `lead_id`.
- **Geändert:** **NocoDB (`crm.nocodb` 0.2.0):** eine Zeile je Person bleibt; der Kontakt trägt die Id der Zeile, die Zeilen stehen an der Organisation (`external_data.rows`). Status und Herkunft der Organisation nach der Regel über alle ihre Zeilen, mit Dreiwege-Abgleich (Konflikt im Bericht); das Zurückschreiben schickt den Status an alle Zeilen der Organisation. Verknüpfte Datensätze hängen an Organisation und Person.
- **Geändert:** **Frappe CRM (`crm.frappe_crm` 0.2.0):** Art `deal` je Organisation statt `lead`; die Deals weiterer Leads einer Organisation löscht die Warteschlange drüben.
- **Geändert:** **Sicherung:** Eine alte Sicherung mit `crm_leads` lässt sich weiter einspielen; ihre Leads gehen in die neu eingelesenen Organisationen auf (Status nach der Regel, `LeadAlias`, Notizen an Kontakt oder Organisation, Stand anderer Unternehmen).

## Punkte

| Punkt | Status |
|---|---|
| Aliase vorher auffüllen: jede Lead-Kennung in `LeadAlias` (Migration `0019`), aufzulösen über `organization_for_lead`, `/crm/lead/<id>` und `GET /api/crm/lead-aliases/<id>` | ✅ |
| Vor dem Entfernen auffüllen: NocoDB-Zeilen und Merkmale an der Organisation, Stand anderer Unternehmen (`OrganizationState`), Notizen und Titel der Leads an Kontakt bzw. Organisation | ✅ |
| Spalte `lead` an Herkunft (`kampagnen.Attribution` → `contact`, Kampagnen 0.4.2), Weg (Umami 0.2.0) und NocoDB-Verknüpfung (`ExternalLink` → `contact`, einer je Datensatz und Organisation) – je eigene Migration im Modul, vor dem Entfernen (`run_before`) | ✅ |
| NocoDB: Import und Zurückschreiben über `external_data.rows`, Status über alle Zeilen mit Dreiwege-Abgleich | ✅ |
| Frappe CRM: ein Deal je Organisation, alte Deals werden drüben gelöscht | ✅ |
| `Activity.lead`, `crm.lead.*` (Alias bis 1.0), Lead-Werkzeuge in MCP, `crm_leads`, `/api/crm/leads` entfernt; Sicherheitsvertrag nachgezogen | ✅ |
| Andere Module: Kampagnen (Herkunft je Person, erster Kontakt an der Organisation), Automationen (Vorlage „Neuen Lead begrüßen“ 1.1.0 auf `crm.organization.created`), KPI (Vertriebstrichter auf `crm.organization.*`, alte Auswertungen über den Alias) | ✅ |
| Sicherung: alte Sicherungen mit Leads einspielen | ✅ |
| [Probe mit echten Daten](#probe-mit-echten-daten) | ✅ (Kopie der Entwicklungsdaten; Beta auf dem Server steht aus) |
| Probe auf einer Kopie der Beta-Daten **auf dem Server** vor dem nächsten Update der Beta | ○ |
| [Karten an der Organisation](#karten-an-der-organisation) einheitlich nach der Designrichtlinie | ✅ |
| Kontakte mit unbestätigter Adresse aus dem [Kunden-Portal](../../../kunden-portal/roadmap/v1-0/index.md) (`email_unconfirmed`, Migration `0020`): Punkt mit Tooltip, „Adresse bestätigen“ am Kontakt; `contact_by_email` und `organization_from_form` übergehen sie. **Erledigt:** 30.10.2026 | ✅ |

Erledigt: 29.10.2026. Tests: `modules/crm/backend/test_lead_entfernen.py` (Migration über die alten
Modelle, alte Sicherung als Admin und als Konto ohne Adminrecht, entfernte Wege, Ereignis-Aliase),
`test_people_api.py`, die umgestellten Tests von CRM, Erweiterungen (NocoDB mit Dreiwege-Abgleich und
Zurückschreiben, Frappe CRM, Anrufe), Kampagnen, Umami, Automationen, KPI; auch gegen PostgreSQL
(`pg-test.sh upgrade`, 422 Tests von CRM und Kampagnen).

## Karten an der Organisation

Die Seite der Organisation mischte zwei Arten Karten: eigene (`rounded-lg`, Titel `text-sm font-medium`)
und die Beiträge anderer Module und Erweiterungen mit `Card` aus dem Core (Tickets, Mails, Portal-Zugänge,
Dokumente im Portal) - runder, enger und mit Titel `text-base`.

✅ **Erledigt:** 30.10.2026 — die Ursache lag im Core: `CardTitle` hatte `text-base` als Grundgröße und
`Card` `rounded-xl` ohne `sm:p-5`. Zentral behoben ([Core 1.3.8](../../../../roadmap/v1-3-8/index.md#filter-aus-einem-link-karten-nach-der-richtlinie));
die Beiträge setzen keine eigene Titelgröße mehr. Alle Karten der Seite haben jetzt denselben Rand,
denselben Innenabstand und Titel `text-sm font-medium`. Geprüft mit Bildschirmfotos hell/dunkel bei 390
und 1280 px (`tickets.browser.mjs`).

## Sicherheits-Review vom 29.10.2026

- **Rechte unverändert:** `crm_leads` hatte keine eigenen Rechte; seine Wege (`/api/db/crm_leads`,
  `/api/crm/leads`, MCP) sind weg, ihre Nachfolger prüfen wie vorher – `POST /api/crm/people` ist ein
  Weg des Teams wie die alte Route, `GET /api/crm/lead-aliases/{id}` zeigt nur sichtbare Organisationen.
  Neu geprüft: wer an einer Person zuständig wird, geht jetzt durch `states.write` (nur aus dem Team).
  Sicherheitsvertrag nachgezogen.
- **Alte Sicherungen:** Leads aus einer Datei schreiben nur in Organisationen, die derselbe Lauf neu
  einliest; Unternehmen nur eines des Kontos, Merkmale und NocoDB-Zeilen nur von einem Administrator
  (sie waren am Lead nur lesbar).
- **Fund (behoben):** Der Weg einer Organisation aus Umami (`GET /api/kampagnen/journey/organisation/{id}`)
  prüfte nur das Recht „Kampagnen: auswerten“, nicht, ob das Konto die Organisation sieht – bei getrennter
  Kundenkartei ließ sich der Weg einer Organisation eines fremden Unternehmens lesen. Jetzt 404 wie
  `/api/db`; Test `test_weg_nur_einer_sichtbaren_organisation`.

**Entschieden am 30.10.2026:** Frappe CRM bekommt weiter einen Deal je Organisation, auch für
Organisationen, die nur auf „Lead“ stehen – keine Aufteilung in Frappe-Leads und Deals nach dem Status.

## Probe mit echten Daten

Am 29.10.2026 auf Kopien (nur lesend gezogen, danach gelöscht), Migrationen in einem eigenen
`MODULSTACK_DATA_DIR`. Die Datenbank der Beta liegt nicht mehr auf dem Mac (`modulstack-productive/data/`
gibt es nicht, die Beta läuft seit dem Umzug im Container auf dem Server); statt ihrer lief die Probe auf
der ältesten Sicherung der Entwicklungsdaten **vor** dem Umbau (26.10.2026, Stand vor Migration `0010`,
also derselbe Weg wie eine Beta, die alle Migrationen von 0.7 bis 0.9 in einem Lauf bekommt) und auf der
heutigen Entwicklungsdatenbank. Nur Zahlen, keine Namen.

| | Vor dem Umbau: vorher | nachher | Entwicklung: vorher | nachher |
|---|---|---|---|---|
| Organisationen | 3307 | 3307 | 3307 | 3307 |
| Leads | 3421 | — | 3421 | — |
| Leads ohne Organisation | 0 | — | 0 | — |
| Organisationen mit mehreren Leads | 107 | — | 107 | — |
| `LeadAlias` (Lead-Kennung → Organisation, alle richtig) | — | 3421 | 3421 | 3421 |
| Status Lead / Unqualifiziert / Kunde | an Leads 3011 / 385 / 13 | 2922 / 361 / 13 | 2922 / 361 / 13 | 2922 / 361 / 13 |
| Status Quali-Call / Mehrwert / Closing / Closing FollowUP / Partner / Doppelt | an Leads 4 / 3 / 2 / 1 / 1 / 1 | 4 / 3 / 2 / 0 / 1 / 1 | 4 / 3 / 2 / 0 / 1 / 1 | 4 / 3 / 2 / 0 / 1 / 1 |
| Organisationen, deren Status von ihren Leads abweicht | — | — | 0 | — |
| NocoDB-Zeilen an Organisationen | an Leads 3414 | 3414 (an 3302) | 3414 | 3414 |
| Notizen und Titel der Leads wiedergefunden | 3242 Texte | 3242 (3222 Kontakte, 19 Organisationen), 0 fehlen | 3242 | 3242, 0 fehlen |
| Kontakte | 3390 | 3390 | 3390 | 3390 |
| Chronik-Einträge | 59 | 59 | 59 | 59 |
| davon mit Lead | 18 | — (an der Organisation) | 18 | — |
| Gespiegelte NocoDB-Datensätze / Verknüpfungen | 179 / 43 | 179 / 43 | 179 / 43 | 179 / 43 |
| Kampagnen-Herkunft / Umami-Wege / Frappe-Verweise | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Ereignisse `crm.*` im Ereignisspeicher | 28 | 28 | 43 | 43 |

Die Status vor dem Umbau stehen an den Leads; mehrere Leads einer Organisation zählen nachher als eine,
mit dem am weitesten gekommenen Status (Regel aus [Zusammenführen](../v0-7/organisationen.md#zusammenführen)) –
dieselbe Verteilung, die die Entwicklungsdaten seit 0.7 haben. Herkunft, Wege und Frappe gibt es in diesen Daten nicht – das prüfen die
Tests (`modules/crm/backend/test_lead_entfernen.py`, Kampagnen, Umami, Frappe CRM).
