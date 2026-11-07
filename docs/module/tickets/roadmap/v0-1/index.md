# Ticket 0.1 — Tickets lokal

**Status:** ✅ fertig (19.10.2026). Braucht Core 1.0.2 (gemeinsame Tabellen, Datentabelle,
[Beiträge zu Seiten anderer Module](../../../../roadmap/v1-3/index.md#beiträge-zu-seiten-anderer-module))
und [CRM 0.1](../../../crm/roadmap/v0-1/index.md) für Organisation und Kontakt.

## Neu in dieser Version

- **Neu:** **Neue App Tickets:** die App **Tickets** — Anliegen von Kunden mit Nummer (T1, T2 …), Status, Priorität und Zuteilung, Liste mit Filtern und Suche.
- **Neu:** **Verlauf am Ticket:** jedes Ticket hat einen **Verlauf** mit Kommentaren, Statuswechseln und Änderungen.
- **Neu:** **Tickets im CRM:** auf der Seite einer Organisation im CRM stehen ihre Tickets; dort legt man auch neue an.

| Punkt | Status |
|---|---|
| Modul `modules/tickets/` (Label `tickets`, `depends_on: ["crm"]`), gemeinsame Tabellen wie im CRM | ✅ |
| Ticket, Kommentar, Statuswechsel als Verlauf (Muster: Chronik in `modules/crm/backend/signals.py`) | ✅ |
| Liste mit Filter und Suche, Detailseite, Anlegen aus der Organisation im CRM | ✅ |
| Sicherungsbeitrag, MCP-Werkzeuge (`tickets_*`) wie bei Skript und CRM | ✅ |

**Fertig, wenn** ein Ticket an einer Organisation angelegt, zugeteilt, kommentiert und erledigt
werden kann und alles im Verlauf steht.

✅ **Erledigt** (19.10.2026):

- **Entschieden:** ein Ticket hängt an einer **Organisation** (optional mit Kontakt), nicht am
  Lead. Status: offen, in Arbeit, wartet, erledigt; Priorität: niedrig, normal, hoch.
- Modelle `Ticket` (Nummer `T<n>`, `closed_at` beim Erledigen) und `TicketEvent`; der Verlauf
  schreibt sich in `signals.py`. Organisation und Kontakt als Fremdschlüssel auf `crm.*` —
  importiert wird aus dem CRM nichts. Eine gelöschte Organisation lässt ihre Tickets stehen.
- Tabellen `tickets_tickets` (gemeinsam) und `tickets_events` (nur lesen); Kommentare über
  `POST /api/tickets/{id}/comments`, damit niemand einen Eintrag ändert oder löscht.
- Liste mit der Datentabelle des Core (Status, Priorität, Zuteilung, Anlagedatum), Detailseite
  mit „Erledigen“ als primärem Knopf, Karte „Tickets“ auf der Organisation über den Platz
  `crm.organization` — das CRM kennt die Tickets nicht.
- Sicherung (nur Fehlendes herein, „Alles ersetzen“ löscht nichts) und MCP-Werkzeuge
  `tickets_list`, `tickets_get`, `tickets_create`, `tickets_update`, `tickets_comment`.
