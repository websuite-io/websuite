# Version 1.3.5 — Mehrere Unternehmen

**Status:** ✅ gebaut am 28.10.2026, ausgeliefert mit v1.3.1 (7.11.2026). Stufen 1
und 2 am 26.10.2026, Stufen 3, 4 und 5 am 27.10.2026, Stufe 6 am 28.10.2026. Gewünscht am 26.10.2026: „Ich habe mehrere Unternehmen“ (BIT-TAG, OpenMoto …) —
eine WebSuite für alle, mit sauberer Trennung, und einstellbar, ob die Kundenkartei (Leads,
Organisationen) gemeinsam oder je Unternehmen getrennt ist. Setzt [1.3.2](../v1-3-2/index.md)
(Gruppen, Rechte) voraus.

## Neu in dieser Version

- **Neu:** **Mehrere Unternehmen:** Unter Einstellungen → Unternehmen legen Sie Ihre Unternehmen an (Name, Kurzzeichen, Farbe) und bestimmen über Konten und Gruppen, wer zu welchem gehört; mit einem Unternehmen bleibt alles wie bisher.
- **Neu:** **Unternehmen wechseln:** Wer zu mehreren gehört, wählt im Menü am Profilbild das Unternehmen oder „Alle“; Listen zeigen dann nur dessen Daten bzw. alle mit Spalte „Unternehmen“.
- **Neu:** **Kundenkartei gemeinsam oder getrennt:** Unter CRM → Einstellungen wählen Sie, ob alle Unternehmen dieselben Organisationen sehen (mit Status und Zuständigen je Unternehmen) oder jedes seine eigenen.
- **Neu:** **Alles je Unternehmen:** Tickets, Projekte, Leistungen, Kampagnen und Formulare der Webseite gehören einem Unternehmen; Produkte bleiben ein gemeinsamer Katalog.
- **Neu:** **Kunden-Portal je Unternehmen:** Jedes Unternehmen hat sein Portal mit eigener Adresse, Logo, Farbe und Absender; ein Zugang gehört genau einem Unternehmen und sieht nur dessen Anliegen, Projekte, Leistungen und Rechnungen.
- **Neu:** **Anmelden im Portal mit Code:** Kunden geben erst ihre E-Mail-Adresse ein und melden sich dann mit Passwort oder einem Code per Mail an; je Unternehmen abschaltbar.
- **Neu:** **ERPNext je Unternehmen:** Jedes Unternehmen hat seine Company in ERPNext; Rechnungen und offene Posten erscheinen nur beim richtigen Unternehmen.
- **Neu:** **Kurzzeichen vor der Nummer:** Je Unternehmen einschaltbar: neue Projekte und Tickets heißen dann etwa `OM-O20433PR1T1` und zählen getrennt; bestehende Nummern bleiben.
- **Neu:** **Einstellungen je Unternehmen:** In den Einstellungen der Fristen wählen Sie „Für alle“ oder „Für …“ ein Unternehmen; ein Unternehmen ohne eigene Werte nimmt die für alle.
- **Neu:** **Kennzahlen je Unternehmen:** Auswertungen in KPI und ihre Widgets zeigen die Zahlen des gewählten Unternehmens, unter „Alle“ auch nebeneinander.
- **Neu:** **Deck und Helpdesk je Unternehmen:** Jedes Unternehmen kann ein eigenes Deck-Board und eine eigene Helpdesk-Verbindung haben; Karten und Tickets landen im richtigen Unternehmen.
- **Geändert:** **Sicherer verwalten:** Portal-Adresse, Absender, Gruppen und Mitglieder eines Unternehmens ändern Sie nur frisch angemeldet.

### Backend

