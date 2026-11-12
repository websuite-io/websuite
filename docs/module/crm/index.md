# CRM

**Aktuelle Version:** v0.9.0 (Beta)

**Status:** ✅ in Betrieb · braucht Core `>=1.0,<2.0` · `modules/crm/`, im Produkt `products/websuite/product.json`

Ein zweiter Hauptbereich neben den Skripten: Organisationen mit ihrem Status in der Pipeline
(„Lead“, Quali-Call … Kunde), Kontakte, ihre Chronik und eine Anrufansicht, in der das Telefonskript Abschnitt für Abschnitt mitläuft.
Am Handy wird über den `tel:`-Link gewählt, der Desktop führt das Gespräch. Der Abgleich
mit NocoDB kommt mit [CRM 0.3](roadmap/v0-3/index.md).

**NocoDB ist seit dem 21.10.2026 eine Erweiterung** (`crm.nocodb`, [Grundsatz](../../konzept/erweiterungen.md)):
Import, Abgleich, Zurückschreiben, die gespiegelten Tabellen mit ihren Seiten und „Aus NocoDB“ an
der Organisation. Wer NocoDB nicht nutzt, schaltet sie unter CRM → Einstellungen ab; das CRM
läuft ohne sie. Adressen, Einstellungsdateien und Tabellen sind dieselben wie vorher.

| Seite | Inhalt |
|---|---|
| [So geht’s](hilfe.md) | Für Nutzer: von Excel ins CRM, Dubletten, Wiedervorlagen, viele auf einmal ändern |
| [Roadmap](roadmap/index.md) | Versionen des Moduls; zuletzt [0.9](roadmap/v0-9/index.md): ohne Lead-Modell |
| [Telefonnummern](telefonnummern.md) | Wie eine Nummer gespeichert, gewählt und angezeigt wird |
| [Funktionsliste](roadmap/funktionsliste.md) | Der ursprüngliche Plan: 27 Punkte nach Aufwand, mit Dateien |

## Gemeinsame Daten

Das CRM ist das erste Modul, dessen Daten **allen angemeldeten Konten** gehören: jedes
sieht und bearbeitet dieselben Organisationen und Kontakte. Die Tabellen sind dafür
mit `scope="shared"` angemeldet ([Datenmodell](../../backend/datenmodell.md)). Skripte
bleiben beim Konto — in der Anrufansicht sieht jede nur ihre eigenen.

- `user_id` heisst hier **„angelegt von“**. Wird ein Konto gelöscht, bleiben seine Zeilen
  stehen; nur dieses Feld wird leer.
- Eine Organisation kann einem Konto **zugeteilt** sein (`assigned_to_id`).
- In der **Sicherung** stehen die CRM-Tabellen ganz. Beim Einlesen kommt nur dazu, was
  fehlt; „Alles ersetzen“ löscht keine CRM-Daten, denn sie gehören nicht einem Konto.

## Die Tabellen

| Tabelle | Inhalt | Kennung |
|---|---|---|
| `crm_organizations` | Firma, Verein, Behörde: Branche, Anschrift, Telefon, Website, Notizen; **Status**, Quelle, zugeteilt an, zuletzt kontaktiert, Ansprechpartner (`contact_id`) | `O12` |
| `crm_contacts` | Person einer Organisation: Name, Rolle, Telefon, E-Mail, LinkedIn; „E-Mail unbestätigt“ (`email_unconfirmed`, aus dem Kunden-Portal – ordnet keine Mails und Formulare zu, bis das Team sie bestätigt) | `O12M3` |
| `crm_activities` | Chronik: Anruf, E-Mail, Notiz, Statuswechsel, Änderung, angelegt, erledigte Wiedervorlage, zusammengeführt | `O12KH4` |
| `crm_followups` | Wiedervorlagen (seit 0.8): Organisation, Kontakt, Art, fällig am, zuständig, erledigt | — |
| `crm_external_tables` | Die übrigen NocoDB-Tabellen der Base: Name, Spalten, Anzahl Zeilen — nur lesen | — |
| `crm_external_records` | Deren Zeilen mit allen Feldern — nur lesen | — |
| `crm_external_links` | Welche dieser Zeilen an welcher Organisation hängt, mit der Person (`contact_id`) — nur lesen | — |

