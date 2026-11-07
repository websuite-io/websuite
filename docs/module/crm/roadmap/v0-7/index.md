# CRM 0.7 — Telefonie und Terminbuchung

**Status:** ○ geplant. Gewünscht am 20.10.2026. Braucht Core 1.3 (Verbindungen, Webhooks für
Module). Beides sind **Erweiterungen** des CRM, keine eigenen Module
([Eigenes Modul oder nur Backend](../../../../roadmap/v1-3/anbieter.md#eigenes-modul-oder-nur-backend)).

## Neu in dieser Version

- **Neu:** **Gespräche:** Opening, Setting, Closing und Kundenmeetings halten Sie an der Organisation fest – mit Datum, Dauer, Ort oder Link, Teilnehmern, Notizen, Ergebnis und nächstem Schritt. Jedes Gespräch steht auch in der Chronik.
- **Neu:** **Vorlagen für Notizen:** Je Art eine Gliederung oder Checkliste, die beim Anlegen schon in den Notizen steht – mit Organisation, Ansprechpartner und Datum eingesetzt. Vorlagen verwalten Admins unter CRM → Einstellungen → Gespräche.
- **Neu:** **Transkripte und Aufnahmen:** Transkripte (txt, vtt, srt, md, docx, pdf) und Aufnahmen (mp4, webm, m4a, mp3) hängen am Gespräch. Aufnahmen spielen Sie im Browser ab, Transkripte durchsuchen Sie mit markierten Treffern.
- **Neu:** **Alle Gespräche:** Eine eigene Seite in der Seitenleiste des CRM, gefiltert nach Art, Zeitraum und Teammitglied, mit Suche in Notizen und Transkripten.
- **Neu:** **Status nach dem Gespräch:** Nach einem Closing schlägt das CRM vor, die Organisation auf „Kunde“ zu setzen – gesetzt wird nur, wenn Sie es bestätigen.

### Backend

- **Neu:** **Ablage im Kundenordner:** Hat die Organisation einen Nextcloud-Ordner, liegen die Dateien dort unter „Gespräche“, sonst auf dem Server; Grenze je Datei einstellbar (Voreinstellung 500 MB).
- **Neu:** **Für KI-Assistenten:** Gespräche auflisten, lesen und anlegen über MCP.
- **Behoben:** **Demo:** Demo-Konten erreichen Einstellungen, die nur mit Sitzung gehen, auch dann nicht mehr, wenn sie unter einem Modul liegen.

## Eine Liste statt Leads

Gewünscht am 26.10.2026: Ein Lead ist eine Organisation mit einem Status. Status, Quelle und
Zuständige wandern an die Organisation, Lead-Liste und Organisationsliste werden eine. Plan,
Regeln zum Zusammenführen und was andere Module trifft: [Eine Liste statt Leads](organisationen.md).

| Punkt | Aufwand | Status |
|---|---|---|
| [Organisationen mit Status statt Leads](organisationen.md) | 5 Tage | 🚧 Stufe 1 und 2 ✅ 26.10.2026 |

## Nextcloud-Ordner an der Organisation

Gewünscht am 26.10.2026: An jedem Kunden im CRM lässt sich ein Nextcloud-Ordner hinterlegen —
Ablage für Dateien des Kunden; die Tickets legen Anhänge aus dem Portal dort in **Inbox** ab
([Ticket 0.3](../../../tickets/roadmap/v0-3/index.md#anhänge-in-den-kundenordner-deck-02)).
Als Erweiterung `crm.nextcloud`, abschaltbar.

| Punkt | Aufwand | Status |
|---|---|---|
| Feld „Nextcloud-Ordner“ an der Organisation (Pfad in der Nextcloud der Verbindung `nextcloud`), Prüfen per WebDAV (Punkt mit Tooltip), „In Nextcloud öffnen“, auf Wunsch anlegen; Pfad ohne `..`, Steuerzeichen, `\\`; setzen und anlegen nur Admins, unter einem Wurzelordner (CRM → Einstellungen → Nextcloud, z.B. `/Kunden`) | ½ Tag | ✅ |
| Für andere Module über `crm/public` lesbar (`organization_folder`, Register `register_folder_provider`), ohne dass sie die Erweiterung kennen | Stunden | ✅ |

Erledigt: 26.10.2026 (`crm.nextcloud` 0.1.0, Beta). Die Verbindungsart `nextcloud` melden CRM und Deck
mit denselben Feldern an — eine Verbindung für beide. WebDAV steckt in beiden Erweiterungen
(eine darf nicht aus der anderen importieren); Kandidat für einen gemeinsamen Client im Core.

## Gespräche

Gewünscht am 28.10.2026: Notizen zu Opening, Setting, Closing und Kundenmeetings, mit Transkripten,
Videoaufnahmen und Vorlagen. Als Erweiterung `crm.gespraeche`, abschaltbar. Plan, Entscheidungen
und was offen ist: [Gespräche](gespraeche.md).

| Punkt | Aufwand | Status |
|---|---|---|
| [Gespräche mit Arten, Notizen, Chronik und Status-Vorschlag](gespraeche.md#was-gebaut-ist) | 1 Tag | ✅ |
| [Vorlagen je Art mit Platzhaltern](gespraeche.md#was-gebaut-ist) | ½ Tag | ✅ |
| [Transkripte und Aufnahmen: Text auslesen, Nextcloud oder Server, Abspielen](gespraeche.md#was-gebaut-ist) | 1 Tag | ✅ |
| [KI „Zusammenfassen“ am Transkript](gespraeche.md#offen) | ½ Tag | ○ |

Erledigt: 28.10.2026 (`crm.gespraeche` 0.1.0, Beta) — bis auf die KI.

## Terminbuchung

Kunden und Interessenten buchen selbst einen Termin, etwa ein Erstgespräch aus einer Kampagne
oder der Testversion. Die Buchungsseite kommt von einem Anbieter, die WebSuite macht daraus
einen Lead oder eine Aktivität im CRM. Zwei Anbieter, wie bei Tickets Deck und Helpdesk:

| Anbieter | Wie | Wann |
|---|---|---|
| **Nextcloud-Termine** (Appointments im Nextcloud-Kalender) | kein zusätzlicher Dienst; die WebSuite holt neue Buchungen über CalDAV ab | einfache Erstgespräche |
| **Cal.com** (AGPL, selbst gehostet über Libre Workspace) | Webhook `BOOKING_CREATED` an die WebSuite; Cal.com liest freie Zeiten aus dem Nextcloud-Kalender (CalDAV) | Formularfragen, mehrere Mitarbeiter, Kampagnen über UTM. Braucht 1–2 GB RAM (Next.js, PostgreSQL) |

| Punkt | Aufwand | Status |
|---|---|---|
| Erweiterung `crm.termine`: Buchung → Lead oder Aktivität (Name, Mail, Firma, Antworten), Kampagne aus UTM | 1 Tag | ○ |
| Anbieter Cal.com: Webhook mit Signatur, Verbindung, Einrichtung über Libre Workspace | 1 Tag | ○ |
| Anbieter Nextcloud-Termine: neue Buchungen per CalDAV holen (Zeitplan) | 1 Tag | ○ |
| Link „Erstgespräch buchen“ in Testversion und Kunden-Portal; Kachel „Termine“ öffnet den Anbieter | ½ Tag | ○ |

## Telefonie

| Punkt | Aufwand | Status |
|---|---|---|
| Anruf per Klick aus dem CRM über Sipgate oder Placetel (API), später Asterisk | 1½ Tage | ○ |
| Anrufliste mit Dauer automatisch am Kontakt (Webhook des Anbieters), Zuordnung über die Nummer | 1½ Tage | ○ |
| Skript daneben wie bei Anrufen heute | ½ Tag | ○ |

## Funktionen als Erweiterungen

Gewünscht am 21. Oktober 2026 ([Grundsatz](../../../../konzept/erweiterungen.md)): Was nicht jeder Kunde braucht, wird eine Erweiterung, die man in den Einstellungen des Moduls abschaltet. Geprüft am selben Tag; die Core-Voraussetzungen (eigene Seiten, `depends_on` für Erweiterungen) stehen seit [Core 1.3](../../../../roadmap/v1-3/index.md#erweiterungen-im-modul).

| Punkt | Aufwand | Status |
|---|---|---|
| Vorarbeit: `split_phone` nach `phone.py`, Statuswechsel als Signal `lead_status_changed` statt direktem Aufruf von NocoDB | Stunden | ✅ 21.10.2026 |
| Einträge der Seitenleiste über `sideGroups` ([Core 1.3.2](../../../../roadmap/v1-3-2/index.md#seitenleiste-für-erweiterungen)); die NocoDB-Tabellen nutzen es schon | ½ Tag | ✅ 21.10.2026 |
| **`crm.nocodb`**: Import, Zeitplan, Zurückschreiben, Webhook, gespiegelte Tabellen samt Seiten (`/crm/nocodb/…`). Tabellen `crm_externalrecord`, `crm_externallink`, `crm_externaltable` ziehen mit `SeparateDatabaseAndState` und festem `db_table` um, ohne Daten zu bewegen; `external_id`/`synced_at` bleiben im Modul (auch Frappe nutzt sie). Der Haken für [Ticket 0.4](../../../tickets/roadmap/v0-4/index.md) kommt als Anbieter in `public/` | 2–3 Tage | ✅ 22.10.2026 — mit den echten Entwicklungsdaten geprüft (179 Datensätze, 43 Verknüpfungen, 10 Tabellen vor und nach dem Umzug), Oberfläche an und aus; der Haken für Ticket 0.4 folgt mit Ticket 0.4 |
| **`crm.anrufe`** (zusammen mit der Telefonie oben): Anrufliste, Anruf-Ansicht, Anrufarten, Skript daneben. Braucht `depends_on: ["scripts"]` in der Erweiterung - dann braucht das CRM selbst „Skript üben“ nicht mehr. Die Felder der Anrufe an `Activity` bleiben (Chronik) | 2 Tage | ✅ 22.10.2026 |
| **`crm.handy`**: die Lead-Liste fürs Handy (`/crm/handy`), mit den Anrufen | Stunden | ✅ 22.10.2026 |
| CRM ohne „Skript üben“ auch in den Daten: `Activity.script` ohne Fremdschlüssel auf `scripts.Script`, die Migrationskette des CRM von `scripts` lösen; danach `depends_on` des Moduls leer | ½–1 Tag | ○ |

Bleibt im Modul: Organisationen, Kontakte, Leads, Chronik, Telefonnummern, Ereignisse, MCP, die Plätze für Erweiterungen.

✅ **Erledigt** (22.10.2026): **`crm.anrufe`** — Endpunkte (`/api/crm/anrufe/calls`, `…/call-types`,
vorher `/api/crm/calls`), `calls.py`, die Tabelle `crm_call_types` in `/api/db`, Anrufansicht,
Anrufarten und die Wahl des Skripts je Anrufart. Ins CRM kamen die Plätze `crm.leads.actions`
(„Anrufe starten“) und `crm.settings.account`; „Mit Skript“ steht im vorhandenen `crm.lead.actions`.
Die Anrufarten (`crm_calltype`) bleiben als Tabelle im Modul — `Activity.call_type` zeigt auf sie,
ein Modell der Erweiterung dürfte das nicht —, ebenso die Felder eines Anrufs an `Activity` und die
Zuordnung Skript je Anrufart in den Einstellungen des CRM (sonst gingen vorhandene verloren).
**`crm.handy`** — Seite und Eintrag in der Seitenleiste (`sideGroups`). Das CRM importiert nichts
mehr aus „Skript üben“; `depends_on` des Moduls bleibt bis zum Punkt oben. Geprüft: `test_anrufe.py`
(auch „aus heißt aus“), im Browser beide Erweiterungen an und aus (Knöpfe, Seitenleiste, Seiten,
Einstellungen; aus: weg, Schnittstelle 404). Dabei gefunden: Texte einer Erweiterung müssen unter
ihrer Kennung stehen (`crm.anrufe.…`), sonst meldet sie sich nicht an — der Test dafür
(`realModules.test.ts`) prüfte die Erweiterungen gar nicht und tut es jetzt.

## Liste der Leads

Gelernt am 25.10.2026 aus dem Dashboard von „Kaufsignale“
([Core 1.3.2](../../../../roadmap/v1-3-2/index.md#kennzahlen-und-alle-anzeigen-in-widgets)): eine Zeile
je Lead mit Logo, Name und darunter Branche, das wichtigste Merkmal als Chip, die letzte Änderung
relativ („vor 2 Tagen“), Aktionen im Menü „…“ ganz rechts. Dazu Widgets „Neue Leads“ mit Trend
(Baustein Kennzahl) und „Leads nach Phase“ als Balken.

| Punkt | Aufwand | Status |
|---|---|---|
| Zeilen der Lead-Liste wie oben, am Handy zweizeilig | ½ Tag | ○ |
| Widget „Leads“ mit Trend: offene Leads, darunter die neuen der letzten 7 Tage gegenüber der Woche davor (Baustein Kennzahl) | 1–2 Stunden | ✅ 25.10.2026 |

## Nummern nach dem ID-Schema

Entschieden am 25.10.2026: Organisation aus NocoDB, Projekt über alle mit Produkt, Ticket nur an einem Projekt — [Plan](nummern.md).
