"""
Tickets in der Suche ueber alle Module (Core 1.3.8, `register_search`) - Nummer (auch mit Strichen, `O3305-PR1-T1`), Betreff, Organisation.

Nur, was das Konto ueber `/api/db` lesen darf (`base_queryset`: Unternehmen, Papierkorb). Eine alte
Nummer nach dem Zusammenfuehren findet das Ziel. Interne Notizen durchsucht dies nicht - dafuer ist die
Suche in der Liste da.
"""

from django.db.models import Q

from core.backend.database.db_api import base_queryset
from core.backend.database.numbers import number_condition
from core.backend.registry import TABLES


def search(user, text: str, limit: int) -> list[dict]:
    text = (text or "").strip()[:100]
    if not text:
        return []
    from .models import TicketAlias

    tickets = base_queryset(TABLES["tickets_tickets"], user).select_related("organization")
    aliases = TicketAlias.objects.filter(display_id__iexact=text).values("target_id")
    condition = (Q(display_id__iexact=text) | Q(title__icontains=text) | Q(organization__name__icontains=text)
                 | Q(pk__in=aliases))
    dashed = number_condition("display_id", text)
    if dashed is not None:
        condition |= dashed
    return [
        {"title": ticket.title, "kind": "tickets.search.ticket", "href": f"/tickets/ticket/{ticket.pk}",
         "number": ticket.display_id, "detail": ticket.organization.name if ticket.organization_id else ""}
        for ticket in tickets.filter(condition).order_by("-updated_at")[:limit]
    ]