- **Neu:** **Tabelle `Company` und Zugehörigkeit:** `CompanyMember`, Gruppen am Unternehmen (`*` alle), Administratoren gehören allen; Wahl je Sitzung (`/api/companies/active`) oder Kopf `X-Company` (fremd: 403).
- **Neu:** **Baustein `CompanyOwned` und `Table(company_scoped=True)`:** `/api/db`, MCP, Sicherung, Zusatzfelder, Rückverweise und eigene Tabellen filtern auf die gesehenen Unternehmen; `Table.company_filter`, `computed`, `on_update`.
- **Neu:** **Portal je Unternehmen im Core:** `PortalAccount.company`, `portal_brand.py` (Adresse → Unternehmen nur über `get_host()` und `ALLOWED_HOSTS`, Logo ohne SVG), Anmelden mit Code als Art des Anmeldelinks (`portal_code_login`).
- **Neu:** **`CompanySettings`:** abstrakte Basis für Einstellungen eines Moduls je Unternehmen (`shared`, `own`, `effective`, `editable`, `use_shared`) und `companies.settings_company` für die Rechte; `CompanyScope.svelte` als Umschalter.
- **Neu:** **Nummern:** `Company.number_prefix`, `companies.number_prefix()`; Projekte zählen dann in einem eigenen Kreis (`ProjectCounter.company`), Tickets ohnehin je Kennung davor; `replace_prefix` lässt ein Kurzzeichen beim Umnummerieren stehen.
- **Neu:** **Ereignisspeicher je Unternehmen:** `EventRecord.company` aus `company_id` der Daten (Migration `core.0027` füllt nach), `event_query.run(..., companies=…)`, Feld `company` in Filtern und Gruppen.
- **Behoben:** **Sicherheits-Reviews vom 27. und 28.10.2026:** siehe unten.

## Entschieden am 26.10.2026

| Frage | Entscheidung |
|---|---|
| Kundenkartei (Organisationen, Kontakte, Leads) | **einstellbar**: *gemeinsam* — eine Organisation gibt es einmal, Status, Zuständige, Quelle und Ansprechpartner aber **je Unternehmen** (bei BIT-TAG Kunde, bei OpenMoto Lead); *getrennt* — jedes Unternehmen hat seine eigenen Organisationen |
| Was sonst getrennt ist | **alles**: Tickets, Projekte, Leistungen, Produkte, Rechnungen (je Unternehmen eine Company in ERPNext), Kampagnen, Kennzahlen, Dashboards, Einstellungen der Module, Nummernkreise |
| Wer mehreres sieht | ein Konto gehört zu einem oder mehreren Unternehmen; wer zu mehreren gehört, kann „Alle“ wählen und sieht dann alles zusammen, mit Spalte und Filter „Unternehmen“ |
| Wechseln | **Umschalter oben in der Kopfzeile** („Unternehmen“), mit „Alle“ für Konten mit mehreren |
| Kunden-Portal | **je Unternehmen eigenes Aussehen**: Logo, Name, Farbe, Adresse (Domain), Absender der Mails |

## Wie es gebaut wird

- **Im Core:** Tabelle `Company` (Name, Kurzzeichen für Nummern, Logo, Farbe, Portal-Adresse,
  Absender), Zugehörigkeit Konto ↔ Unternehmen (über Gruppen oder eigene Zuordnung), das aktive
  Unternehmen je Sitzung (Wahl im Menü am Profilbild) und ein Baustein für Tabellen: `Table(company_scoped=True)` —
  `/api/db`, MCP, Sicherung, Zusatzfelder, eigene Tabellen, Ansichten und Ereignisse filtern dann
  automatisch auf die Unternehmen des Kontos bzw. das gewählte; beim Anlegen gilt das aktive
  Unternehmen. Der Core kennt dabei kein Modul.
- **In den Modulen:** jede Fachtabelle bekommt ein Feld `company` (abstrakte Basis aus dem Core,
  Migration im Modul; vorhandene Daten gehören dem ersten Unternehmen). Die Kundenkartei hat beide
  Formen: *getrennt* — `company` an der Organisation; *gemeinsam* — Status und Zuständigkeit in einer
  Zeile je Organisation und Unternehmen.
- **ERPNext:** je Unternehmen der WebSuite eine Company in ERPNext; Rechnungen, Kunden und
  Kontenrahmen je Company.
