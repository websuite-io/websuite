# Projekt 0.3 — Tickets an Projekten

**Status:** ✅ fertig (19.10.2026). Braucht [Projekt 0.2](../v0-2/index.md) und
[Ticket 0.3](../../../tickets/roadmap/v0-3/index.md) (`depends_on: ["crm", "tickets"]`).

## Neu in dieser Version

- **Neu:** **Tickets an Projekten:** Ein Ticket kann zu einem Projekt gehören – auf der Seite des Tickets wählbar; das Projekt zeigt seine Tickets.
- **Neu:** **Projekt im Portal wählen:** Kunden wählen beim neuen Anliegen im Portal das Projekt (läuft genau eins, ist es vorgewählt) und sehen am Projekt seine Anliegen.

| Punkt | Status |
|---|---|
| Zuordnung `TicketLink` (ein Ticket höchstens an einem Projekt, gleiche Organisation) im Projekt-Modul — die Tickets wissen nichts davon | ✅ |
| Platz `tickets.ticket` auf der Ticket-Seite, Beitrag „Projekt“ | ✅ |
| Tickets auf der Projektseite | ✅ |
| Portal: Projekt beim neuen Anliegen, Anliegen am Projekt (`link_customer_ticket`, `customer_project` mit `tickets`) | ✅ |
| Projekt in der Karte von Nextcloud Deck (wie bisher im n8n-Ablauf) | ○ offen |

✅ **Erledigt** (19.10.2026): Tabelle `projekte_ticket_links` (gemeinsam, `upsert_on` Ticket:
eine neue Zuordnung ersetzt die alte), in der Sicherung. Das Portal legt Ticket und Zuordnung in
einer Transaktion an; ein Projekt, das der Kunde nicht sieht, lehnt es ab, ohne dass ein Ticket
übrig bleibt. Tests: `backend/test_projekte.py`, `kundenportal/backend/test_portal.py`.
