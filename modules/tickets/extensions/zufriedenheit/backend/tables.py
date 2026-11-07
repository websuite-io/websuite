"""Die Bewertungen fuer das Team - nur lesbar, je Unternehmen wie ihr Ticket (`/api/db`)."""

from core.backend.database.tables import Table

from .models import TicketRating

COLUMNS = ("id", "ticket_id", "created_at", "sent_to", "score", "comment", "rated_at", "via")


def follows_ticket(queryset, ids):
    return queryset.filter(ticket__company_id__in=ids, ticket__deleted_at__isnull=True)


TABLES = {
    "tickets_zufriedenheit_ratings": Table(
        TicketRating,
        COLUMNS,
        readonly=COLUMNS,
        scope="shared",
        read_only=True,
        company_scoped=True,
        company_filter=follows_ticket,
        label="tickets.zufriedenheit.table",
    ),
}
