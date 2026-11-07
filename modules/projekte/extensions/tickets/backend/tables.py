"""Die Tabelle der Zuordnungen - gemeinsam (`scope="shared"`) wie die Projekte, mit den Angaben des Tickets."""

from core.backend.database.tables import Table

from .models import TicketLink


def follows_ticket(queryset, ids):
    """Eine Zuordnung gehoert dem Unternehmen ihres Tickets (Core 1.3.5)."""
    return queryset.filter(ticket__company_id__in=ids)


def sees_tickets(user):
    """
    Die Zuordnungen tragen Nummer, Titel und Stand des Tickets - es gibt sie nur fuer Konten, die auch
    die Tickets sehen duerfen (Einstellungen → Gruppen). Die Tuer der Erweiterung fragt nur die Projekte.
    """
    from core.backend.registry.access import is_allowed

    return "write" if is_allowed(user, "tickets") else None


TABLES = {
    "projekte_ticket_links": Table(
        TicketLink,
        ("id", "created_at", "project_id", "ticket_id",
         # Abgeleitet - fuer die Liste am Projekt, ohne zweite Abfrage.
         "ticket_number", "ticket_title", "ticket_status", "project_name", "project_display_id"),
        readonly=("id", "created_at", "ticket_number", "ticket_title", "ticket_status", "project_name",
                  "project_display_id"),
        scope="shared",
        upsert_on="ticket_id",
        company_scoped=True,
        company_filter=follows_ticket,
        access=sees_tickets,
        column_source={
            "ticket_number": "ticket.display_id", "ticket_title": "ticket.title", "ticket_status": "ticket.status",
            "project_name": "project.name", "project_display_id": "project.display_id",
        },
    ),
}
