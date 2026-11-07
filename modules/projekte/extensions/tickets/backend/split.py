"""
Ein Ticket wird aufgeteilt (Ticket 0.7, `ticket_split` in `tickets/public`): das neue Ticket kommt in
das Projekt, in dem das alte **jetzt** steht (Projekt 1.0).

Die Tickets legen das neue unter dieselbe Nummer davor wie das alte (`parent_hint`), und `parent.py`
ordnet es dem Projekt dieser Nummer zu. Wurde das alte Ticket inzwischen in ein anderes Projekt
verschoben, bleibt seine Nummer, aber sein Projekt ist ein anderes - hier zieht das neue mit. Die Nummer
des neuen bleibt wie die des alten (sie nennt, woher das Anliegen kam); das gilt auch fuer das alte.

Laeuft in derselben Transaktion wie das Aufteilen und nur, solange `projekte.tickets` an ist
(`connect_receiver`). Organisation und Unternehmen sind beim neuen dieselben wie beim alten - die
Pruefung in `TicketLink.save` haelt trotzdem.
"""

from .models import TicketLink


def on_ticket_split(sender, source_id, target_id, **kwargs) -> None:
    project_id = TicketLink.objects.filter(ticket_id=source_id).values_list("project_id", flat=True).first()
    if project_id is None:
        return
    link = TicketLink.objects.filter(ticket_id=target_id).first()
    if link is None:
        TicketLink.objects.create(ticket_id=target_id, project_id=project_id, user=kwargs.get("user"))
    elif link.project_id != project_id:
        link.project_id = project_id
        link.save()