- **Nummern:** je Unternehmen ein Kurzzeichen vor den Nummern, einschaltbar (z.B. `BT-O20005PR4T1`) —
  [Stufe 6](#stufe-6-nummern-einstellungen-kennzahlen-je-unternehmen).
- **Portal:** Adresse (Domain) des Portals bestimmt das Unternehmen; Logo, Name, Farbe und
  Mail-Absender kommen von dort.

## Grenzen nach Stufe 2

Organisationen wechseln ihr Unternehmen nicht (`company_id` im PATCH → 400). Suche (`q=`) und
Regeln ohne Code lesen den Stand des Eigentümers; unter „Alle“ zeigen Liste und Zähler bei
gemeinsamer Kartei den Stand des Haupt-Unternehmens. Den Stand anderer Unternehmen bringt eine
Sicherung nur zurück, wenn ein Admin sie einspielt.

## Stufe 4: Kunden-Portal je Unternehmen

Erledigt: 27.10.2026. Entschieden am 27.10.2026:

| Frage | Entscheidung |
|---|---|
| Kunde bei zwei Unternehmen | **zwei Zugänge**, kein Umschalter. Ein Zugang (`PortalAccount.company`) gehört genau einem Unternehmen — so bleibt jede Prüfung eine einfache Gleichheit, die Sitzung kennt nur ein Unternehmen, und jedes Portal hat seine eigene Adresse, seinen eigenen Portal-Admin und eigene Rechte. Ein Umschalter hätte eine zweite Wahl in der Sitzung des Kunden gebraucht, die jeder Endpunkt mitprüfen müsste; zwei Zugänge sind sicherer und für Kunden mit zwei Lieferanten ohnehin üblich. Dieselbe E-Mail-Adresse darf zwei Zugänge haben (Benutzernamen sind verschieden) |
| Was ein Zugang sieht | nur sein Unternehmen: Anliegen, Projekte, Leistungen, Ansprechpartner, Kontext der KI und „Antworten für Kunden“ (`PortalKnowledge`, je Unternehmen); neue Anliegen gehören dem Unternehmen des Zugangs. Erster Zugang und letzter Portal-Admin gelten je Organisation **und** Unternehmen |
| Rechnungen bis Stufe 5 | ERPNext hat noch eine Company - die des ersten Unternehmens. Dessen Zugänge sehen mit „alle“ alle Rechnungen der Organisation, Zugänge anderer Unternehmen nur die an ihren Leistungen. **Abgelöst durch [Stufe 5](#stufe-5-erpnext-je-unternehmen)** |
| Adresse | `Company.portal_host` → Unternehmen, nur über Djangos `get_host()` (also gegen `ALLOWED_HOSTS` geprüft) und nur gegen die Adressen in der Datenbank. Unter dieser Adresse: Logo, Name, Farbe schon auf der Anmeldeseite; anmelden (Passwort und Anmeldelink) und Einladungen einlösen nur Zugänge dieses Unternehmens — fremde bekommen dieselbe Antwort wie bei falschem Passwort. Die Adresse der WebSuite selbst gehört keinem Unternehmen |
| Links und Absender in Mails | Einladung, Anmeldelink, Passwort vergessen, Antworten: Link unter der Portal-Adresse (Schema und Port aus `MODULSTACK_PUBLIC_URL`), nie aus dem Host der Anfrage; Absender `Company.mail_from`, Name das Unternehmen (bei mehreren) |
| Logo und Farbe | Logo PNG, JPEG oder WebP bis 2 MB, am Inhalt erkannt, kein SVG; abgelegt im Datenordner, ausgeliefert nur über `/api/brand/company/<id>` mit `nosniff` und `sandbox`. Farbe ein Token oder `#rrggbb`, in der Oberfläche nur als Variablen `--brand`/`--brand-dark` |
| Wo man es einstellt | Einstellungen → Organisation → Unternehmen (Adresse, Logo, Farbe, Absender; Punkt zeigt, ob die Adresse beim Server freigegeben ist); Ansprechpartner und „Antworten für Kunden“ unter CRM → Einstellungen → Kunden-Portal, je gewähltem Unternehmen (unter „Alle“ mit Auswahl) — keine neuen Hauptpunkte |
| Ein Unternehmen | nichts ändert sich: kein eigenes Aussehen, Mails im Namen des Produkts, Links wie bisher. Bestehende Zugänge gehören dem Unternehmen ihrer Organisation (also dem Standard-Unternehmen) |

Gebaut: Core `core/backend/platform/portal_brand.py`, `PortalAccount.company` (Migrationen
`core.0022`/`0023`), Kunden-Portal 0.5 ([je Unternehmen](../../module/kunden-portal/roadmap/v0-5/index.md#je-unternehmen)).
Einrichten mit eigener Domain: [Kunden-Portal live schalten](../../websuite/kundenportal-live.md#zweites-unternehmen-mit-eigener-adresse).

## Stufe 5: ERPNext je Unternehmen

Erledigt: 27.10.2026. Gebaut in [Buchhaltung 0.1.1](../../module/erpnext/roadmap/v0-1-1/index.md) –
im Core nichts Neues: die Buchhaltung nimmt `CompanyOwned`, `visible_ids` und `check_company`.
Entschieden am 27.10.2026:

| Frage | Entscheidung |
|---|---|
| Unternehmen ↔ Company | Je Unternehmen höchstens eine Company in ERPNext, jede Company höchstens einem Unternehmen (`ErpCompany` in der Buchhaltung, nicht im Core – der Core kennt ERPNext nicht). Eingestellt unter Buchhaltung → Einstellungen → Unternehmen: vorhandene wählen oder neu anlegen (Kürzel, EUR, Deutschland, Kontenrahmen der vorhandenen Companies wie beim ersten Start des Frappe-Images, sonst `SKR03 mit Kontonummern`). Nur Admins, nur Sitzung, frisch angemeldet |
| Kunden | **Ein Customer je Organisation, für alle Unternehmen.** In ERPNext ist ein Customer firmenübergreifend (kein Feld `company`; je Company nur ein Forderungskonto in der Tabelle *Accounts*); die Company trägt die Rechnung. Eine Organisation der gemeinsamen Kundenkartei ist also ein Customer, der bei zwei Companies kauft – getrennt wird über die Company der Rechnung |
| Rechnungen | Jede Rechnung im Zwischenspeicher gehört dem Unternehmen ihrer Company (`Invoice.company`); `/api/erpnext` (Organisation, offene Posten, PDF), Portal und KI im Portal lesen nur über diese Spalte – gewähltes Unternehmen oder unter „Alle“ alle eigenen. Organisationen nur, wenn das Konto sie sieht |
| Kunden-Portal | Ein Zugang sieht nur Rechnungen aus der Company seines Unternehmens; „alle“ heißt alle der Organisation in diesem Unternehmen. Die Übergangsregel „Rechnungen bis Stufe 5“ entfällt |
| Leistungen ↔ Rechnungen | Zur Wahl stehen nur Rechnungen aus der Company der Leistung; das Portal prüft ohnehin die Company des Zugangs |
| Migration | Die bisherige Firma der Buchhaltung wird die Company des ersten Unternehmens, vorhandene Rechnungen gehören ihm. Ohne jede Zuordnung bleibt alles beim ersten Unternehmen; hat ERPNext genau eine Company, ordnet der Abgleich sie ihm selbst zu. Mit einem Unternehmen ändert sich nichts (die Einstellung erscheint erst ab zwei) |

## Sicherheits-Review vom 27.10.2026

Das Kunden-Portal geht ins Internet; geprüft wurden Unternehmen (Stufen 1–4), die Anmeldung und
die Wege, die Module dafür nutzen. Behoben im Core (je mit Test):

- **Unternehmen:** Portal-Adresse, Absender, Gruppen und Mitglieder ändern nur frisch angemeldet
  (im Sicherheitsvertrag unter `FRESH`); Links in Mails nehmen die Portal-Adresse nur, wenn der
  Server sie annimmt (`ALLOWED_HOSTS`), sonst `MODULSTACK_PUBLIC_URL`.
- **Anmeldedienst (OIDC):** dieselbe Regel für die Portal-Adresse wie bei Passwort und Anmeldelink.
- **Passwort vergessen:** die Mail geht nach der Antwort hinaus (gleiche Antwortzeit, ob es das
  Konto gibt oder nicht); Bremse je Adresse.

Behoben in Modulen: [Kunden-Portal 0.5](../../module/kunden-portal/roadmap/v0-5/index.md#sicherheits-review-vom-27102026),
[Frappe 0.1](../../module/frappe/roadmap/v0-1/index.md#sicherheits-review-vom-27102026), [Automationen 0.5](../../module/automationen/roadmap/v0-5/index.md#sicherheits-review-vom-27102026),
[Ticket 0.3](../../module/tickets/roadmap/v0-3/index.md#frappe-helpdesk-als-quelle), [KPI 0.2](../../module/kpi/roadmap/v0-2/index.md).

Weiter in [1.3.8](../v1-3-8/index.md#seiten-die-nie-eingebettet-werden): **Rahmen-Regel im Betrieb auf Debian** — der Caddy des Containers lässt die Seiten des
Kunden-Portals nicht in fremden Rahmen laufen; `core/deploy/linux/Caddyfile.snippet` kann das nicht,
weil der Core die Pfade eines Moduls nicht kennt (und Libre Workspace den Rest einbettet). Plan: ein
Modul meldet Pfade an, die nie eingebettet werden; der Installer schreibt daraus die Regel.

## Anmelden im Portal mit Code

Für [Kunden-Portal 0.5](../../module/kunden-portal/roadmap/v0-5/index.md#anmelden-mit-e-mail-und-code),
gewünscht am 27.10.2026. Erledigt: 27.10.2026.

| Frage | Entscheidung |
|---|---|
| Ablauf | Erst die E-Mail-Adresse (`POST /api/auth/portal/start`), dann `password`, `code` oder `set_password`; Anmelden mit `/portal/password` oder `/portal/code` — alle drei ohne Anmeldung, mit Login-CSRF, im Sicherheitsvertrag unter `ANONYMOUS` |
| Keine Aufzählung | Unbekannte Adresse, gesperrter Zugang, Zugang eines anderen Unternehmens (`host_allows`) und Konto des Teams ohne Passwort antworten wie ein Zugang ohne Passwort, nur ohne Mail; die Mail geht nach der Antwort hinaus. Dass es ein Konto **mit** Passwort gibt, verrät der Passwortschritt — hingenommen, gebremst (30 erste Schritte je Browser in 15 Minuten) |
| Code | Weitere Art des Anmeldelinks (`ApiKey`, Art `code`), kein zweites Token-System: nur HMAC-SHA-256 mit `SECRET_KEY` über Kennung und Code, 30 Minuten, einmal (`select_for_update`), 5 Fehlversuche je Code (`ApiKey.attempts`), ein neuer widerruft den alten, ein eigenes Passwort alle; nie als Bearer, nie im Protokoll |
| Bremsen | Versand je E-Mail-Adresse 5 und je Browser 10 in der Stunde (gezählt auch für unbekannte Adressen), neuer Code frühestens nach 60 Sekunden; falsche Codes über die Bremse der Anmeldung (je Adresse und Browser 5, je Browser 30 in 15 Minuten) |
| Einstellung | `Company.portal_code_login` (Migration `core.0024`, Vorgabe an), geändert nur frisch angemeldet; die Portal-Adresse eines Unternehmens nimmt dessen Einstellung, jede andere Adresse erlaubt den Code nur, wenn alle Unternehmen ihn erlauben — sonst verriete die Antwort, wem eine Adresse gehört. Ohne Mailserver nie Code |
| Passwort vergessen | gilt jetzt auch für Portal-Zugänge ohne Passwort (erstes Passwort); Konten aus dem Anmeldedienst bekommen weiter keines |

## Stufe 6: Nummern, Einstellungen, Kennzahlen je Unternehmen

Erledigt: 28.10.2026. Entschieden am 28.10.2026:

| Frage | Entscheidung |
|---|---|
| Kurzzeichen vor der Nummer | **je Unternehmen einschaltbar** (`Company.number_prefix`, Einstellungen → Unternehmen), Vorgabe aus. Dann `OM-` vor jeder **neuen** Nummer des Unternehmens; bestehende bleiben, wie sie sind — kein Befehl zum Umstellen: alte und neue Nummern sind beide eindeutig und auffindbar, und ein Umnummerieren hätte Links, Mails und Karten in Deck mit alten Nummern ins Leere laufen lassen |
| Was je Unternehmen zählt | **Projekte** (`PR{n}`): mit Kurzzeichen ein eigener Kreis (`ProjectCounter` je Unternehmen); ohne zählt der gemeinsame Kreis weiter, ohne die Nummern der eigenen Kreise mitzuzählen. **Tickets** (`T{n}` je Kennung davor): mit Kurzzeichen gehört es zur Kennung (`OM-O5T1`, `OM-T1`), damit zählen sie getrennt, auch an einer Organisation der gemeinsamen Kartei |
| Was gemeinsam bleibt | **Organisationen** (`O{n}`, aus der KontaktID): bei gemeinsamer Kartei gibt es eine Organisation für alle, bei getrennter bleibt die Nummer eindeutig über alle (Import aus NocoDB, Kontakte `M` und Chronik `KH` hängen an ihr). **Produkte** (`P{n}`): ein Katalog für alle (Stufe 3). Kontakte und Chronik zählen weiter je Organisation — Punkt in [CRM 1.0](../../module/crm/roadmap/v1-0/index.md); eigene Tabellen — Punkt in [1.3.8](../v1-3-8/index.md#nummern-eigener-tabellen-je-unternehmen) |
| Einstellungen je Unternehmen | Baustein `CompanySettings` (`core/backend/database/models.py`): eine gemeinsame Zeile (`pk=1`, wie bisher die eine) und wahlweise eine eigene je Unternehmen, die **ganz** gilt (nicht Feld für Feld — sonst wüsste niemand, welcher Wert woher kommt). Rechte über `companies.settings_company`: ein fremdes Unternehmen gibt es nicht (404); die Werte für alle ändert nur, wer zu allen Unternehmen gehört (403), denn sie gelten auch dort. Angewendet auf die Fristen der Tickets ([Ticket 0.5](../../module/tickets/roadmap/v0-5/index.md)); Kampagnen und CRM haben keine Einstellung, die offensichtlich je Unternehmen gehört — weitere als Punkte in [Ticket 1.0](../../module/tickets/roadmap/v1-0/index.md) und [CRM 1.0](../../module/crm/roadmap/v1-0/index.md) |
| Oberfläche | `CompanyScope.svelte` („Für alle · Für BIT-TAG · Für OpenMoto“, PillButton und SelectionPill) über den Einstellungen, erst ab zwei Unternehmen; Punkt in der Farbe des Unternehmens bei eigenen Werten; „Werte für alle nehmen“ |
| Ereignisspeicher | `EventRecord.company` aus `company_id` der Daten (jedes Ereignis der Module trägt es jetzt, auch Lead, Kontakt, Chronik, Aufgabe und das Portal); die Migration füllt vorhandene nach. Ereignisse ohne Unternehmen (System, gemeinsame Daten wie Produkte) zählen überall mit |
| KPI | rechnet nur über die gesehenen Unternehmen (Umschalter, `X-Company`) und die ohne; unter „Alle“ alle eigenen, „Aufteilen nach Unternehmen“; dieselbe Auswertung zeigt jedem seine Zahlen — [KPI 0.2](../../module/kpi/roadmap/v0-2/index.md#je-unternehmen-core-135-stufe-6) |
| Deck und Helpdesk | je Unternehmen eine eigene Konfiguration (Board, Spalten, Labels bzw. Verbindung, Kunden), Abgleich über alle, Fehler je Unternehmen; Kennungen weiterer Konfigurationen mit Präfix (`2:100`), damit gleiche Kartennummern zweier Nextclouds nicht zusammenstoßen — [Ticket 0.3](../../module/tickets/roadmap/v0-3/index.md#je-unternehmen-core-135-stufe-6) |

### Sicherheits-Review vom 28.10.2026

Geprüft wurde die Isolation der Stufe 6, je mit Test:

- **Nummern** verraten nichts Fremdes, wenn das Kurzzeichen an ist: Projekte und Tickets zählen je
  Unternehmen, der gemeinsame Kreis zählt die eigenen Kreise nicht mit. Ohne Kurzzeichen zählen
  Projekte wie bisher über alle (hingenommen, die Wahl liegt beim Admin).
- **Einstellungen** fremder Unternehmen weder lesbar noch schreibbar (404), die für alle nur von
  Konten aller Unternehmen; die Ampel bekommt nur die Fristen der gesehenen Unternehmen.
- **Ereignisse und KPI:** Lead, Kontakt, Chronik, Aufgabe und Ereignisse des Portals trugen kein
  Unternehmen und wären in den Kennzahlen jedes Unternehmens erschienen — jetzt mit `company_id`.
- **Deck und Helpdesk:** ein bestehendes Ticket eines anderen Unternehmens wird beim Abgleich nie
  geändert; „vom Board verschwunden“ schließt nur eigene; der Link in den Helpdesk nur zu Tickets,
  die das Konto sieht.

## Stufen

| Stufe | Was | Aufwand | Status |
|---|---|---|---|
| 1 | Core: Unternehmen (`Company`, Kurzzeichen, Farbe, Portal-Adresse, Absender), Zugehörigkeit über Konten oder Gruppen (`*` = alle), Wahl im **Menü am Profilbild** (mit „Alle“ ab zwei; Farbpunkt am Profilbild), `company_scoped` und Basis `CompanyOwned` — `/api/db`, MCP, Sicherung, Zusatzfelder, Rückverweise filtern; Kopf `X-Company` für Schlüssel und MCP; eigene Tabellen „je Unternehmen“; Einstellungen → Unternehmen. Ein Unternehmen = alles wie heute | 1–1½ Wochen | ✅ |
| 2 | CRM: Organisation, Kontakte, Leads und Chronik tragen ihr Unternehmen; Kundenkartei **gemeinsam oder getrennt** (CRM → Einstellungen → Allgemein, Schalter ohne Datenumbau); Stand je Unternehmen in `OrganizationState` (Status, Quelle, zuständig, Ansprechpartner, zuletzt kontaktiert), Eigentümer-Stand bleibt an der Organisation; Karte „Status je Unternehmen“ unter „Alle“; Leads gleichen nur den Stand ihres Unternehmens ab; `crm_nocodb_import --unternehmen`; Core: `Table.company_filter`, `computed`, `on_update` | 1 Woche | ✅ (26.10.2026) |
| 3 | Tickets (samt Verlauf, Anhängen, Webformularen), Projekte (Support-Projekt je Organisation **und** Unternehmen), Leistungen, Kampagnen (Formular-Hooks, Herkunft) je Unternehmen; **Produkte bleiben gemeinsam** (ein Katalog `P{n}` für alle); Deck und Helpdesk mit Einstellung „Unternehmen“; Übernahmen mit `--unternehmen`; das Unternehmen eines Datensatzes ist nach dem Anlegen fest | 1 Woche | ✅ (27.10.2026) |
| 4 | Kunden-Portal je Unternehmen: Zugang, Einladung und Registrierung gehören einem Unternehmen; Anliegen, Projekte, Leistungen, Rechnungen, Ansprechpartner und KI („Antworten für Kunden“ je Unternehmen) nur aus diesem; Adresse (Host → Unternehmen), Logo, Farbe, Absender und Links in Mails je Unternehmen — [unten](#stufe-4-kunden-portal-je-unternehmen) | 3–4 Tage | ✅ (27.10.2026) |
| P | [Anmelden im Portal mit Code](#anmelden-im-portal-mit-code): erst E-Mail, dann Passwort oder Code per Mail; Einstellung je Unternehmen (`portal_code_login`) — für Kunden-Portal 0.5 | 1 Tag | ✅ (27.10.2026) |
| 5 | [ERPNext je Unternehmen](#stufe-5-erpnext-je-unternehmen): Company je Unternehmen (wählen oder anlegen), Rechnungen, offene Posten, PDF, Portal und Leistungen je Company; ein Customer je Organisation für alle — [Buchhaltung 0.1.1](../../module/erpnext/roadmap/v0-1-1/index.md) | 3–4 Tage | ✅ (27.10.2026) |
| S | [Sicherheits-Review vom 27.10.2026](#sicherheits-review-vom-27102026): Unternehmen frisch angemeldet, Portal-Adresse nur aus `ALLOWED_HOSTS`, OIDC und Portal-Adresse, Passwort vergessen; die Rahmen-Regel im Betrieb auf Debian ist ein Punkt in [1.3.8](../v1-3-8/index.md#seiten-die-nie-eingebettet-werden) | 1 Tag | ✅ (27.10.2026) |
| 6 | [Nummern mit Kurzzeichen, Einstellungen der Module je Unternehmen (Fristen), Feld `company` am Ereignisspeicher und KPI je Unternehmen, Deck-Boards und Helpdesk-Verbindungen je Unternehmen, Sicherheits-Review](#stufe-6-nummern-einstellungen-kennzahlen-je-unternehmen) | 4–5 Tage | ✅ (28.10.2026) |
