# Projekte 0.4 — Tickets als Erweiterung

**Status:** ✅ fertig (21.10.2026). Braucht Core 1.3 ([Erweiterungen im Modul](../../../../roadmap/v1-3/index.md#erweiterungen-im-modul)).

## Neu in dieser Version

- **Geändert:** **Tickets an Projekten abschaltbar:** Tickets an Projekten sind eine Erweiterung. Wer Projekte ohne Tickets nutzt, schaltet sie unter Einstellungen → Module ab; die Projekte brauchen das Modul Tickets nicht mehr.
- **Geändert:** **Zuordnungen bleiben:** Bestehende Zuordnungen bleiben, wie sie sind.

Gewünscht am 21. Oktober 2026 ([Grundsatz](../../../../konzept/erweiterungen.md)): Nicht jeder nutzt Projekte zusammen mit Tickets. Der Bezug
„ein Ticket gehört zu einem Projekt“ wird deshalb eine Erweiterung - dann braucht das Modul
Projekte die Tickets nicht mehr.

| Punkt | Aufwand | Status |
|---|---|---|
| **`projekte.tickets`**: `TicketLink` zieht mit `SeparateDatabaseAndState` und `db_table="projekte_ticketlink"` um (keine Daten bewegen), mit Sicherung und dem Beitrag `TicketProject` am Ticket; `depends_on: ["tickets"]` in der Erweiterung | 1 Tag | ✅ |
| `public.link_customer_ticket` (vom Kunden-Portal genutzt) als Anbieter in `public/`, den die Erweiterung füllt - ohne sie tut er nichts | Stunden | ✅ |
| `depends_on: ["tickets"]` aus `module.json` des Moduls | Minuten | ✅ |

**Erledigt:** `TicketLink` gehört der Django-App `projekte_tickets`; `projekte.0004` und
`projekte_tickets.0001` ändern nur den Zustand von Django (`SeparateDatabaseAndState`), die Tabelle
`projekte_ticketlink` bleibt mit allen Zeilen - geprüft gegen PostgreSQL 17 und SQLite mit einer
bestehenden Zuordnung, dazu Zurücknehmen und erneut Anwenden. `projekte/public` geht für das
Kunden-Portal über den Anbieter `register_ticket_links`; abgeschaltet ordnet es nichts zu. Die
Projektseite bietet den Platz `projekte.project` an.

Bleibt im Modul: Projekte, Meilensteine, Aufgaben, Sichtbarkeit im Portal, Projekte an der Organisation, MCP.
