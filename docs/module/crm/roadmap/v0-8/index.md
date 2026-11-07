# CRM 0.8 — saubere Daten, nichts vergessen

**Status:** ✅ fertig (28.10.2026) — aus [1.0](../v1-0/index.md) vorgezogen: Dubletten finden und
zusammenführen, Import aus Excel, CSV und vCard, Wiedervorlagen, breitere Massenänderung, Suche über
alle Module, CRM ohne das Modul Skript. Braucht Core [1.3.8](../../../../roadmap/v1-3-8/index.md)
(Import und Export einer Liste, Suche über alle Module, Meldungen an Konten, Hilfe-Verweis).
Das Entfernen des Lead-Modells, vorher als 0.8 geplant, kam mit [0.9](../v0-9/index.md).

## Neu in dieser Version

- **Neu:** **Dubletten finden:** Unter CRM → Dubletten sehen Sie Paare, die dieselbe Firma sein könnten – mit Punkten und Grund: gleiche E-Mail, gleicher Name ohne Rechtsform, gleiche Telefonnummer oder Domain. An der Organisation steht ein Hinweis, und schon beim Anlegen fragt das CRM nach, wenn es eine ähnliche gibt.
- **Neu:** **Zusammenführen:** Sie wählen, welche Organisation bleibt und je Feld den Wert. Kontakte, Chronik, Wiedervorlagen und alles aus anderen Apps (Tickets, Projekte, Leistungen, Gespräche, Kampagnen) ziehen mit; alte Links führen weiter zur bleibenden.
- **Neu:** **Von Excel ins CRM:** Organisationen und Ansprechpartner aus Excel, CSV oder vCard übernehmen – mit Zuordnung der Spalten, Dubletten-Prüfung und einem Probe-Lauf, der zeigt, welche Zeile warum nicht geht.
- **Neu:** **Export:** Die Liste mit Suche und Filter als Excel oder CSV herunterladen (mit dem Recht „Daten exportieren“).
- **Neu:** **Wiedervorlagen:** „Am Dienstag wieder anrufen“ an Organisation und Kontakt, mit Fälligkeit und Zuständigem. „Meine Wiedervorlagen“ zeigt überfällig, heute und später; am Morgen meldet die Glocke, was fällig ist; erledigt steht in der Chronik.
- **Neu:** **Viele auf einmal ändern:** Für die Auswahl Quelle, Art, Branche, Ort, Land oder ein Zusatzfeld setzen – oder alle löschen.
- **Neu:** **Suche oben:** Die Suche in der Kopfzeile findet Organisationen und Kontakte, auch über die Telefonnummer.
- **Neu:** **Demo:** Die Demo bringt Wiedervorlagen mit – überfällig, heute und später.
- **Neu:** **Hilfe:** Das „?“ oben führt zu „So geht’s“ – Von Excel ins CRM, Dubletten, Wiedervorlagen.
- **Geändert:** **Zusammenführen mit Sorgfalt:** Die Vorschau nennt, was verloren ginge und ob Kunden im Portal danach mehr sehen – beides bestätigen Sie eigens. Vor dem Zusammenführen fragt die App immer nach Ihrer Anmeldung.
- **Geändert:** **Zuständig** und **Wiedervorlagen** lassen sich nur Menschen aus dem Team des Unternehmens zuteilen, nie Kunden.

### Backend

- **Neu:** **Import für alle Module:** Der Core liest CSV, Excel und vCard ohne zusätzliche Bibliothek und schreibt über die Prüfungen des Moduls (`register_import`, `/api/imports`); jeder echte Lauf steht im Protokoll.
- **Neu:** **Für Programme:** Ereignis `crm.organization.merged`, Signal `organization_merged` und `resolve_organization` in `public/` für andere Module; MCP-Werkzeuge für Dubletten und Wiedervorlagen.
- **Geändert:** **Ohne Skript:** Das CRM läuft ohne das Modul Skript; das Anrufen mit Skript bringt die Erweiterung „Anrufe“. Ein Anruf verknüpft nur noch ein Skript, das man selbst sieht.

