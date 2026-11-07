# Ticket 0.2 — Antworten an Kunden

**Status:** ✅ fertig (19.10.2026). Braucht Core 1.0.2. Für das [Kunden-Portal 0.1](../../../kunden-portal/roadmap/v0-1/index.md).

## Neu in dieser Version

- **Neu:** **Antwort an Kunden wählen:** beim Kommentieren wählst du „An den Kunden“ — sonst bleibt es eine interne Notiz.
- **Neu:** **Verlauf farbig:** Antworten an Kunden und Nachrichten von Kunden sind im Verlauf farbig abgesetzt.

Bis 0.1 ist jeder Kommentar intern. Sobald Kunden ihre Tickets im Portal sehen, muss das Team
unterscheiden, was der Kunde lesen darf.

| Punkt | Status |
|---|---|
| [Antwort oder interne Notiz](#antwort-oder-interne-notiz) | ✅ |
| [Schnittstelle für das Portal](#schnittstelle-für-das-portal) | ✅ |

## Antwort oder interne Notiz

**Heute** ist jeder Kommentar für das Team. **Umsetzung:** `TicketEvent.public` (Vorgabe:
nein — was schon da ist, bleibt intern). Im Feld für den Kommentar ein Schalter
„An den Kunden“; Antworten an Kunden stehen im Verlauf erkennbar anders als Notizen.
Was ein Kunde im Portal schreibt, ist immer öffentlich und als Kunde erkennbar.
Kunden sehen: angelegt, Statuswechsel und öffentliche Kommentare — keine Änderungen
(Zuteilung, Priorität) und keine Notizen.

## Schnittstelle für das Portal

`modules/tickets/public/` für Module mit `depends_on: ["tickets"]`: die Tickets einer
Organisation, ein Ticket nur, wenn es zu dieser Organisation gehört, Anlegen und Antworten als
Kunde, der Verlauf ohne Internes. Geprüft wird die Organisation hier, nicht im Portal —
so kann das Portal sie nicht vergessen.

**Fertig, wenn** ein Kunde über diese Schnittstelle kein fremdes Ticket und keine Notiz erreicht
(Test je Funktion).

✅ **Erledigt** (19.10.2026): `TicketEvent.public` und `from_customer` (Migration
`tickets.0002`), Schalter im Verlauf, `POST /api/tickets/{id}/comments` mit `public`, MCP
`tickets_comment` mit `public`. `modules/tickets/public/`: `customer_tickets`,
`customer_ticket`, `create_customer_ticket`, `add_customer_reply` — immer mit der Organisation,
fremde Tickets sind `TicketNotFound`. Eine Antwort des Kunden öffnet ein erledigtes oder
wartendes Ticket wieder.

