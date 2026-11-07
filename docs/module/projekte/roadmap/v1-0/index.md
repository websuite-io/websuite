# Projekt 1.0 — Aufgaben, die jemandem gehören

**Status:** 🚧 in Arbeit — vieles seit [0.8](../v0-8/index.md) (29.10.2026), der Rest der Funktionen seit
[0.9](../v0-9/index.md) (30.10.2026), Sicherheits-Review am 30.10.2026; offen ist die Entscheidung unten. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Verlauf, Suche, Import). Davor zählt 0.4.1
(Nummern, gebaut). Offen ist eine Entscheidung, die vor 1.0 fallen muss: **führt die WebSuite
die Projekte, oder ERPNext** ([0.5](../v0-5/index.md))?

!!! warning "Annahme, vom Nutzer zu bestätigen"
    Gebaut wird so: **die WebSuite führt die Projekte** (Aufgaben, Board, Vorlagen, Verlauf),
    ERPNext kommt als Erweiterung `projekte.erpnext` dazu — für Kunden mit Budgets, Kosten und
    Timesheets. Die Entscheidung ist noch nicht gefallen; fällt sie anders, bleiben Aufgaben und
    Board, und die Projekte selbst kämen aus ERPNext ([0.5](../v0-5/index.md)).

**Heute (0.4):** Projekte an einer Organisation mit Status, Termin, Verantwortlichem,
Meilensteine mit Aufgaben zum Abhaken, Fortschritt, Tickets am Projekt, Stand im Kunden-Portal;
60 Tests. Die Aufgaben sind eine Checkliste — ohne Zuständigen, Frist oder Beschreibung.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Aufgaben richtig:** Zuständiger, Fälligkeit, Beschreibung, Kommentare, Anhänge; „Meine Aufgaben“ über alle Projekte | 2½ Tage | ✅ Erledigt: 30.10.2026 — seit [0.8](../v0-8/index.md) Status, Zuständiger nur aus dem Team, Beginn, Frist, Beschreibung, Kommentare, „Meine Aufgaben“; Anhänge seit [0.9](../v0-9/index.md) (im Portal nur mit Schalter je Anhang) |
| **Board:** Aufgaben als Spalten nach Status (ziehen), neben der Liste | 1½ Tage | ✅ Erledigt: 29.10.2026 ([0.8](../v0-8/index.md)) |
| **Vorlagen:** Projekt mit Meilensteinen und Aufgaben aus einer Vorlage (z. B. „Webseite“, „Server“), passend zum Produkt aus [Leistungen](../../../leistungen/index.md) | 1½ Tage | ✅ Erledigt: 30.10.2026 — seit [0.8](../v0-8/index.md) aus einem Projekt speichern, beim Anlegen wählen, MCP; seit [0.9](../v0-9/index.md) Einträge bearbeiten, neue Vorlage, Vorschlag je Produkt (`projekte.leistungen`) |
| **Verlauf am Projekt** (wer hat was geändert, Kommentare) über den Core | ½ Tag | ✅ Erledigt: 29.10.2026 — Verlauf und Papierkorb (Core 1.3.8) für Projekte, Meilensteine, Aufgaben |
| **Benachrichtigungen:** zugeteilt, fällig, kommentiert | 1 Tag | ✅ Erledigt: 30.10.2026 — Glocke seit [0.8](../v0-8/index.md), je Konto abschaltbar seit [0.9](../v0-9/index.md) |
| **Zeitplan** aus [0.6](../v0-6/index.md) (Beginn, Ende, Abhängigkeit, Gantt) — nur die Grundlage (Beginn/Ende) für 1.0, Gantt kann folgen | 1 Tag | ✅ Erledigt: 29.10.2026 — Beginn und Frist je Aufgabe; Abhängigkeiten und Gantt in `projekte.gantt` |
| **Projektseite: Meilensteine in der Mitte, Verbindungen an der Seite** (gewünscht am 30.10.2026): in der Mitte nur die Meilensteine (Stand als Punkt, erledigte/alle Aufgaben, Frist, Baustein-Knopf); aufklappen zeigt Status und Frist zum Ändern und die Aufgaben zum Abhaken, „Ohne Meilenstein“ als eigener Eintrag; Liste, Board und Zeitplan über den Umschalter. Rechts „Verbindungen“: Kunde, Nextcloud-Ordner, und ein Platz `projekte.project.links` für Erweiterungen (Tickets, Bausteine, Produkt, Deck); dazu „Öffnen in …“-Plätze `projekte.milestone.open` und `projekte.task.open` | 1½ Tage | ✅ Erledigt: 30.10.2026 — `MilestoneList`, `ProjectConnections`, `LinkSection` in `public/index.ts`; Tickets (`projekte.tickets`) aus der Mitte in die Seitenleiste (Platz `projekte.project` entfällt), Bausteine und Produkt dort neu; Ordner über `GET /api/projekte/projects/{id}/folder`; Vitest (`status.test.ts`), pytest (`test_verbindungen.py`), Browser-Test „Projektseite“; Fotos hell/dunkel 390/1280 |
| **Aufteilen eines Tickets** (Ticket 0.7) übernimmt das Projekt, in dem das alte Ticket jetzt steht (`projekte.tickets` hört auf `ticket_split`) — offener Punkt aus [Ticket 0.7](../../../tickets/roadmap/v0-7/index.md) | ¼ Tag | ✅ Erledigt: 30.10.2026 — die Nummer des neuen bleibt unter der des alten; Test `test_aufteilen.py` (verschoben, aus heißt aus) |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **`projekte.erpnext`**: Projekte aus ERPNext ([0.5](../v0-5/index.md)) für Kunden mit Budgets, Kosten und Timesheets — dort, nicht hier nachgebaut | in 0.5 | ○ |
| **`projekte.gantt`** aus [0.6](../v0-6/index.md) | in 0.6 | ◐ 0.1.0 am 30.10.2026: Ansicht „Zeitplan“ neben Liste und Board (Platz `projekte.project.timeline`), Balken von Beginn bis Frist, Meilensteine als Raute, Linie für heute, ziehen oder Pfeiltasten verschieben Beginn und Frist über `/api/db`; Vitest (`timeline.test.ts`, `aus.test.ts`). Offen: Abhängigkeiten („nach Aufgabe …“) |
| **`projekte.deck`**: je Projekt ein Board in Nextcloud Deck, unter „Verbindungen“ verknüpft (nur Administratoren), „In Deck öffnen“ an Meilenstein und Aufgabe | 1 Tag | ✅ Erledigt: 30.10.2026 — 0.1.0 (Beta): Tabelle `projekte_deck_boards`, `/api/projekte/deck` nur mit Sitzung, Verbindungsart `nextcloud` mit angemeldet, Sicherung; Tests mit Deck-Ersatz (`test_deck.py`, aus heißt aus, `aus.test.ts`, Browser-Test) |
| **`projekte.deck` weiter:** Aufgaben mit Karten abgleichen (Karte je Aufgabe, Spalte je Status oder Meilenstein), „In Deck öffnen“ direkt auf die Karte (`/board/{b}/card/{c}`) | 2 Tage | ✅ Erledigt: 30.10.2026 — 0.2.0 (Beta): Schalter „Aufgaben mit Karten abgleichen“ in den Einstellungen (Vorgabe aus, frische Anmeldung); Stack je Meilenstein, Karte je Aufgabe (Titel, Beschreibung, Frist, erledigt über `done` oder archiviert); WebSuite → Deck sofort über `post_save` und Papierkorb (`connect_receiver`), Deck → WebSuite im Zeitplan `projekte.deck.sync`; spätere Änderung gewinnt; gelöschte Aufgabe → Karte archiviert; Warteschlange mit Wiederholung, Bremse, Zeitgrenzen; Zuordnung in der Sicherung, Messpunkt; Tests mit Deck-Ersatz (`test_abgleich.py`) |
| **`projekte.deck`: Board beim Projekt anlegen** (statt ein vorhandenes zu wählen) | ½ Tag | ○ |
| **NocoDB unter „Verbindungen“:** der Datensatz, aus dem ein Projekt übernommen wurde (`projekte.nocodb`), als Link | ¼ Tag | ○ |
| **`projekte.nextcloud`**: Wiki und Chat je Projekt ([0.7](../v0-7/index.md)) | in 0.7 | ○ |
| **`projekte.bausteine`**: [Bausteine](bausteine.md) — was zum Kunden gehört (Marketing-Thesis, Zielgruppe, Logo & CI …) mit eigenen Arten und Fragen; ein Meilenstein hat einen Baustein, ein fertiger Baustein erreicht Meilensteine in allen Projekten des Kunden | 4½ Tage | ✅ Erledigt: 30.10.2026 — 0.1.0 (Beta) mit Seite, Karten an Organisation und Projekt, Zeichen an Meilensteinen, Vorlagen, Suche, Sicherung, Demo, MCP; 0.2.0 (Beta): Bereiche mit Fragen, Fragenart Liste, Art und Baustein als eigene Seiten über den ganzen Bildschirm; 0.3.0 (Beta): nur noch „Baustein“ am Meilenstein (statt liefert/braucht), deutlich als „… ausfüllen“/„… vorhanden“, „+ Baustein“ in Vorlage und Projekt; Kunden-Portal später |
| **`projekte.zeiten`**: Zeit an Aufgaben — mit dem Modul [Zeiterfassung](../../../zeiterfassung/index.md) | — | ○ |
| Bestehende (`leistungen`, `nocodb`, `tickets`) bleiben | — | — |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **`stage` in `module.json`** ehrlich setzen (heute ohne Angabe = Release, im Alltag Beta) | ¼ Tag | ✅ Erledigt: 29.10.2026, `"stage": "beta"` |
| **Tests:** Aufgaben über `/api/db` mit Rechten, Vorlage anlegen, Board-Reihenfolge; Frontend-Tests | 1 Tag | ✅ Erledigt: 30.10.2026 — 14 + 10 Backend (`test_aufgaben.py`, `test_anhaenge_import.py`), 4 im Portal, Formulare (Aufgabe, Vorlage) und Vorschlag in Vitest (`lib/forms.test.ts`) |
| **Sicherheit:** im Portal nur freigegebene Projekte und keine internen Kommentare; Review | ½ Tag | ✅ Erledigt: 30.10.2026 — seit 0.8 Portal nur freigegebene Meilensteine/Aufgaben, nie Kommentare, Papierkorb ausgeblendet (Tests); Anhänge im Portal nur mit eigenem Schalter (0.9, Test); Sicherheits-Review mit allen Erweiterungen: die Sicherung bleibt in den Unternehmen und Freigaben des Kontos (Dateien, Bezüge, Zuordnungen zu Tickets), Tickets am Projekt im Portal wie in der Liste des Kunden, Zuordnungen zu Tickets nur mit Freigabe für die Tickets — je mit Test |
| **Leistung:** Projekt mit 2 000 Aufgaben, 500 Projekte je Liste | ½ Tag | ✅ gemessen 29.10.2026 mit 20 000 Projekten ([Leistungstest](../../../../backend/leistung.md)): Liste 21 ms, Suche 81 ms, 10/11 statt 60/61 Abfragen seit [Core 1.3.8](../../../../roadmap/v1-3-8/index.md#verknüpfte-spalten-in-apidb-in-einer-abfrage) |
| **Zähler eines Unternehmens:** der gemeinsame Zähler wird zuerst angelegt, die Zeile eines Unternehmens bekommt nie `pk=1` (Test). **Erledigt:** 30.10.2026 | ¼ Tag | ✅ |
| **Handy:** „Meine Aufgaben“ und Abhaken bei 390 px | ½ Tag | ✅ Erledigt: 29.10.2026 — Bildschirmfotos 390/1280, hell/dunkel |
| **Doku für Nutzer:** Projekt aus Vorlage, Board, Portal | ½ Tag | ✅ Erledigt: 29.10.2026 — [So geht’s](../../hilfe.md), „?“ in der App |

**Import aus CSV/Excel** der Aufgaben: ✅ Erledigt: 30.10.2026 ([0.9](../v0-9/index.md)).

**Aufwand bis 1.0:** nach [0.9](../v0-9/index.md) und dem Review nur noch die Entscheidung oben;
dazu eine Probe auf dem Server (Anhänge über Caddy, `X-Accel-Redirect`).

**Fertig, wenn** jede Aufgabe einen Zuständigen und eine Frist hat, jeder „Meine Aufgaben“
sieht, ein Projekt aus einer Vorlage entsteht und die
[Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
