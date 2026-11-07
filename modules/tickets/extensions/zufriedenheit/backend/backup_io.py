"""
Die Bewertungen in der Sicherung - exportiert wie `/api/db` sie zeigt (ohne Geheimnis des Links).

Eingelesen wird nur, was fehlt, und nur zu einem Ticket, das es gibt; ein Link aus der Mail gilt nach dem
Rueckspielen nicht mehr (das Geheimnis ist nie in der Datei). Sterne nur 1 bis 5.
"""

from core.backend.platform.backup import as_time, as_uuid

from .models import TicketRating


class RatingsBackup:
    module = "tickets.zufriedenheit"
    #: Nach den Tickets.
    order = 41

    def tables(self):
        return ("tickets_zufriedenheit_ratings",)

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - wie bei den Tickets, die allen gehoeren."""

    def restore(self, user, data, open_file, written_paths):
        from modules.tickets.public import Ticket

        tickets = set(Ticket.objects.values_list("pk", flat=True))
        taken = set(TicketRating.objects.values_list("ticket_id", flat=True))
        written = 0
        for row in data.get("tickets_zufriedenheit_ratings") or []:
            if not isinstance(row, dict):
                continue
            ticket = as_uuid(row.get("ticket_id"))
            if ticket not in tickets or ticket in taken:
                continue
            score = row.get("score")
            score = score if isinstance(score, int) and not isinstance(score, bool) and 1 <= score <= 5 else None
            via = row.get("via") if row.get("via") in (TicketRating.MAIL, TicketRating.PORTAL) else ""
            TicketRating.objects.create(
                ticket_id=ticket, score=score, comment=str(row.get("comment") or "")[:TicketRating.MAX_COMMENT],
                rated_at=as_time(row.get("rated_at")) if score else None, via=via if score else "",
                sent_to=str(row.get("sent_to") or "")[:254], token_hash="", expires_at=None)
            taken.add(ticket)
            written += 1
        return {"tickets_zufriedenheit_ratings": written}
