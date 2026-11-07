# Nummern nach dem ID-Schema

**Status:** ○ geplant. Entschieden von Dustin am 25.10.2026, nach dem Abgleich mit den echten
Nummern in NocoDB. Betrifft CRM, [Projekte](../../../projekte/index.md),
[Tickets](../../../tickets/index.md) und [Leistungen](../../../leistungen/index.md).

## Entschieden

| Frage | Entscheidung |
|---|---|
| Form | mit Buchstaben wie die [Doku in NocoDB](../funktionsliste.md#allgemeine-verlinkungen-und-id-regeln), nicht die Zahlen mit Bindestrich aus NocoDB (`10012-1001-4-1`) |
| Organisation | `O{KontaktID}` aus NocoDB (`O10012`), unverändert beim Abgleich; neue Organisationen zählen dahinter weiter |
| Produkt | `P{id}` (`P1001`), aus NocoDB übernommen |
| Projekt | `O{id}P{id}PR{id}` - `PR{id}` zählt **über alle** Projekte wie in NocoDB (`O10012P1001PR4`) |
| Ticket | **Projekt ist Pflicht**: `{Projekt}T{n}`, `n` je Projekt (`O10012P1001PR4T1`); Formulare und Mails landen im Projekt „Support“ der Organisation |
| Stabil | jede Nummer wird beim Anlegen vergeben und nie geändert - außer einmal beim Umstellen |

So sieht es heute in NocoDB aus (zum Vergleich): Projekt `10012-1001-4` = KontaktID – ProduktID –
Projekt-Id; Ticket `13398-1002-2-1` = Projekt – Ticket je Projekt; Tickets ohne Projekt `-10`.

## Stufen

| Stufe | Was | Status |
|---|---|---|
| 1 | CRM: Organisationen bekommen `O{KontaktID}` (kleinste KontaktID ihrer Zeilen in NocoDB); Kontakte (`M`) und Kontakthistorie (`KH`) ziehen mit; der Import vergibt so; einmal umstellen mit einem Befehl, der ein Signal schickt (`organization_renumbered` in `crm/public`) |✅ |
| 2 | Projekte: `PR{id}` über alle; Produkt am Projekt (aus Leistungen, beim Anlegen gewählt) steht als `P{id}` davor; ohne Produkt `O{id}PR{id}`; hören auf das Signal |✅ |
| 3 | Tickets: Projekt Pflicht, solange `projekte.tickets` an ist (sonst wie heute `O{id}T{n}`); Nummer aus dem Projekt; Projekt „Support“ je Organisation für Formulare, Mails und Portal ohne Wahl |✅ |
| 4 | Übernahme aus NocoDB: Produkte, Projekte und Tickets mit ihren Nummern |✅ |

Erledigt Stufe 1 (26.10.2026): `manage.py crm_nummern_umstellen` (Erweiterung `crm.nocodb`;
`--probe` zeigt nur, ein zweiter Lauf bricht ab, Merker `DATA_DIR/crm_nummern.json`). Die Regeln
stehen im CRM (`numbers.py`), die Erweiterung liefert nur die KontaktIDs. Kollision: die
Organisation mit der kleineren alten Nummer bekommt sie, die andere kommt hinten an und steht im
Bericht. Tickets und Projekte ziehen über `organization_renumbered` mit — nur, wenn sie beim
Umstellen eingeschaltet sind. Nextcloud Deck und Helpdesk behalten alte Nummern in ihren
Kartentexten. Entwicklungsdaten: 3307 Organisationen, O10001–O13409 aus NocoDB, 11 ohne
KontaktID dahinter.

Erledigt Stufen 2 und 3 (26.10.2026):

- **Projekte** zählen `PR{n}` über alle (`ProjectCounter`, eine Nummer nie zweimal). Das Produkt
  kommt über die neue Erweiterung `projekte.leistungen` („Produkte an Projekten“, `depends_on:
  leistungen`) — so hängen weder Projekte von Leistungen noch umgekehrt ab. Am Projekt steht nur
  `product_id`; die Nummer bleibt, wenn sich Produkt oder Organisation später ändern.
  `manage.py projekte_nummern_umstellen [--probe] [--erneut]` nummeriert nach Anlegedatum neu.
- **Tickets** mit eingeschaltetem `projekte.tickets`: gewähltes Projekt, sonst der Hinweis des
  Portals, sonst das Projekt **„Support“** der Organisation (beim ersten Bedarf angelegt, höchstens
  eines je Organisation). Die Regel steckt in `Ticket.save`, jeder Weg (API, MCP, Formulare, Portal,
  Deck, Helpdesk) läuft hindurch. Ohne Organisation bleibt es `T{n}`, ohne die Erweiterung
  `O{id}T{n}`.
- Entwicklungsdaten: Bäckerei Sonnenschein O13418 hat PR1–PR3 und neu PR4 „Support“; ihre
  Tickets heißen O13418PR4T1–T3.

**Noch offen:** `ServiceProjectPicker` (Platz `leistungen.service.project`) in die Erweiterung
`projekte.leistungen` umziehen; ein Ticket per API von seinem Projekt lösen wird nicht gesperrt;
Wunschnummern beim Umstellen der Projekte (für Stufe 4).

Erledigt Stufe 4 (26.10.2026): je Ziel eine Erweiterung, die nur den lokalen Spiegel von
`crm.nocodb` liest (`register_mirror`/`mirrored_records` in `crm/public`) und in ihr eigenes Modell
schreibt — `leistungen.nocodb`, `projekte.nocodb`, `tickets.nocodb`, je mit Befehl
`<modul>_nocodb_import [--probe]`. Reihenfolge: `leistungen_nocodb_import --nur produkte`,
`projekte_nocodb_import`, `leistungen_nocodb_import`, `tickets_nocodb_import`. Ein zweiter Lauf legt
nichts doppelt an (`external_id`). Entwicklungsdaten: 4 Produkte, 6 Projekte, 45 Leistungen,
25 Tickets übernommen; nicht übernommen 24 Angebote, 7 Verkäufe ohne Organisation, 58 Tickets
ohne Projekt und ohne Organisation.

**Entschieden am 26.10.2026:** Das letzte Glied der TicketID ist in NocoDB die Id über alle
Tickets statt einer Zählung je Projekt — ein Fehler in NocoDB. Übernommen wird je Projekt
fortlaufend (T1, T2 …) in der Reihenfolge der Ids.

**Offen zu den Daten** (Entscheidung von Dustin):

- 58 Tickets ohne Projekt und ohne Organisation: weglassen (heute) oder mit `--ohne-projekt` als `T{n}`.
- Angebote (AG…) als Leistung „Geplant“ (`--mit-angeboten`)?
- 36 Einmal-Verkäufe ohne Vertragsstatus stehen auf „Läuft“ — bezahlte besser „Beendet“?
- „Verkauft von“ und „Verantwortlich“ bleiben leer, solange die Konten keine Namen tragen; ein
  zweiter Lauf füllt sie nach.
- Wird der Deck-Abgleich später eingeschaltet, können übernommene Tickets mit `DeckCardId` doppelt
  kommen; nur der umgekehrte Fall wird geprüft.

## Anzeige

Entschieden am 30.10.2026 (Wunsch von Dustin): Die Nummern bleiben intern, wie sie sind
(`O13398P1002PR8T3`) - in der Datenbank, in Adressen, Exporten, Mails, PDFs und der API. **Angezeigt**
werden sie mit Strichen zwischen den Gliedern: `O13398-P1002-PR8-T3`, `O3305-PR1-T1`. Ein Glied allein
bleibt (`O13418`, `P1001`). Das Produkt (`P…`) zählt als Glied wie jedes andere. Die Nummer steht nie im
Titel, sondern klein in der Zeile darunter neben der Organisation; in Listen als kleine Spalte. Ein Klick
kopiert sie ohne Striche. Die Suche (Kopfzeile und Listen) findet sie mit und ohne Striche. Baustein und
Regel: [Designrichtlinie, Nummern](../../../../frontend/designrichtlinie.md#nummern).

**Wichtig für den Server:** Die Umstellung ändert jede Nummer einmal. Sie gehört vor die erste
Mail an echte Kunden oder wird dort mit dem Befehl nachgeholt - nie zweimal.