## Punkte

| Punkt | Aus | Status |
|---|---|---|
| [Dubletten finden](#dubletten-finden) — Liste mit Punktzahl, Hinweis an der Organisation und beim Anlegen, „keine Dublette“ | 1.0 | ✅ |
| [Zusammenführen](#zusammenführen) — Wahl je Feld, alle Fremdschlüssel ziehen mit, `OrganizationAlias`, Bestätigung, Bremse, frische Anmeldung bei großen Mengen | 1.0 | ✅ |
| [Import aus CSV, Excel und vCard](#import-und-export) über den Baustein des Core, Export der Liste | 1.0, Core 1.3.8 | ✅ |
| [Wiedervorlagen](#wiedervorlagen) — an Organisation und Kontakt, „Meine Wiedervorlagen“, Meldung am Morgen, erledigt in der Chronik | 1.0 | ✅ |
| [Massenänderung erweitern](#massenänderung) — Felder, Zusatzfelder, Löschen | 1.0 | ✅ |
| Gespeicherte Ansichten — kommen aus dem Core ([1.3.4](../../../../roadmap/v1-3-4/index.md)): Filter speichern, persönlich oder für alle; ODER in Filtern bleibt offen | 1.0 | ✅ (ohne ODER) |
| [Ohne Skript-Modul](#ohne-skript-modul) — `depends_on: scripts` aufgelöst | 1.0 (aus 0.7) | ✅ |
| Suche über alle Module (`register_search`) | Core 1.3.8 | ✅ |
| Nutzer-Hilfe [So geht’s](../../hilfe.md) mit „?“ je Seite | 1.0 | ✅ |
| [Sicherheits-Review vom 28.10.2026](#sicherheits-review-vom-28102026) — Zusammenführen, Dubletten, Import, Zuständige | — | ✅ |

Erledigt: 28.10.2026. Tests im Backend: `backend/test_saubere_daten.py` (Zusammenführen ohne
Verlust, Import mit fehlerhaften Zeilen, Wiedervorlagen über Zeitzonen, Unternehmen, Suche, ohne
Skript), im Core `platform/test_imports.py`; im Frontend `lib/cleanData.test.ts`, `api/imports.test.ts`.

## Dubletten finden

`backend/duplicates.py`: Schlüssel je Organisation — E-Mail (Organisation und Kontakte, 50 Punkte),
Name ohne Rechtsform und Füllwörter, Umlaute ausgeschrieben (50), Telefon als Ziffern (Organisation
und Kontakte, 40), Domain aus Website und E-Mail ohne `www.` und ohne Freemailer (40). Die Punkte
eines Paars addieren sich bis 100, vorgeschlagen wird ab 40 — eine Domain allein also, ein Name
allein auch; Gruppen mit mehr als acht Treffern je Schlüssel (die Zentrale einer Kette) zählen nicht.
Nur unter dem, was das Konto sieht (`base_queryset`), ohne Paare in `DuplicateDismissal`.
Die Schlüssel stehen an Organisation und Kontakt (`keys.py`, indiziert); der Hinweis und die Dubletten
einer Organisation fragen gezielt, nur die ganze Liste geht alle gespeicherten Schlüssel durch: mit den
Entwicklungsdaten (3307 Organisationen) 115 Paare.

`GET /api/crm/duplicates[?organization_id=]`, `POST …/duplicates/check` (Hinweis beim Anlegen),
`POST …/duplicates/dismiss`; MCP `crm_find_duplicates`.

## Zusammenführen

`backend/merge.py`, `POST /api/crm/merge/preview` und `POST /api/crm/merge` (`confirm: true`):

- **Felder** je Feld wählbar (Name, Art, Branche, Anschrift, Website, E-Mail, Telefon, Notizen,
  Status, Quelle, zuständig, Ansprechpartner, Zusatzfelder); ohne Wahl der Wert des Ziels, leer der
  der Quelle, beim Status der am weitesten gekommene (`rollup.score`); Notizen aneinander.
  Merkmale anderer Module und die NocoDB-Zeilen werden vereinigt.
- **Was mitzieht:** jeder Fremdschlüssel aller installierten Apps auf `crm.Organization` — das CRM
  fragt Djangos App-Liste und kennt die Module dafür nicht (kein Import aus fremdem `backend/`).
  Eins-zu-eins-Verweise, die das Ziel schon hat (Nextcloud-Ordner, Umami-Weg), bleiben beim Ziel;
  die Vorschau nennt, was entfällt. Zusatzfeld-Werte und Verweise auf die Quelle ziehen mit.
  Danach das Signal `public.organization_merged` für alles, was kein Fremdschlüssel ist.
- **Unternehmen:** Kontakte gehören danach dem Unternehmen des Ziels, Chronik und Leads bleiben in
  ihrem; der Stand eines anderen Unternehmens zieht als `OrganizationState` mit. Bei getrennter
  Kundenkartei nur innerhalb eines Unternehmens.
- **Danach:** `OrganizationAlias` (alte Kennung → Ziel; `/crm/organisation/<alt>` leitet weiter,
  `GET …/organizations/{id}/resolve`, `public.resolve_organization`), Eintrag „Zusammengeführt“ in
  der Chronik, Ereignis `crm.organization.merged`.
- **Sicherheit:** alle Beteiligten sichtbar und änderbar (sonst 404), höchstens zehn Quellen, Bremse
  120 je Stunde und Konto, immer frische Anmeldung (`require_recent_login`, für Demo-Konten also nie),
  eigener Router `/crm/merge` nur mit Sitzung. Über MCP gibt es kein Zusammenführen — rückgängig geht
  es nicht, und die Wahl je Feld gehört einem Menschen. Was geprüft wird, steht unter
  [Sicherheits-Review vom 28.10.2026](#sicherheits-review-vom-28102026).

## Sicherheits-Review vom 28.10.2026

✅ Siebte Runde (CRM 0.8, Import und Export im Core). Behoben, je mit Test
(`backend/test_saubere_daten.py`, `kundenportal/backend/test_merging.py`):

- **Zusammenführen prüft, was mitzieht** (`merge.plan`, Vorschau und Lauf gleich): je Art von Zeilen
  das Modul (an, für die Gruppen frei), die Rechte der Tabelle und dass das Konto jede Zeile sieht und
  ändern darf; keine Zeilen und kein Stand eines Unternehmens, zu dem das Konto nicht gehört. Sonst
  `blocked`, ohne Zahlen. Die Vorschau zählt nur, was das Konto sieht.
- **Nichts geht still verloren:** Eins-zu-eins-Verweise, die das Ziel schon hat (Nextcloud-Ordner,
  ERPNext-Verknüpfung, Umami-Weg), und Eindeutigkeiten, an denen eine Zeile scheitert, verlangen
  `confirm_loss`; Zugänge im Kunden-Portal bei Beteiligten `confirm_portal`. Neues Signal
  `public.organization_merge_check` für die Vorschau; das Kunden-Portal schreibt seine Kennungen als
  Text über `organization_merged` um (Zugänge, Einladungen, Ansprechpartner, Dokumente, Zählung der
  KI). ERPNext braucht keinen eigenen Empfänger: Verknüpfung und Rechnungen sind Fremdschlüssel.
- **Immer frisch angemeldet, nur mit Sitzung,** auf der Demo für Demo-Konten zu; die Beteiligten
  werden gesperrt (`select_for_update`), eine inzwischen zusammengeführte ergibt 409. Pflichtfelder
  und Prüfregeln gelten danach für das Ziel.
- **Dubletten gezielt:** Schlüssel gespeichert und indiziert (`keys.py`, Migration `0016` mit
  Nachfüllen); Hinweis beim Anlegen und Dubletten einer Organisation fragen nur nach ihren Schlüsseln,
  Bremse auf beiden Wegen, der Hinweis lädt nur beim Öffnen.
- **Import:** im Lauf keine Webhooks und Einträge „angelegt“ je Zeile (`signals.importing()`).
- **Zuständige und Wiedervorlagen** nur aus dem Team des Unternehmens (`companies.team_members`), nie
  Portal-Konten — im Import, am Stand, an der Wiedervorlage auf jedem Weg und bei der Meldung am Morgen.

**Erledigt:** 28.10.2026.

## Import und Export

Der Baustein steht im Core ([1.3.8](../../../../roadmap/v1-3-8/index.md#import-aus-csv-und-excel));
das CRM meldet `crm.organizations` an (`backend/importing.py`): eine Zeile ist eine Organisation mit
höchstens einem Ansprechpartner. Felder mit Vorschlag nach Spaltennamen (deutsch und englisch),
Telefon über `split_phone` (sonst Fehler der Zeile), Status als Schlüssel oder Name, Zuständige als
Benutzername oder E-Mail. Dubletten wie oben, auch innerhalb der Datei (das Verzeichnis lädt einmal je
Lauf, `session`). „Ergänzen“ füllt nur leere Felder und legt den Kontakt an, wenn es ihn dort noch
nicht gibt. Export: `exportTable` an der Liste, die Spalten mit lesbaren Überschriften.

## Wiedervorlagen

Modell `FollowUp` (Migration `0015`), Tabelle `crm_followups` über `/api/db` — je Unternehmen wie die
Chronik (`states.own_filter`), mit Sicherung. Erledigt (`done_at`) schreibt einen Eintrag
`followup` in die Chronik und merkt sich `done_by`. Zeitplan `crm.followups` (stündlich, ab 7 Uhr
einmal am Tag je Konto, `notify` mit `dedupe`): Zuständige, sonst wer sie angelegt hat. „Heute“ endet
um Mitternacht in der Zeitzone des Servers, in der Oberfläche in der des Browsers. MCP
`crm_list_followups`, `crm_create_followup`, `crm_complete_followup`.

## Massenänderung

Neben Status und Zuständigkeit: „Feld setzen …“ für Quelle, Art, Branche, Ort, Land und jedes
Zusatzfeld (Auswahl und Ja/Nein dienen als Markierung — eigene Tags hat das CRM nicht), und Löschen
mit Bestätigung. Geschrieben über `PATCH`/`DELETE /api/db/crm_organizations?id=in.(…)` mit
denselben Prüfungen wie ein einzelnes Speichern.

## Ohne Skript-Modul

`module.json` ohne `depends_on`. `Activity.script` war ein Fremdschlüssel auf `scripts.Script`;
jetzt `script_id` als UUID (Migration `0015`: erst die Art, dann der Name — die Werte bleiben). Wer
das CRM ohne Skript installiert, bekommt die Spalte schon in `0001` ohne Fremdschlüssel. Die Kennung
setzt nur noch `crm.anrufe` (mit `depends_on: scripts`), und nur für ein Skript, das das Konto sieht
(`scripts/public.visible_script_title`); über `/api/db` ist sie nur lesbar. Sicherung und
`crm_demo` brauchen das Modul nicht mehr.

## Lead-Modell entfernen (0.9)

Gebaut in [CRM 0.9](../v0-9/index.md) (29.10.2026).

## Was bis 1.0 fehlt

Mail-Verlauf (braucht [Mail](../../../mail/index.md) 0.1), Sichtbarkeit je Gruppe, ODER in Filtern,
Verlauf je Feld und Papierkorb (Core 1.3.8), Einstellungen je Unternehmen (Nextcloud-Ordner,
Anrufarten, Zähler mit Kurzzeichen), Leistungstest mit 50 000 Organisationen, Barrierefreiheit des
Status, Sicherheits-Review, Demo-Daten für Dubletten (Wiedervorlagen hat die Demo) — Stand in
[1.0](../v1-0/index.md).
