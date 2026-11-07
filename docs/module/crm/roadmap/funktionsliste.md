# CRM-Integration — Funktionsliste nach Aufwand

modulstack.app soll einen zweiten Hauptbereich bekommen: neben **Skripte** künftig auch **CRM**.
Leads kommen aus einem externen NocoDB, werden in die App gespiegelt und abgeglichen; am
Handy wird angerufen, am Desktop läuft das passende Telefonskript Abschnitt für Abschnitt
mit. Videoskripte sollen sich am Handy als Teleprompter mit Aufnahme aufsagen lassen.

!!! info "Wo die Punkte heute geplant sind"

    Diese Liste ist der ursprüngliche Plan und bleibt als Text stehen. Geplant wird in der
    [Roadmap des CRM](index.md). Die Punkte 6, 8, 10, 22 (zum Teil), 23, 24 und 25 sind keine
    CRM-Arbeit, sondern Core; sie stehen in der [Roadmap von modulstack.app](../../../roadmap/index.md)
    — welcher wo, steht unter [Was davon im Core gebaut wird](index.md#was-davon-im-core-gebaut-wird).
    Punkt 26, der Teleprompter, gehört dem [Skript-Modul](../../skript/roadmap/v0-9/index.md).

## Was schon entschieden ist

| Frage | Entscheidung |
|---|---|
| Wo leben die Lead-Daten? | **Gespiegelt und in beide Richtungen abgeglichen.** NocoDB ist nicht die alleinige Quelle. |
| Wie kommt der Anruf zustande? | **`tel:`-Link am Handy.** Kein Telefonie-Anbieter. |
| Wie finden Handy und Desktop zusammen? | **Der Desktop führt.** Lead und Skript werden dort gewählt, das Handy bekommt nur die Nummer. |

Zwei Dinge entfallen damit bewusst — hier notiert, damit später klar ist, warum sie fehlen:

- **Echtzeitkanal zwischen Geräten** (XL). Das Handy meldet „Anruf läuft", der Desktop zieht
  nach. Dafür gibt es heute keinen einzigen Baustein: kein WebSocket, kein SSE, Django läuft
  auf WSGI, kein `channels`, kein Redis, kein Gerätemodell. Der teuerste Posten des ganzen
  Vorhabens — und durch „Desktop führt" vermeidbar.
- **Telefonie-Anbieter** statt `tel:` (L). Twilio, Sipgate o. ä. würden Anrufdauer, Status und
  Mitschnitt automatisch liefern. Dafür Vertrag, Kosten, Rückruf-Endpunkte und
  Telefonie-Logik.

## Wie die Aufwandsstufen zu lesen sind

| Stufe | Bedeutung |
|---|---|
| **S** | Stunden |
| **M** | ein bis drei Tage |
| **L** | etwa eine Woche |
| **XL** | mehrere Wochen, ein eigenes Vorhaben |

Geschätzt für **eine Person**, die das Projekt kennt, inklusive Tests, aber ohne Einarbeitung
und ohne Umwege. Die Stufen sind absichtlich grob — alles Feinere wäre bei einem Vorhaben
dieser Größe erfunden.

Die Liste ist **aufsteigend nach Aufwand** sortiert. Weil das billige Punkte nach vorn zieht,
die ohne ihre teure Voraussetzung nichts nützen, steht am Ende eine
[vorgeschlagene Reihenfolge](#vorgeschlagene-reihenfolge).

## Was es schon gibt und nicht nachgebaut werden darf

- **[`scriptTree.ts`](../../../../modules/scripts/frontend/lib/scriptTree.ts)** — `buildTree`, `continuationsFrom`,
  `noteOpenAnswer`. Das ist die vollständige Logik, um ein Gespräch Abschnitt für Abschnitt
  durchzuklicken, samt Verzweigungen und Freitext für Antworten, die kein Zweig abdeckt. Eine
  Anrufansicht ist davon eine weitere Oberfläche, keine neue Mechanik. Vorbild für den Ablauf:
  [`practice/+page.svelte`](../../../../modules/scripts/frontend/pages/PracticePage.svelte) (`walked`,
  `awaitingChoice`, `advanceTo`).
- **[`readAlong.ts`](../../../../modules/scripts/frontend/lib/readAlong.ts)** — Positionsverfolgung im Text per
  Fuzzy-Abgleich gegen die Spracherkennung, inklusive nachsichtigem und strengem Profil. Trägt
  jeden Teleprompter.
- **[`mediaRecorder.svelte.ts`](../../../../modules/scripts/frontend/lib/mediaRecorder.svelte.ts)** — ein Hook für Audio
  **und** Video, mit Gerätewahl, deutschen Fehlertexten und Dauer per Wall Clock.
- **[`modules/scripts/frontend/pages/AudioPracticePage.svelte`](../../../../modules/scripts/frontend/pages/AudioPracticePage.svelte)** —
  Teleprompter, Aufnahme, Spracherkennung, Verzweigung und Auswertung laufen hier schon
  zusammen, und die Seite ist bereits teilweise handytauglich gebaut (Steuerleiste am
  Viewport-Ende statt in der Seitenspalte).
- **[`SideList.svelte`](../../../../core/frontend/shell/SideList.svelte)** — die Liste im Stil der
  Apple-Einstellungen (links am Schreibtisch, als Karte am Handy). Die frühere Reiterleiste
  `ScriptModeSwitcher.svelte` ist seit Core 0.8 durch sie ersetzt.
- **[`tables.py`](../../../../modules/scripts/backend/tables.py)** — neue Tabellen werden dem Frontend an genau
  einer Stelle bekannt gemacht; der Query-Builder im Browser bleibt unverändert.

## Was es nicht gibt

Damit die Schätzungen nachvollziehbar sind: **Es existiert nichts CRM-Artiges.** Kein Lead-,
Kontakt- oder Firmenmodell, kein Gesprächs- oder Anrufmodell, keine Spur von NocoDB.
`DeliveryRun` ([models.py:394](../../../../modules/scripts/backend/models.py#L394)) klingt danach, misst aber nur
die Sprechqualität eines Audio-Übungslaufs und kennt weder den gegangenen Pfad noch ein
Gegenüber noch ein Ergebnis. Welchen Weg ein Gespräch tatsächlich genommen hat, wird heute
nirgends gespeichert.

## Fachliche Zielstruktur für CRM und NocoDB

Die CRM-Integration muss nicht nur einzelne Leads importieren, sondern die Beziehungen aus
NocoDB in der Anwendung erhalten. Die fachliche Struktur ist:

- **Organisation** — Firma, Verein oder sonstige Institution. Eine Organisation kann mehrere
  Kontakte und mehrere Leads haben.
- **Kontakt** — eine konkrete Person innerhalb einer Organisation, inklusive Name, Rolle,
  Telefonnummer, E-Mail-Adresse und weiterer Kontaktdaten.
- **Lead** — eine Verkaufs- oder Kontaktchance. Ein Lead gehört zu einer Organisation und kann
  optional einem Kontakt zugeordnet sein. Falls NocoDB Kontakt und Lead in einer Tabelle führt,
  muss die Integration diese Beziehung trotzdem in der App abbilden.
- **Gespräch / Aktivität** — ein Anruf, eine E-Mail, eine Notiz oder eine sonstige Interaktion.
  Jede Aktivität gehört zu einer Organisation und kann zusätzlich einem Kontakt und einem Lead
  zugeordnet werden.

Die Detailansicht einer Organisation muss deshalb eine **Chronik** anzeigen. Dort erscheinen
zeitlich sortiert alle relevanten Kontakte, Leads, Anrufe, E-Mails, Notizen, Ergebnisse und
Änderungen. Die Chronik ist keine lose Textnotiz, sondern eine verknüpfte Darstellung der
gesamten Beziehung zur Organisation. Von jedem Chronik-Eintrag muss zur zugehörigen Person,
zum Lead und zum verwendeten Skript navigiert werden können.

NocoDB ist dabei die externe Datenquelle für den Datenaustausch, aber nicht die einzige
Darstellung: Die Anwendung braucht eigene IDs, Beziehungen, Synchronisationsstatus und eine
lokale Historie. Alle importierten Leads, Organisationen und Kontakte müssen nachvollziehbar
verknüpft und ohne Dubletten synchronisiert werden.

Für Entwicklung und Tests werden die bereits vorhandenen Demo-Daten im Projekt genutzt und
erweitert: Beispiel-Lead, Organisation, Kontakt, E-Mail, Adresse und Telefonskript. Diese
Demo-Daten müssen über einen dokumentierten Seed- oder Import-Schritt erzeugt werden können,
damit die CRM-Ansichten und die NocoDB-Zuordnung reproduzierbar getestet werden können.

## Festgelegte Designelemente

Für den CRM-Bereich werden die folgenden shadcn-svelte-Komponenten verwendet:

- **Kontakthistorie / Chronik:** [`Marker`](https://www.shadcn-svelte.com/docs/components/marker)
  für die zeitliche Darstellung der Aktivitäten und Ereignisse.
- **Ladezustände:** [`Skeleton`](https://www.shadcn-svelte.com/docs/components/skeleton)
  für Tabellen, Detailansichten, Chronik-Einträge und andere Inhalte, die noch geladen werden.
- **Tabellen:** [`Data Table`](https://www.shadcn-svelte.com/docs/components/data-table)
  für Lead-, Kontakt-, Organisations- und Synchronisationstabellen.

Diese Komponenten sind verbindliche Gestaltungsvorgaben für die entsprechenden CRM-Ansichten.
Es sollen keine eigenen Ersatzlösungen gebaut werden, wenn die jeweilige shadcn-svelte-Komponente
verwendbar ist.

## Allgemeine Verlinkungen und ID-Regeln

Die IDs werden nach diesen allgemeinen Regeln zusammengesetzt:

- `{id}` bezeichnet die ID der jeweiligen Tabelle.
- `{n}` bezeichnet die höchste bereits vergebene fortlaufende Nummer innerhalb des zugewiesenen
  übergeordneten Datensatzes plus 1.

| Tabellen-Name | ID-Abkürzung | ID-Zusammensetzung |
|---|---|---|
| Organisations | `O{id}` | `OrganisationsID = O{id}` |
| Server | `S{id}` | `ServerID = S{id}` |
| Produkte | `P{id}` | `ProduktID = P{id}` |
| Unterkontakte | `O{id}uO{n}` | `UnterkontaktID = O{id} + uO{n}` |
| Mitarbeiter | `O{id}M{n}` | `MitarbeiterID = O{id} + M{id}` |
| Kontakthistorien | `O{id}KH{n}` | `KontakthistorieID = O{id} + KH{n}` |
| Projekte | `O{id}P{id}PR{id}`<br>`O{id}uO{n}P{id}PR{id}` | `ProjektID = O{id} + P{id} + PR{id}`<br><br>`ProjektID = O{id}uO{n} + P{id} + PR{id}` |
| Unterprojekte | `O{id}P{id}PR{id}uPR{n}` | `UnterprojektID = O{id}P{id}PR{id} + uPR{n}`<br><br>`UnterprojektID = O{id}uO{n}P{id}PR{id} + uPR{n}` |
| Tickets | `O{id}P{id}PR{id}T{n}`<br>`O{id}uO{n}P{id}PR{id}T{n}`<br>`O{id}P{id}PR{id}uPR{n}T{n}`<br>`O{id}uO{n}P{id}PR{id}uPR{n}T{n}` | `Ticket = O{id}P{id}PR{id} + T{n}`<br><br>`Ticket = O{id}uO{n}P{id}PR{id} + T{n}`<br><br>`Ticket = O{id}P{id}PR{id}uPR{n} + T{n}`<br><br>`Ticket = O{id}uO{n}P{id}PR{id}uPR{n} + T{n}` |
| Einnahmen |  |  |
| Ausgaben |  |  |
| Abos |  |  |

Dazu aus der Dokumentation in NocoDB (abgeglichen am 25.10.2026), dort noch ohne Zusammensetzung:

- **Subprojekte** - gemeint sind wohl die Unterprojekte oben.
- **SalesID = EinnahmenID** (Zusammensetzung offen) - in der WebSuite die
  [Leistungen](../../leistungen/index.md); Vorschlag `O{id}L{n}`.
- **AusgabenID** (Zusammensetzung offen), **AboID** - Abos sind Leistungen mit wiederkehrender
  Zahlung.
- **Beziehungen:** Kontakthistorie (eins zu mehreren) → Abos (eins zu mehreren) → Einnahmen.
- In NocoDB selbst steht die Kontakthistorie einmal als `KH{id}`, einmal als `KH{n}`, Mitarbeiter
  als `M{n}` und `M{id}`. In der WebSuite gilt jeweils `{n}`.

**Stand in der WebSuite (25.10.2026):** gebaut sind `O{n}`, `O{id}M{n}`, `O{id}KH{n}`,
`O{id}PR{n}` (noch ohne `P{id}`), `{Organisation oder Projekt}T{n}` und `P{n}`
([Leistungen 0.1](../../leistungen/roadmap/v0-1/index.md)). Offen: `uO` (Unterkontakte), `S`
(Server, [Leistungen 0.2](../../leistungen/roadmap/v0-2/index.md)), `uPR` (Unterprojekte), `P{id}`
in Projekt und Ticket ([Leistungen 0.4](../../leistungen/roadmap/v0-4/index.md)).

Die ID-Regeln sind bei der Modellierung von Organisationen, Kontakten, Projekten, Tickets und
weiteren CRM-Datensätzen zu berücksichtigen. Die zusammengesetzten IDs müssen stabil bleiben,
eindeutig sein und bei der Synchronisierung mit NocoDB unverändert als externe Schlüssel
verwendet werden.

## SalesSuite als UX- und Funktionsvorbild

Die in den Screenshots gezeigten SalesSuite-Muster dienen als funktionale und UX-seitige
Referenz. Es soll nicht das Branding kopiert werden, sondern die Bedienlogik für modulstack.app
übernommen und an die bestehende Anwendung angepasst werden.

### CRM-Arbeitsoberfläche

- Zweispaltige Arbeitsansicht: links Liste, Funnel oder Datensätze; rechts Detailansicht,
  Aktivitäten oder KPI-/Zusatzinformationen.
- Kompakte Kopfzeile am Datensatz mit Name und direkten Aktionen: **Anrufen**, **E-Mail**,
  weiteres Aktionsmenü und Schließen bzw. Zurück.
- Tabs im Datensatz für **Kontakt-Info**, **Aktivitäten** und **Notizen**.
- Sichtbare Beziehung zwischen Organisation, Kontakt, Lead und den zugehörigen Aktivitäten.
- Kleine Status- und Zeitindikatoren direkt am Datensatz, zum Beispiel laufende Gesprächsdauer
  oder aktuelle Verbindung.

### Gesprächs- und Aktivitätserfassung

Die Erfassung eines Gesprächs soll schnell und ohne Seitenwechsel möglich sein:

- Auswahl des Anruf-Typs, zum Beispiel `Opening-Call`.
- Entscheidung **Termin vereinbart: Ja / Nein** als klar erkennbare Aktion.
- Datum und Uhrzeit mit „Jetzt“-Schnellaktion.
- Notizfeld mit einfacher Rich-Text-Leiste.
- Gesprächsdauer bzw. laufender Timer sichtbar am Kontakt.
- Nach dem Speichern erscheint der Eintrag sofort in Aktivitäten und in der
  Organisationschronik.

### Suche, Filter und Tabellen

Die Listenansicht soll die sichtbaren SalesSuite-Bedienmuster übernehmen:

- globale Suche über Kontakte, Organisationen und Leads;
- Filter-Button mit aufklappbarem Filterbereich;
- Filterzeilen mit **Feld**, **Bedingung** und **Wert**;
- mehrere Bedingungen sowie eigene **ODER-Filtergruppen**;
- Filter zurücksetzen und Filter anwenden als getrennte Aktionen;
- gespeicherte Filter;
- auswählbare bzw. ausblendbare Tabellenspalten;
- Mehrfachauswahl per Checkbox für Sammelaktionen;
- klickbare Telefonnummern und E-Mail-Adressen;
- klare Statusfarben und kompakte Badges für Beziehungen, Status und Kennzahlen.

Die Umsetzung verwendet für Tabellen weiterhin die festgelegte shadcn-svelte-`Data Table`.
Ladezustände werden mit `Skeleton` dargestellt. Filter dürfen nicht nur optisch vorhanden sein,
sondern müssen serverseitig bzw. über die API tatsächlich kombinierbar und speicherbar sein.

### KPI- und Funnel-Ansichten

- Zeitraumfilter mit Datumsbereich und Kalenderauswahl.
- Funnel-Darstellung mit den Phasen des Vertriebsprozesses und den jeweiligen Anzahlen.
- Zusammenführung von Teilwerten zu einer Gesamtzahl.
- KPI-Übersicht pro Zeile, zum Beispiel Erreichbarkeitsquote, Durchstellquote,
  interessebekundete Quote und Terminierungsquote.
- KPI-Schwellenwerte als drei Bereiche: rot, orange und grün.
- Eigene Benchmarks müssen konfigurierbar sein; die Grenzwerte dürfen nicht fest im Frontend
  codiert werden.

### Power-Dialer und mobile Nutzung

Als spätere Funktion wird ein Power-Dialer vorgesehen. Dabei wird automatisch der nächste
geeignete Lead ausgewählt. Die Entscheidung, wie tatsächlich telefoniert wird, bleibt bei der
bestehenden Vorgabe: `tel:`-Link am Handy, während der Desktop den Gesprächsablauf führt.
Die SalesSuite-Idee des Power-Dialers wird daher zunächst als **„nächsten Lead auswählen“**
und nicht als eigener Telefonie-Anbieter umgesetzt.

### Echtzeit-Zusammenarbeit

SalesSuite zeigt außerdem Echtzeit-Zusammenarbeit als eigenes Funktionsfeld. Für modulstack.app wird
zunächst nur festgehalten, dass gemeinsame Zustände, Bearbeiter und Aktualisierungen später
sichtbar gemacht werden können. Ein Echtzeitkanal zwischen Desktop und Handy bleibt gemäß der
bestehenden Entscheidung ausdrücklich außerhalb des ersten CRM-Ausbaus.

### Verbindliche UX-Prinzipien

- Aktionen direkt am Datensatz statt in tief verschachtelten Menüs.
- Häufige Vorgänge mit wenigen Klicks und ohne Seitenwechsel.
- Filterzustand, Ladezustand, Synchronisationsstatus und Fehler immer sichtbar.
- Detailansicht und Chronik bleiben kontextbezogen zum ausgewählten Datensatz.
- Desktop und mobile Ansicht verwenden dieselben Daten und Aktionen, aber jeweils passende
  Bedienflächen.

---

# Die Liste

## S — Stunden

### 1. Hauptnavigation „Skripte | CRM"
Die App hat heute **gar keine** Hauptnavigation: links steht nur das Wortzeichen, die ganze
Navigation steckt im Avatar-Menü. Der leere `flex-1`-Container in
[`+layout.svelte:88`](../../../../core/frontend/shell/Shell.svelte#L88) ist genau der Platz, der dafür
freigehalten wurde. Das Muster steht fertig in
`ScriptModeSwitcher.svelte` (seit Core 0.8 ersetzt durch die Seitenliste).
Das Avatar-Menü braucht denselben Eintrag, weil es auf dem Handy die einzige Navigation ist.

*Dateien:* `core/frontend/shell/Shell.svelte`

### 2. Skriptsorte: Telefon- oder Videoskript
Ein Feld `kind` (`phone` | `video`) auf `Script`, genau analog zum vorhandenen
`default_grading` ([models.py:69](../../../../modules/scripts/backend/models.py#L69)): Modell, Migration, Eintrag
in `SCRIPT_COLUMNS`, Typ, Auswahl im Editor. Danach lässt sich die Modusleiste pro Sorte
filtern — ein Videoskript braucht keine Kette, ein Telefonskript keinen Teleprompter.
Tags wären der billigere, aber falsche Weg: Tags sind freier Text des Nutzers, die Sorte
steuert Verhalten.

*Dateien:* `modules/scripts/backend/models.py`, neue Migration, `modules/scripts/backend/tables.py`,
`src/lib/types.ts`, `modules/scripts/frontend/components/ScriptModeSwitcher.svelte`,
`modules/scripts/frontend/pages/EditPage.svelte`

### 3. Mobile Lead-Ansicht mit Anruf-Knopf
Eine schmale Liste der Leads mit Suche und einem großen `tel:`-Knopf, darunter die Angaben,
die man beim Wählen im Blick haben will. Technisch anspruchslos — ein `<a href="tel:…">`
genügt — und ohne Punkt 7 trotzdem nicht benutzbar, weil kein Lead da ist.

Die Telefonnummer darf dabei nicht einfach als beliebig zusammengesetzter Freitext behandelt
werden. Die Zusammensetzung der Nummer muss exakt nach der bestehenden Projektdokumentation
erfolgen. Die dafür benötigten Bestandteile werden getrennt gespeichert bzw. aus NocoDB
übernommen, anschließend validiert und für den `tel:`-Link in das dokumentierte internationale
Format zusammengesetzt. Anzeigeformat und Wählformat sind getrennt zu behandeln; führende Nullen,
Ländervorwahl, Orts-/Netzvorwahl und Durchwahlen dürfen nicht stillschweigend verändert werden.

Die Dokumentation zur Nummernzusammensetzung ist bei der Implementierung ausdrücklich als
maßgebliche Quelle zu verlinken und durch Tests mit den dort beschriebenen Beispielen abzusichern.
*Setzt voraus:* 7

*Dateien:* neue Route unter `src/routes/crm/`

### 4. Nummernübergabe Desktop → Handy
Der Desktop zeigt die Nummer als QR-Code mit `tel:`-Inhalt; das Handy scannt und wählt. Kein
Server, kein Kanal, keine Kopplung — die billigste Art, „Desktop führt, Handy telefoniert"
umzusetzen. Eine kleine QR-Bibliothek genügt.
*Setzt voraus:* 13

*Dateien:* neue Komponente, Anrufansicht

### 5. Schlüssel aus dem Lesepfad nehmen
`api_key` steht heute in den über die generische API les- **und** schreibbaren Spalten
([tables.py:97-101](../../../../modules/scripts/backend/tables.py#L97-L101)) — obwohl der Docstring des Modells
ausdrücklich behauptet, die Schlüssel verließen den Server nie. Ein `GET` liefert den Schlüssel
im Klartext an den Browser. Das muss repariert sein, **bevor** ein NocoDB-Token nach demselben
Muster abgelegt wird, sonst liegt auch der offen. Nötig: Spalte aus der Leseliste nehmen,
Schreiben nur als Ersetzen erlauben, in der Oberfläche nur „gesetzt / nicht gesetzt" zeigen.

*Dateien:* `modules/scripts/backend/tables.py`, `backend/scripts/api.py`

### 6. Ausgehender HTTP-Client im Backend
Das Backend kann heute **nicht nach außen telefonieren**: In
[`requirements.txt`](../../../../core/backend/requirements.txt) steht weder `requests` noch `httpx`. Für NocoDB
braucht es einen Client mit Zeitlimits, Wiederholung bei Netzfehlern und einer Stelle, an der
Fehler landen, statt einen Abgleich still abbrechen zu lassen.

*Dateien:* `core/backend/requirements.txt`, neues Modul `backend/scripts/nocodb.py`

### 7. Backup im Server-Modus reparieren
`src/lib/local/backup.ts` (gelöscht; heute [`account.py`](../../../../core/backend/platform/account.py)) importierte direkt aus `./idb` statt über die
Datenschicht. Im aktiven Server-Modus liegen die Daten aber in SQLite — der Export erzeugt
also eine **leere** Sicherung, und der Import würde die ungenutzte lokale Datenbank
überschreiben. Keine CRM-Funktion, aber die einzige Mehrgeräte-Brücke, die es heute gibt, und
sie ist kaputt. Vor dem ersten echten Datenbestand zu reparieren.

*Dateien:* `src/lib/local/backup.ts`, `core/frontend/platform/SettingsPage.svelte`

---

## M — ein bis drei Tage

### 8. Produktionseinstellungen
`SECRET_KEY` aus der Umgebung, `DEBUG` aus, `ALLOWED_HOSTS` gesetzt, sichere Cookies,
`STATIC_ROOT`. Heute steht dort ein Dev-Schlüssel im Klartext, `DEBUG = True` und
`ALLOWED_HOSTS = []` ([settings.py:23-28](../../../../core/backend/config/settings.py#L23-L28)) — mit
dieser Kombination weist Django einen Zugriff von `192.168.x.x` bereits ab, bevor irgendetwas
anderes zum Problem wird.

*Dateien:* `core/backend/config/settings.py`

### 9. CRM-Datenmodell: Organisation, Kontakt und Lead
Das CRM braucht getrennte Modelle für `Organization`, `Contact` und `Lead`.

- `Organization` enthält unter anderem Name, Typ, Adresse, Website und NocoDB-ID.
- `Contact` gehört zu genau einer Organisation und enthält Name, Rolle, Telefonnummer,
  E-Mail-Adresse, Adresse, Notizen und NocoDB-ID.
- `Lead` gehört zu einer Organisation und kann einem Kontakt zugeordnet sein. Zusätzlich werden
  Status, Quelle, zuletzt kontaktiert, Freitext sowie die NocoDB-IDs und Synchronisationsfelder
  gespeichert.

Die Beziehungen dürfen nicht nur als kopierte Firmennamen oder Kontakttexte gespeichert werden.
Sie müssen als echte Fremdschlüssel vorliegen, damit die Organisationsansicht die vollständige
Chronik und alle zugehörigen Leads und Kontakte laden kann. Dazu kommen Migration, `TABLES`-
Einträge, Admin und TypeScript-Typen. Dasselbe Muster wie bei jeder anderen Tabelle —
einschließlich der Ownership-Regel über `OwnedQuerySet`.

*Dateien:* `modules/scripts/backend/models.py`, Migration, `modules/scripts/backend/tables.py`,
`modules/scripts/backend/admin.py`, `src/lib/types.ts`

### 10. Filteroperatoren und Blättern in der API
Die API kennt heute ausschließlich `eq` und `in`
(`backend/scripts/api.py:88-95`, heute [`db_api.py`](../../../../core/backend/database/db_api.py)) und wirft bei allem anderen einen Fehler 400.
Der Browser-Client bietet aber bereits `neq`, `gte`, `lte` und `contains` an
([restClient.ts:130-135](../../../../core/frontend/api/restClient.ts#L130-L135)) — eine Inkompatibilität, die
heute nur deshalb nicht auffällt, weil niemand sie benutzt. Jede sinnvolle Lead-Filterung
(„zuletzt kontaktiert vor mehr als 30 Tagen") trifft sie sofort. Dazu fehlen Textsuche und
Blättern; bei zweitausend Leads ist „alles laden" keine Option mehr, und `select` wird heute
sogar ignoriert, es kommt immer die ganze Zeile.

*Dateien:* `backend/scripts/api.py`, `core/frontend/api/restClient.ts`

### 11. Lead-Liste mit Filtern, Suche, Sortierung
Die Hauptansicht des CRM-Bereichs am Desktop: Tabelle, Filter nach Status und Datum,
Volltextsuche, Sortierung, Mehrfachauswahl. Das Dashboard liefert das Muster für Filterchips
und Kacheln.
*Setzt voraus:* 9, 10

*Dateien:* `src/routes/crm/+page.svelte`

### 12. Organisations-, Kontakt- und Lead-Detailansichten
Die Detailansichten müssen die Beziehungen sichtbar machen:

- Organisation: Stammdaten, zugehörige Kontakte, Leads und die vollständige Chronik.
- Kontakt: persönliche Kontaktdaten, Organisation, zugehörige Leads und Chronik-Einträge.
- Lead: Organisation, Kontakt, Stammdaten, Gesprächsverlauf, Notizen und der Knopf zum Start
  eines Anrufs.

Alle verknüpften Objekte müssen anklickbar sein. Änderungen an Organisation, Kontakt oder Lead
werden in der Chronik nachvollziehbar protokolliert.
*Setzt voraus:* 9, 13

*Dateien:* `src/routes/crm/[id]/+page.svelte`

### 13. Aktivitäten- und Chronikmodell
Jede Interaktion muss eine dauerhafte Spur hinterlassen. Das Aktivitätsmodell unterstützt
mindestens `call`, `email`, `note` und `status_change` und speichert Organisation, optional
Kontakt und Lead, Zeitpunkt, Benutzer, Ergebnis, Notiz und NocoDB-ID.

Bei einem Anruf werden zusätzlich Skript, tatsächlich gegangener Pfad durch den Gesprächsbaum,
Antworten, Dauer und Ergebnis gespeichert. Die Organisationschronik liest diese Aktivitäten
und stellt sie zeitlich sortiert dar. `ScriptOpenAnswer` bleibt für Übungsdaten bestehen,
ist aber nicht die CRM-Historie und darf nicht als Ersatz für das Aktivitätsmodell dienen.
Dieses Modell ist Grundlage für NocoDB-Rückschreiben, Auswertung und die Anrufansicht.

*Dateien:* `modules/scripts/backend/models.py`, Migration, `modules/scripts/backend/tables.py`,
`src/lib/types.ts`

### 14. NocoDB-Verbindung und Tabellenkonfiguration einrichten
Basis-URL, Token, Projekt und die beteiligten Tabellen werden konfiguriert. Die Konfiguration
muss mindestens Tabellen für Organisationen, Kontakte, Leads und — sofern vorhanden —
Aktivitäten unterstützen. Dazu gehören ein Testknopf „Verbindung prüfen" und ein separater
Knopf „Synchronisierung starten". Der Token wird nach dem Muster aus Punkt 5 abgelegt:
schreibbar, nicht lesbar.

Die Oberfläche zeigt außerdem den letzten erfolgreichen Lauf, die Anzahl der übertragenen
Datensätze und vorhandene Fehler an. Ein manueller Lauf darf keinen stillen Vollimport ohne
Bericht auslösen.
*Setzt voraus:* 5, 6

*Dateien:* `modules/scripts/backend/models.py`, Migration, `core/frontend/platform/SettingsPage.svelte`

### 15. Feld- und Beziehungszuordnung NocoDB ↔ CRM
NocoDB-Tabellen sehen bei jedem anders aus. Eine Oberfläche ruft die Spalten der konfigurierten
Tabellen ab und ordnet sie den Feldern von Organisation, Kontakt, Lead und Aktivität zu.

Neben einfachen Feldern müssen insbesondere die Beziehungen zugeordnet werden: Organisations-
ID, Kontakt-ID, Lead-ID sowie die externen IDs. Die Zuordnung muss Typfehler melden, Pflichtfelder
prüfen und festlegen können, welche Felder nur gelesen und welche zurückgeschrieben werden.
Ohne diese Zuordnung ist die Integration auf genau ein Tabellenlayout festgenagelt.
*Setzt voraus:* 14

*Dateien:* `backend/scripts/nocodb.py`, `core/frontend/platform/SettingsPage.svelte`

### 16. Erstimport von Organisationen, Kontakten, Leads und Aktivitäten
Einmalig alle konfigurierten Tabellen holen, in Stapeln und in der richtigen Reihenfolge:
zuerst Organisationen, dann Kontakte, Leads und Aktivitäten. Beziehungen werden über die
externen IDs hergestellt. Fortschrittsanzeige und Bericht am Ende zeigen, wie viele Datensätze
angelegt, aktualisiert, übersprungen oder nicht zugeordnet werden konnten. Ein zweiter Lauf
darf keine Dubletten erzeugen.
*Setzt voraus:* 15

*Dateien:* `backend/scripts/nocodb.py`, Management-Command

### 17. Hintergrundlauf und Synchronisationsprotokoll
Der Abgleich muss ohne offenen Browser laufen. Es gibt weder Task-Runner noch Cron; für ein
System dieser Größe genügt ein Management-Command plus ein systemd-Timer, Celery wäre
überdimensioniert. Dazu eine Protokolltabelle: wann gelaufen, wie lange, welche Organisationen,
Kontakte, Leads und Aktivitäten geändert wurden und was fehlgeschlagen ist.

Der Status jedes Datensatzes muss erkennbar sein: synchronisiert, ausstehend, fehlerhaft oder
konfliktbehaftet. Einzelne Objekte müssen manuell erneut synchronisiert werden können.
*Setzt voraus:* 8, 16

*Dateien:* Management-Command, Timer-Unit, neues Protokollmodell

### 18. Webhook-Endpunkt für NocoDB
Damit Änderungen in NocoDB nicht bis zum nächsten Hintergrundlauf warten. Der Endpunkt muss
Änderungen an Organisationen, Kontakten, Leads und Aktivitäten verarbeiten und die Beziehungen
erneut auflösen können. Der Haken: Die gesamte API hängt am Session-Cookie mit CSRF
(`backend/scripts/api.py:27`, heute [`api.py`](../../../../core/backend/platform/api.py)) — ein Webhook kann sich damit überhaupt nicht
ausweisen. Es braucht einen zweiten Weg: ein Dienst-Token oder eine Signaturprüfung, sauber
getrennt vom Browser-Login.
*Setzt voraus:* 16

*Dateien:* `backend/scripts/api.py` oder neuer Router

### 19. Anrufansicht am Desktop
Das Herzstück: links der Lead, rechts das gewählte Telefonskript, Abschnitt für Abschnitt mit
den Antwortknöpfen aus `continuationsFrom`, am Ende Ergebnis und Notiz. Der Ablauf existiert
bereits in [`practice/+page.svelte`](../../../../modules/scripts/frontend/pages/PracticePage.svelte) — der
Unterschied ist, dass nichts bewertet wird und am Ende ein Gespräch gespeichert wird statt
eines Übungsfortschritts.
*Setzt voraus:* 2, 12, 13

*Dateien:* `src/routes/crm/[id]/call/+page.svelte`

### 20. Ergebnisse und Aktivitäten zurück nach NocoDB
Nach dem Auflegen werden Gesprächsergebnis, Zeitpunkt, Notiz, Skript und — sofern vorgesehen —
der aktualisierte Lead-Status zurück nach NocoDB übertragen. E-Mails, Notizen und andere
Aktivitäten werden nach derselben Regel behandelt. Fehlschläge dürfen weder das Gespräch noch
die Aktivität verlieren: Eine Zustellwarteschlange muss später erneut zustellen, ohne
Duplikate zu erzeugen.
*Setzt voraus:* 15, 19

*Dateien:* `backend/scripts/nocodb.py`

### 21. Auswertung
Welches Skript bei welchem Lead, Erfolgsquote je Skript, Anrufe je Tag, an welcher Stelle
Gespräche abbrechen. Die letzte Frage ist die wertvollste, weil sie direkt sagt, welcher
Abschnitt überarbeitet gehört — und sie ist nur beantwortbar, wenn Punkt 13 den Pfad
mitspeichert.
*Setzt voraus:* 13

*Dateien:* neue Route unter `src/routes/crm/`

### 22. Handy-Besonderheiten
`facingMode` für die Frontkamera (die Gerätewahl kennt das heute nicht), Wake Lock gegen den
einschlafenden Bildschirm beim Aufsagen, Vollbild, Safe-Area-Abstände, `touch-action`. Nichts
davon kommt heute im Code vor — die App hat **keine einzige** Breiten-Media-Query unter 96rem
und ist ausschließlich über Tailwind-Klassen responsiv.
*Setzt voraus:* 25

*Dateien:* `core/frontend/platform/mediaDevices.svelte.ts`, `src/app.html`, mobile Routen

### 23. Installierbar machen (PWA)
Manifest, Symbole, `theme-color`, Startbildschirm. Heute gibt es nichts davon — in `static/`
liegt genau eine Datei, und das Wurzel-Layout **deregistriert** vorhandene Service Worker
sogar aktiv ([+layout.svelte:31-40](../../../../core/frontend/shell/Shell.svelte#L31-L40)). Das war richtig,
solange es nichts zu cachen gab; für eine Anwendung, die man beim Telefonieren in der Hand
hält, kehrt sich das um.
*Setzt voraus:* 25

*Dateien:* `static/`, `src/app.html`, `core/frontend/shell/Shell.svelte`

### 24. SQLite → PostgreSQL
Solange eine Person arbeitet, trägt SQLite. Mit einem Hintergrundabgleich, der schreibt,
während jemand telefoniert, wird der eine Schreibkanal zum Engpass. Der Wechsel ist dank
Django-ORM mechanisch, will aber getestet sein — und `JSONField` verhält sich auf beiden nicht
identisch.
*Setzt voraus:* 8

*Dateien:* `core/backend/config/settings.py`, `core/backend/requirements.txt`

---

## L — etwa eine Woche

### 25. Betrieb: Server, Domain, HTTPS
**Der harte Blocker für alles Mobile.** Es gibt heute kein Deployment: kein Dockerfile, kein
Caddyfile, keine CI, kein Prozessmanager — der Reverse Proxy existiert nur in Kommentaren.
Entscheidend ist nicht die Bequemlichkeit, sondern dass Browser Kamera und Mikrofon **nur im
Secure Context** freigeben. Über `http://192.168.x.x:5173` bleibt das Handy stumm; der Hinweis
steht sogar schon in der Oberfläche
([audio-practice:1185](../../../../modules/scripts/frontend/pages/AudioPracticePage.svelte#L1185)). Ohne diesen
Punkt sind 3, 22, 23 und 26 nicht erreichbar.
*Setzt voraus:* 8

*Dateien:* neu — `Dockerfile`, `Caddyfile`, Service-Units, Deployment-Beschreibung

### 26. Mobile Teleprompter- und Aufnahmeansicht
Videoskripte am Handy aufsagen: großer Text, der mitläuft, Kamera, Aufnahme, Speichern. Die
Bausteine sind da — `readAlong.ts` und `mediaRecorder.svelte.ts` — aber die bestehende Seite
ist mit 1193 Zeilen auf den Desktop hin gewachsen und trägt Prüfmodus, zwei
Erkennungsmaschinen, Bewertung und Verzweigung mit sich. Für das Handy braucht es eine eigene,
kleine Ansicht, die nur mitläuft und aufnimmt, mit hochkantem Bild und Bedienung mit dem
Daumen. Die Alternative — die vorhandene Seite responsiv zu erweitern — wäre kurzfristig
billiger und langfristig teurer.
*Setzt voraus:* 2, 22, 25

*Dateien:* neue Route `src/routes/scripts/[id]/teleprompter/`

---

## XL — mehrere Wochen

### 27. Zwei-Wege-Abgleich mit NocoDB
Der größte Posten, und der mit dem größten Risiko stiller Datenverluste. Zu lösen sind:

- **Änderungserkennung.** Nur `Script` trägt ein `updated_at`; alle anderen Tabellen haben nur
  `created_at`. Ohne Zeitstempel auf beiden Seiten lässt sich „was ist neu seit X" nicht
  einmal fragen — und die API könnte es bis Punkt 10 auch nicht ausdrücken.
- **Löschungen.** Es gibt keine Grabsteine. Ein in NocoDB gelöschter Lead ist in der App nicht
  von einem unterscheidbar, der nie ankam.
- **Konfliktregeln.** Beide Seiten geändert — wer gewinnt? Das Projekt hat diese Frage bisher
  ausdrücklich nicht beantwortet: Die Backup-Funktion ersetzt lieber alles, als zu
  verschmelzen, mit der Begründung, es gebe für divergierende Kopien keine vernünftige Regel
  (`src/lib/local/backup.ts:76-80`, gelöscht). Für Leads muss sie beantwortet werden,
  Feld für Feld.
- **Zustellung.** Was beim Zurückschreiben scheitert, muss erneut versucht werden, ohne doppelt
  zu schreiben.
- **Erkennbarkeit.** Man muss sehen können, was der letzte Lauf getan hat, und einzelne Leads
  von Hand neu abgleichen können.

- **Beziehungen.** Organisationen, Kontakte, Leads und Aktivitäten müssen in der richtigen
  Reihenfolge übertragen werden. Beim Zurückschreiben müssen die externen IDs verwendet werden,
  damit keine neuen Organisationen oder Kontakte entstehen, wenn ein Datensatz bereits existiert.
- **Chronik.** Jede erfolgreiche oder fehlgeschlagene Übertragung muss mit Zeitstempel, Richtung,
  Objektart, Objekt-ID und Ergebnis protokolliert werden. Diese Informationen müssen in der
  Organisationsansicht und in den Synchronisationseinstellungen sichtbar sein.

Mit „nur lesen" statt beidseitig wäre dieser Punkt ein **M** — das ist der Preis der
getroffenen Entscheidung, und es ist der einzige Punkt der Liste, bei dem sich ein späteres
Umschwenken noch lohnen könnte.
*Setzt voraus:* 10, 16, 17

*Dateien:* `backend/scripts/nocodb.py`, Modelle, Migrationen

---

# Vorgeschlagene Reihenfolge

Nach Aufwand sortiert zu bauen wäre falsch — Punkt 3 ist in Stunden gemacht und ohne Punkt 25
nicht erreichbar. Sinnvoll sind vier Etappen:

**Etappe 1 — Fundament.** 8, 25, 5, 7, 24
Ohne erreichbaren Server mit HTTPS ist nichts Mobiles prüfbar, und die beiden Altlasten (5, 7)
sind billiger, bevor echte Daten da sind.

**Etappe 2 — CRM ohne Anbindung.** 1, 9, 10, 11, 12, 13, 2
Ein funktionierender CRM-Bereich mit von Hand angelegten Leads. Hier zeigt sich, ob das
Datenmodell trägt — und zwar bevor ein Abgleich darauf gebaut wird.

**Etappe 3 — NocoDB.** 6, 14, 15, 16, 17, 27, 18, 20
Erst holen, dann planmäßig abgleichen, dann zurückschreiben. Punkt 27 gehört ans Ende dieser
Etappe, weil er alles davor voraussetzt.

**Etappe 4 — Anruf und Video.** 19, 3, 4, 21, 22, 23, 26
Das sichtbare Ergebnis. Dass es zuletzt kommt, ist unbefriedigend, aber jeder dieser Punkte
steht auf den drei Etappen davor.

Will man früher etwas in der Hand haben, lässt sich aus Etappe 2 und 4 ein lauffähiger
Zwischenstand ziehen: Leads von Hand anlegen, Telefonskript wählen, durchklicken, Ergebnis
notieren — ganz ohne NocoDB. Das beantwortet die wichtigste offene Frage, nämlich ob die
Anrufansicht beim echten Telefonieren überhaupt taugt, zum Preis von Etappe 1 und 2 statt des
ganzen Vorhabens.

# Offene Entscheidungen

- **Telefoniert mehr als eine Person?** Es gibt keine Registrierung — Konten werden im Admin
  angelegt — und kein Modell kennt Teilen, Rollen oder Teams. Mehrbenutzerbetrieb wäre ein
  eigener Punkt in M bis L und würde Punkt 9 verändern.
- **Sollen Leads jemandem zugeteilt werden?** Hängt an der vorigen Frage.
- **Was ist ein „Ergebnis" eines Anrufs?** Eine feste Liste in der App oder das, was NocoDB
  dafür vorsieht? Die Antwort entscheidet, wie eng Punkt 13 und Punkt 20 gekoppelt sind.
- **Welche NocoDB-Tabelle ist führend, und welche Felder müssen zurück?** Je weniger Felder
  zurückgeschrieben werden, desto kleiner wird Punkt 27.
- **Welche NocoDB-Tabellen enthalten Organisationen, Kontakte, Leads und Aktivitäten?** Die
  Zuordnung und die Fremdschlüssel müssen vor der Implementierung festgelegt werden.
- **Welche Felder bilden die Beziehung zwischen Organisation, Kontakt und Lead?** Die Antwort
  bestimmt die Importreihenfolge und die Konfliktprüfung.
- **Welche Aktivitäten werden in die Chronik übernommen?** Mindestens Anrufe, E-Mails, Notizen,
  Statusänderungen und Synchronisationsereignisse sollten unterstützt werden.
- **Was passiert bei einem Lead ohne Telefonnummer?** Klingt nebensächlich, bestimmt aber, ob
  die Liste filterbar sein muss oder nur anzeigen kann.
