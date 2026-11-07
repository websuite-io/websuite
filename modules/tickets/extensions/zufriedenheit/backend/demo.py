"""
Demo-Daten der Zufriedenheit: zu den meisten erledigten Tickets der Demo eine Bewertung (meist 4 oder 5
Sterne, manchmal mit einem Satz), mit Datum im Ereignisspeicher - fuer die Kennzahl in KPI.
"""

from datetime import timedelta

from core.backend.i18n import tr_later
from core.backend.platform import event_log

from .models import TicketRating
from .ratings import EVENT, MODULE

COMMENTS = ["Schnell und freundlich, danke!", "Hat etwas gedauert, aber jetzt läuft es.", "Super erklärt.", "", "", ""]
SCORES = [5, 5, 5, 4, 4, 4, 3, 2]


def create(context) -> dict:
    from modules.tickets.public import Ticket

    rng = context.random(MODULE)
    count = 0
    for ticket in Ticket.objects.filter(status=Ticket.DONE, external_source="").select_related("organization").order_by("pk"):
        if TicketRating.objects.filter(ticket=ticket).exists() or rng.random() < 0.25:
            continue
        rated = min(context.now, (ticket.closed_at or context.now) + timedelta(hours=rng.randint(1, 48)))
        score, comment, via = rng.choice(SCORES), rng.choice(COMMENTS), rng.choice(["mail", "portal"])
        TicketRating.objects.create(ticket=ticket, score=score, comment=comment, via=via, rated_at=rated,
                                    sent_to=ticket.contact.email if ticket.contact_id and ticket.contact else "")
        event_log.record(EVENT, source=MODULE, subject_type="tickets.ticket", subject_id=str(ticket.pk), at=rated,
                         properties={"id": str(ticket.pk), "number": ticket.display_id, "score": score, "via": via,
                                     "organization_id": str(ticket.organization_id or ""),
                                     "company_id": str(ticket.company_id), "commented": bool(comment)},
                         company=ticket.company_id)
        count += 1
    return {"summary": tr_later("{count} Bewertungen", count=count)}
