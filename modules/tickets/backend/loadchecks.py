"""
Messpunkte der Tickets fuer den Leistungstest (Core 1.3.8, `register_load_check`) - die Liste mit
Filtern, wie die Seite Tickets sie laedt, die Tickets einer Organisation und der Verlauf eines Tickets;
dazu das Speichern der Fristen (Ticket 1.0) - bei vielen offenen Tickets rechnet der Zeitplan.
Ziel aus dem Plan fuer 1.0: 100 000 Tickets.
"""


def _one_ticket(context):
    from .models import Ticket

    return Ticket.objects.order_by("-number").values_list("pk", "organization_id").first()


def _events(context):
    found = _one_ticket(context)
    return f"/api/db/tickets_events?ticket_id=eq.{found[0]}&order=created_at" if found else None


def _organization(context, status="status=neq.done"):
    """Wie die Seite der Organisation im CRM: offene bzw. erledigte, die neuesten 50 mit der Zahl aller."""
    found = _one_ticket(context)
    if not found or not found[1]:
        return None
    return (f"/api/db/tickets_tickets?select=*&count=exact&organization_id=eq.{found[1]}&{status}"
            "&order=updated_at.desc&limit=50")


def _organization_done(context):
    return _organization(context, "status=eq.done")


CHECKS = [
    {"name": "tickets.list", "label": "Tickets: Liste (offen, 50, mit Zahl)",
     "path": "/api/db/tickets_tickets?select=*&count=exact&status=in.(open,in_progress,waiting)&order=updated_at.desc&limit=50",
     "max_ms": 1000, "max_queries": 15},
    {"name": "tickets.list.filter", "label": "Tickets: Filter Priorität und Zuständig",
     "path": "/api/db/tickets_tickets?count=exact&priority=eq.high&status=neq.done&order=created_at.desc&limit=50",
     "max_ms": 1000, "max_queries": 15},
    {"name": "tickets.list.search", "label": "Tickets: Suche in der Liste",
     "path": "/api/db/tickets_tickets?count=exact&q=Drucker&order=updated_at.desc&limit=50", "max_ms": 1000, "max_queries": 15},
    {"name": "tickets.organization", "label": "Tickets einer Organisation (offen, 50, mit Zahl)", "path": _organization,
     "max_ms": 300, "max_queries": 15},
    {"name": "tickets.organization.done", "label": "Tickets einer Organisation (erledigt, 50, mit Zahl)",
     "path": _organization_done, "max_ms": 300, "max_queries": 15},
    {"name": "tickets.events", "label": "Tickets: Verlauf eines Tickets", "path": _events, "max_ms": 300, "max_queries": 15},
    {"name": "tickets.export", "label": "Tickets: Export (CSV, offene mit hoher Priorität)",
     "path": "/api/export/tickets_tickets?format=csv&priority=eq.high&status=neq.done", "max_ms": 15000, "max_queries": 30},
    {"name": "tickets.sla.save", "label": "Tickets: Fristen speichern (Fälligkeiten neu)", "path": "/api/tickets/sla",
     "method": "PUT", "body": {"enabled": True, "targets": {"high": {"response": 60, "resolve": 480}, "normal": {"response": 240}}},
     "max_ms": 1000, "max_queries": 30},
]
