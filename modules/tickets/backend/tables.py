"""
Die Tabellen der Tickets - gemeinsam (`scope="shared"`) wie im CRM.

Der Verlauf ist nur lesbar: er schreibt sich selbst (`signals.py`), Kommentare kommen
über `POST /api/tickets/{id}/comments` - so kann niemand einen Eintrag ändern oder löschen.

Je Unternehmen (Core 1.3.5, Stufe 3): die Tickets tragen ihr Unternehmen (`company_scoped`);
Verlauf und Anhänge folgen dem Ticket (`company_filter`) - ein Eintrag zu einem fremden Ticket ist
auch mit bekannter Kennung nicht zu lesen.
"""

from core.backend.database.tables import Table

from .models import Ticket, TicketAttachment, TicketEvent

TICKET_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "number", "parent", "display_id", "closed_at",
    "title", "description", "status", "priority", "organization_id", "contact_id", "assigned_to_id",
    # Abgeleitet - für die Liste, ohne zweite Abfrage.
    "organization_name", "contact_first_name", "contact_last_name",
    # Woher das Ticket kommt (Ticket 0.3) - gesetzt von Erweiterungen, nicht von Hand.
    "external_source", "external_id",
    # Fristen (Ticket 0.5) - gesetzt vom Verlauf und vom Zeitplan, nicht von Hand.
    "first_response_at", "response_breached_at", "resolve_breached_at",
    # Ticket 0.6: faellig mit Geschaeftszeiten (gerechnet, nicht von Hand), Kategorie und Warteschlange.
    "response_due_at", "resolve_due_at", "category", "queue",
    # Nummern Stufe 3: das Projekt beim Anlegen - nur zum Schreiben, gelesen leer (`Ticket.project_id`).
    # Ohne Wahl ordnet `projekte.tickets` das Ticket dem Projekt „Support“ seiner Organisation zu.
    "project_id",
)

EVENT_COLUMNS = (
    "id", "user_id", "created_at", "ticket_id", "kind", "body", "status_from", "status_to", "changes", "public",
    # Von einem Kunden über das Portal geschrieben.
    "from_customer",
    # Aus einem anderen System eingespielt (Ticket 0.3): Herkunft und Name des Schreibenden.
    "source", "author_name",
    # Zusammengefuehrt (Ticket 0.6): aus welchem Ticket der Eintrag kam.
    "merged_from",
)

#: Anhänge (Ticket 0.4) - nur lesbar; hochgeladen wird über `POST /api/tickets/{id}/attachments`.
ATTACHMENT_COLUMNS = (
    "id", "user_id", "created_at", "ticket_id", "event_id", "file", "name", "size", "content_type",
    "source", "external_id",
)

def follows_ticket(queryset, ids):
    """Verlauf und Anhaenge gehoeren dem Unternehmen ihres Tickets - und gehen mit ihm in den Papierkorb."""
    return queryset.filter(ticket__company_id__in=ids, ticket__deleted_at__isnull=True)


TABLES = {
    "tickets_tickets": Table(
        Ticket,
        TICKET_COLUMNS,
        readonly=("id", "user_id", "created_at", "updated_at", "number", "parent", "display_id", "closed_at", "external_source", "external_id",
                  "first_response_at", "response_breached_at", "resolve_breached_at", "response_due_at", "resolve_due_at"),
        # Nummer und Kennung prueft `backup_io.py` (frei, zur Organisation passend).
        restore_checked=("number", "parent", "display_id", "closed_at"),
        scope="shared",
        column_source={
            "organization_name": "organization.name",
            "contact_first_name": "contact.first_name",
            "contact_last_name": "contact.last_name",
        },
        search=("display_id", "title", "description", "organization__name", "contact__first_name", "contact__last_name"),
        # Zusatzfelder des Core (Einstellungen → Zusatzfelder, Core 1.3.4).
        customizable=True,
        label="tickets.title",
        label_columns=("display_id", "title"),
        row_href="/tickets/ticket/{id}",
        company_scoped=True,
        # Verlauf je Feld und Papierkorb (Core 1.3.8): wer was geaendert hat; Loeschen legt beiseite.
        history=True,
        trash=True,
        # Regeln ohne Code (Core 1.3.4): „Pflicht wenn Status = Erledigt“.
        rule_columns={
            "status": {"label": "tickets.field.status", "choices": {
                "open": "tickets.status.open", "in_progress": "tickets.status.inProgress",
                "waiting": "tickets.status.waiting", "done": "tickets.status.done"}},
            "priority": {"label": "tickets.field.priority", "choices": {
                "low": "tickets.priority.low", "normal": "tickets.priority.normal", "high": "tickets.priority.high"}},
        },
    ),
    "tickets_events": Table(
        TicketEvent,
        EVENT_COLUMNS,
        readonly=EVENT_COLUMNS,
        scope="shared",
        read_only=True,
        company_scoped=True,
        company_filter=follows_ticket,
    ),
    "tickets_attachments": Table(
        TicketAttachment,
        ATTACHMENT_COLUMNS,
        readonly=ATTACHMENT_COLUMNS,
        scope="shared",
        read_only=True,
        company_scoped=True,
        company_filter=follows_ticket,
    ),
}
