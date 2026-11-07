"""
Nummern Stufen 2 und 3 (CRM 0.7) beim einmaligen Umstellen (`projekte_nummern_umstellen`):

- `on_project_renumbered`: ein Projekt hat eine neue Kennung - die Tickets, deren Nummer mit der alten
  beginnt, beginnen danach mit der neuen (`O13418PR1T2` -> `O13418PR4T2`).
- `on_projects_renumbered`: am Ende - Tickets ohne Projekt, aber mit Organisation, kommen in das
  Projekt „Support“ ihrer Organisation; jedes Ticket an einem Projekt, dessen Nummer nicht mit dem
  Projekt beginnt, bekommt die naechste darunter. Tickets ohne Organisation und ohne Projekt bleiben
  `T{n}`.
"""

from modules.projekte.public import support_project
from modules.tickets.public import move_ticket_under, replace_ticket_prefix, ticket_numbering

from .models import TicketLink


def on_project_renumbered(sender, project_id, old, new, **kwargs) -> dict:
    count = replace_ticket_prefix(old, new)
    return {"tickets": count} if count else {}


def on_projects_renumbered(sender, **kwargs) -> dict:
    links = {str(link.ticket_id): link.project for link in TicketLink.objects.select_related("project")}
    supports, into_support, renumbered = {}, 0, 0
    for row in ticket_numbering():
        project = links.get(row["id"])
        if project is None:
            if not row["organization_id"]:
                continue
            # Je Unternehmen (Core 1.3.5): „Support“ der Organisation im Unternehmen des Tickets.
            key = (row["organization_id"], row["company_id"])
            if key not in supports:
                supports[key] = support_project(*key)
            project = supports[key]
            TicketLink.objects.create(ticket_id=row["id"], project=project)
            into_support += 1
        if move_ticket_under(row["id"], project.display_id):
            renumbered += 1
    counts = {"tickets_into_support": into_support, "tickets_renumbered": renumbered}
    return {label: count for label, count in counts.items() if count}