**Zwei Kennungen.** Der Primärschlüssel ist eine UUID wie überall. Dazu trägt jede Zeile,
für die das [ID-Schema](roadmap/funktionsliste.md#allgemeine-verlinkungen-und-id-regeln)
ein Kürzel kennt, eine lesbare `display_id`. Sie wird beim ersten Speichern vergeben und
nie geändert. `O{n}` zählt über alle Organisationen, `M{n}` und `KH{n}` je Organisation.

**Ohne Leads (seit CRM 0.9).** Ein Lead ist eine Organisation im Status „Lead“; ein eigenes
Lead-Modell gibt es nicht mehr ([Eine Liste statt Leads](roadmap/v0-7/organisationen.md)). Alte
Lead-Kennungen stehen in `LeadAlias` und führen zur Organisation, in der der Lead aufging
(`/crm/lead/<id>`, `GET /api/crm/lead-aliases/<id>`, `public.organization_for_lead`).

**Abgleich.** `external_id`, `updated_at` und `synced_at` stehen an jeder Tabelle; der
[Import aus NocoDB](#import-aus-nocodb) nutzt sie.

**Status einer Organisation**: Lead · Quali-Call · Quali-Call FollowUP · Mehrwert-Call · Mehrwert-Call
FollowUP · Closing-Call · Closing-Call
FollowUP · Kunde · Unqualifizierte · Gekündigt · Doppelt · Defekt · Zulieferer/Geschäftspartner.

## Die Chronik schreibt sich selbst

Anrufe, E-Mails und Notizen hält die Oberfläche fest. Alles andere schreibt der Server
([`signals.py`](../../../modules/crm/backend/signals.py)), egal von wo geändert wird —
Liste, Detailansicht, Admin:

- **angelegt** — eine neue Organisation, ein Kontakt;
- **Statuswechsel** — mit vorher und nachher;
- **Änderung** — welche Felder, von was zu was;
- ein **Anruf** setzt „zuletzt kontaktiert“ an der Organisation.

Autor ist, wer gerade schreibt — nicht, wer die Zeile angelegt hat.

## Die Seiten

| Adresse | Was |
|---|---|
| `/crm` | **Organisationen**: eine Liste mit Status, Ansprechpartner, zugeteilt, zuletzt kontaktiert; Suche, Filter, Sortierung, Spalten wählen, Mehrfachauswahl für Status und Zuteilung, Blättern. Der Filter steht in der Adresse; in der Seitenleiste „Leads“ (`?status=offen`) und „Kunden“ (`?status=kunde`) mit Zahl. `/crm/organisationen` leitet hierher. |
| `/crm/organisationen` | Organisationen suchen und anlegen |
| `/crm/organisation/<id>` | Oben Status, Ansprechpartner, zugeteilt, Quelle, zuletzt kontaktiert; Stammdaten, Kontakte, die ganze **Chronik** und je Person **„Aus NocoDB“**; „Mit Skript“ anrufen |
| `/crm/kontakt/<id>` | Kontaktdaten, Organisation mit Status, Chronik der Person; bei einer unbestätigten Adresse aus dem Portal ein gelber Punkt und „Adresse bestätigen“ |
| `/crm/lead/<id>` | alte Adresse: leitet auf die Organisation weiter, in der der Lead aufging (`LeadAlias`) |
| `/crm/anrufen` | Erweiterung **Anrufe** (`crm.anrufe`): **Anrufen** als Runde: die Liste mit ihrem Filter (oder `?organisation=<id>`), je Organisation Anruftyp → erreicht? (sonst Grund: Mailbox, besetzt, falsche Nummer, später) → Skript des Typs → Abschluss mit dem Status aus dem Ergebnis → nächste Organisation |
| `/crm/lead/<id>/anruf` | (`crm.anrufe`) alte Adresse: führt über `/crm/lead/<id>` zur Organisation |
| `/crm/handy` | Erweiterung **Handy-Liste** (`crm.handy`): Organisationen in offenen Status („Leads“), am längsten nicht angerufen zuerst, grosser `tel:`-Knopf |
| `/crm/nocodb/<tabelle>` | **Jede weitere NocoDB-Tabelle** (Sales, Projekte, Abos, Tickets, Produkte, Mitarbeiter, Server …) als eigene Seite, Gruppe „NocoDB“ in der Seitenleiste mit Anzahl: alle Zeilen mit den Spalten von NocoDB, Suche über alle Felder; ein Klick zeigt die Zeile ganz und die Personen, an denen sie hängt. Leere Tabellen erscheinen auch. Die Haupttabelle „Organisationen“ sind die Organisationen und Kontakte selbst. |
| `/crm/gespraeche` | Erweiterung **Gespräche** (`crm.gespraeche`): alle Gespräche, Filter nach Art, Zeitraum und Teammitglied, Suche in Notizen und Transkripten; `?organisation=<id>` für eine Organisation |
| `/crm/gespraeche/<id>` | (`crm.gespraeche`) ein Gespräch: Notizen, Ergebnis, Aufnahmen zum Abspielen, Transkripte mit Suche, Dateien |
| `/crm/einstellungen` | **Einstellungen** je Konto: Webseite der Organisation anzeigen, Skript je Anruftyp (`crm.anrufe`). Für Admins: welche Erweiterungen laufen, Anruftypen mit Ergebnis → Status (`crm.anrufe`), NocoDB (`crm.nocodb`: (Verbindung, Tabellen, Zuordnung, Abgleich, Zeitplan, Zurückschreiben, Webhook) |

Die Webseite steht in einem `iframe` mit `sandbox`. Viele Seiten verbieten das Einbetten
(`X-Frame-Options`, `frame-ancestors`); dann bleibt der Rahmen leer, und „In neuem Tab
öffnen“ führt hin.

Gefiltert, sortiert und geblättert wird am Server; alle Listen nutzen die
[Datentabelle](../../frontend/datentabelle.md) des Core. Die Chronik ist mit `Marker` gezeichnet,
Ladezustände mit `Skeleton`, Formulare als `Sheet`.

**Plätze für andere Module.** Die Seite einer Organisation bietet den Platz
`crm.organization` an (Props: `organizationId`) — dort stehen etwa die
[Tickets](../tickets/index.md). Das CRM kennt die Module nicht, die ihn füllen
([Beiträge zu Seiten anderer Module](../../frontend/module.md)).

## Verhältnis zum Skript-Modul

Die Anrufansicht (Erweiterung `crm.anrufe`) nutzt Skripte über [`modules/scripts/public/`](../../../modules/scripts/public/index.ts)
— `scripts` steht dafür im `depends_on` der Erweiterung. Der Code des CRM selbst importiert nichts
mehr aus „Skript üben“; `depends_on: ["scripts"]` des Moduls bleibt vorerst, weil `Activity.script`
auf die Skripte zeigt und die Migrationen des CRM bei `scripts` beginnen (Punkt in
[CRM 0.7](roadmap/v0-7/index.md#funktionen-als-erweiterungen)). Geholt werden der Baum (`buildTree`,
`continuationsFrom`, `initialPath`) und zwei Ladefunktionen (`listPhoneScripts`,
`loadScriptTree`); angeboten werden nur Skripte der Sorte **Telefon**. Bewertet wird nichts:
am Ende steht ein Gespräch in der Chronik, mit dem gegangenen Weg (`path`) und freien
Antworten (`answers`), nicht ein Übungsfortschritt.

## Import aus NocoDB

Eingerichtet wird unter **Einstellungen** im CRM, Abschnitt „NocoDB“ (nur Admins): eine
Verbindung aus dem Core wählen ([Verbindungen](../../backend/verbindungen.md)), die Base,
**„Tabellen aktualisieren“**, je Tabelle übernehmen an/aus, Name im CRM, Seitenleiste, und welche
Tabelle die **Personen** sind; die **Zuordnung** ihrer Spalten zu den Feldern des CRM und ihrer
Status zu denen des CRM; dann **„Jetzt abgleichen“** — läuft im Hintergrund, mit Bericht. Die
Tabelle unten ist die Vorgabe der Zuordnung.
Plan und Stand: [NocoDB über die Einstellungen](roadmap/v0-3/nocodb-einstellungen.md).

Von Hand geht es weiter:

```sh
.venv/bin/python core/backend/manage.py crm_nocodb_import --user <name> [--dry-run]
```

Holt alle Zeilen einer NocoDB-Tabelle, in der jede Zeile eine Person bei einer Firma ist (etwa
eine Tabelle „Organisationen“). Aus jeder Zeile werden Organisation (eine je
Firmenname) und Kontakt; Status und Herkunft gehen an die Organisation (seit CRM 0.9 ohne Lead):

| NocoDB | CRM |
|---|---|
| `Organisation` (sonst `Name`) | Organisation: Name |
| `Branche`, `Ort`, `Webseite`, `E-Mail (Allgemein)`, `Straße & Hausnummer`, `PLZ` | Organisation |
| `Name` | Kontakt: Vorname (erstes Wort), Nachname (Rest) |
| `Position`, `E-Mail (Persönlich)`, `Nummer`, `LinkedIn URL` | Kontakt: Rolle, E-Mail, Telefon, LinkedIn |
| `Status - Vertrieb`, `Herkunft` | Organisation: Status, Quelle – über alle ihre Zeilen der am weitesten gekommene (Regel aus [Eine Liste statt Leads](roadmap/v0-7/organisationen.md#zusammenführen)) |
| `Notizen` | Kontakt: Notizen |

- **Zugang** aus der gewählten Verbindung des Core; das CRM speichert nur deren `id`
  (`DATA_DIR/crm_nocodb.json`). Ohne gewählte Verbindung gilt als Rückfall die Umgebung:
  `MODULSTACK_NOCODB_URL` (nur `https://`), `MODULSTACK_NOCODB_TOKEN`,
  `MODULSTACK_CRM_NOCODB_TABLE`, optional `MODULSTACK_CRM_NOCODB_VIEW`.
- **Ein zweiter Lauf** legt nichts doppelt an (`external_id` des Kontakts = Id der Zeile, die
  Zeilen stehen an der Organisation) und übernimmt nur, was sich in NocoDB seitdem geändert hat.
  Den Status übernimmt er nur, wenn er im CRM noch der ist, den die Zeilen beim letzten Lauf
  ergaben; wurde er auch im CRM geändert, ist das ein **Konflikt**: er bleibt, wie er ist, und
  steht im Bericht. Ebenso für eine Person, die in beiden geändert wurde.
- Telefonnummern werden in Land und Rufnummer zerlegt, die Vorwahl bleibt leer. Was sich
  nicht deuten lässt, bleibt leer und wird gezählt.
- Kein „angelegt“ in der Chronik für importierte Zeilen.
- **Die ganze Zeile** steht an der Organisation (`external_data.rows`, eine je Person): alle gefüllten Felder,
  auch die, die das CRM nicht als eigenes Feld führt (KontaktID, TAG, Lexware, Nortdata …).
  Sie kommt bei jedem Lauf neu, auch bei einem Konflikt.
- **Die übrigen Tabellen der Base** (Sales, Projekte, Abos, Tickets, Produkte, Mitarbeiter,
  Kontakthistorie …) werden gespiegelt (`crm_external_records`, nur lesen) und über ihre
  Verknüpfung an die Organisation und ihre Person gehängt (`crm_external_links`): direkt, wenn sie auf die
  Haupttabelle zeigen, eine Stufe weiter über „gehört zu“ (Ticket → Projekt → Person).
  Verschwindet ein Datensatz in NocoDB, verschwindet er auch hier. In der Sicherung stehen die
  gespiegelten Tabellen, Datensätze und Zuordnungen (Stand 30.10.2026), damit das Team sie auch ohne
  NocoDB wieder hat; eingelesen wird nur, was fehlt, und nur von einem Administrator. Die Zugangsdaten
  bleiben in der Verbindung des Core und kommen nie mit. Der nächste Lauf gleicht wieder an NocoDB an.
- Angezeigt wird beides unter **„Aus NocoDB“** auf der Seite der Organisation.
- **Zurückschreiben** (wenn eingeschaltet): ein neuer Status der Organisation geht in alle ihre
  Zeilen – nur der Stand ihres Eigentümers, nicht während des Imports. Zeitplan und Einstellungen:
  [CRM 0.3](roadmap/v0-3/index.md).

## Zusatzfelder

Seit 26.10.2026 sind Organisationen und Kontakte **anpassbar**: Admins legen unter Einstellungen →
Zusatzfelder eigene Felder an (Kundennummer, Umsatzklasse, Vertrag bis …). Sie stehen auf der Seite
in der Karte „Weitere Angaben“, im Formular und als Spalte und Filter in der Liste — Baustein des Core,
[Core 1.3.4](../../roadmap/v1-3-4/index.md#zusatzfelder--gebaut-am-26102026).

## Erweiterungen

| Erweiterung | Was sie tut |
|---|---|
| **Anrufe** (`crm.anrufe`, 0.2.0) | Organisationen der Reihe nach anrufen (`/crm/anrufen`), das Telefonskript daneben, Anrufarten mit dem Status aus einem Ergebnis; „Anrufe starten“ über der Liste, „Mit Skript“ an der Organisation, Skript je Anrufart und Anrufarten in den Einstellungen. Braucht „Skript üben“. Die Anrufarten und die Felder eines Anrufs bleiben im CRM (die Chronik zeigt sie); die Anrufarten stehen in der Sicherung (eingelesen nur, was nach Kennung und Name fehlt, nur von einem Administrator); aus sind Endpunkte (`/api/crm/anrufe`), Anrufarten in `/api/db` und in der Sicherung und die Oberfläche weg |
| **Handy-Liste** (`crm.handy`, 0.1.0) | Organisationen in offenen Status als schlanke Liste fürs Handy mit Anruf-Knopf (`/crm/handy`), Eintrag in der Seitenleiste |
| **NocoDB** (`crm.nocodb`, 0.2.0) | Organisationen mit Status und Kontakte aus NocoDB einlesen, weitere Tabellen spiegeln, Status zurückschreiben – siehe [Import aus NocoDB](#import-aus-nocodb) |
| **Nextcloud-Ordner** (`crm.nextcloud`, 0.1.0, Beta) | An jeder Organisation ein Ordner in Nextcloud (Pfad), mit Punkt „vorhanden/fehlt“, „Anlegen“ und „In Nextcloud öffnen“; andere Module lesen ihn über `organization_folder` in `public/` (Tickets legen dort Anhänge in `Inbox` ab); für KI-Chat und MCP das Werkzeug `crm_nextcloud_files` (was im Ordner liegt, nur Namen, seit 8.11.2026) – [CRM 0.7](roadmap/v0-7/index.md#nextcloud-ordner-an-der-organisation) |
| **Gespräche** (`crm.gespraeche`, 0.1.0, Beta) | Opening, Setting, Closing, Kundenmeetings an der Organisation – siehe [Gespräche](#gespräche) |
| **KI** (`crm.ki`, 0.1.0) | Vorschlag der KI an der E-Mail an eine Organisation (Platz `crm.email.assist`) – [KI 0.2](../ki/roadmap/v0-2/index.md) |
| **Frappe CRM** (`crm.frappe_crm`, 0.2.0, Beta) | Die WebSuite führt, Frappe CRM bekommt eine Kopie: Organisationen, Kontakte und je Organisation ein Deal mit ihrem Status (die Status der WebSuite sind die Pipeline); der Status eines Deals kommt zurück. Knöpfe „In Frappe CRM öffnen“ für Organisation und Deal an der Organisation. Einrichten unter CRM → Einstellungen – [CRM 0.6](roadmap/v0-6/index.md) |

Für Erweiterungen bietet das CRM die Plätze `crm.settings` (Admins), `crm.settings.account` (jedes
Konto), `crm.leads.actions` (über der Liste, Props: `search`), `crm.organization` und
`crm.organization.actions` (seit CRM 0.9 ohne `crm.lead` und `crm.lead.actions`); in `public/index.ts`
Status, Telefon, Einstellungen, `PhoneLink` und `StatusBadge`; in `public/` (Python) die Signale
`record_changed` (samt `changed_records`, `record_export`) und `organization_status_changed`,
`set_organization_status` und `write_organization_state`.

## Gespräche

Erweiterung `crm.gespraeche` (0.1.0, Beta), gebaut in [CRM 0.7](roadmap/v0-7/gespraeche.md).

- **An der Organisation** der Abschnitt „Gespräche“ (Platz `crm.organization`): die letzten fünf,
  „Gespräch anlegen“ im Sheet. Je Gespräch Art (Punkt in ihrer Farbe), Datum und Uhrzeit, Dauer,
  Ort oder Link, Kontakte der Organisation, Teilnehmer aus dem Team, Notizen, Ergebnis, nächster
  Schritt. In der Chronik steht eine Notiz „Gespräch: <Art>“.
- **Vorlagen** je Art: die Voreinstellung steht beim Anlegen mit eingesetzten Platzhaltern in den
  Notizen (`{organisation}`, `{ansprechpartner}`, `{kontakte}`, `{datum}`, `{uhrzeit}`, `{art}`,
  `{ich}`, `{teilnehmer}`); für alle Unternehmen oder für eines.
- **Status als Vorschlag:** eine Art kann einen Status vorschlagen (Closing → Kunde); gesetzt wird
  er nur mit Haken beim Speichern.
- **Dateien:** Transkripte (txt, vtt, srt, md, docx, pdf) und Aufnahmen (mp4, webm, m4a, mp3), Typ
  am Inhalt erkannt, Grenze je Datei einstellbar (500 MB). Der Text von Transkripten (nicht PDF) ist
  durchsuchbar. Mit Nextcloud-Ordner am Kunden (`crm.nextcloud`) liegen sie in
  `<Ordner>/Gespräche/<Datum> <Art>/`, sonst auf dem Server; ausgeliefert nie als Seite (`nosniff`,
  `sandbox`), Aufnahmen mit Byte-Ranges zum Spulen.
- **Einstellungen** (Admins): Arten (Name, Farbe, Reihenfolge, an/aus, Status-Vorschlag), Ablage,
  Grenze, Vorlagen.
- **Tabellen** (nur lesen in `/api/db`): `crm_gespraeche`, `crm_gespraeche_files`,
  `crm_gespraeche_templates`; geschrieben über `/api/crm/gespraeche`, Einstellungen über
  `/api/crm/gespraeche/einstellungen` (nur mit Sitzung). MCP: `gespraeche_list`, `gespraeche_get`,
  `gespraeche_create`. In der Sicherung mit lokalen Dateien; Dateien in Nextcloud als Verweis.

## Demo-Daten

```sh
.venv/bin/python core/backend/manage.py crm_demo --user <name>
```

Drei Organisationen in verschiedenen Status, fünf Kontakte samt Chronik, dazu
für das Konto das Telefonskript „Demo: Erstanruf“ mit Verzweigung. Ein zweiter Lauf legt
nichts doppelt an.
