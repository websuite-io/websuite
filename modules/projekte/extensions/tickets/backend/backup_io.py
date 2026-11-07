"""
Was die Erweiterung zur Sicherung beitraegt: die Zuordnungen Ticket → Projekt. Nach den Projekten
(Reihenfolge 43) und den Tickets (40). Eingelesen wird nur, was fehlt; ein Ticket oder Projekt, das
es nicht gibt, faellt weg.
"""

from django.apps import apps

from core.backend.platform.backup import as_uuid

from .models import TicketLink


def _fits(project, ticket) -> bool:
    """Gehoeren Projekt und Ticket (je `(unternehmen, organisation)`) zusammen - wie in `TicketLink.save`?"""
    if str(project[0]) != str(ticket[0]):
        return False
    return not (project[1] and ticket[1] and str(project[1]) != str(ticket[1]))


class TicketLinksBackup:
    module = "projekte.tickets"
    order = 43

    def tables(self):
        return ("projekte_ticket_links",)

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - wie bei den Projekten."""

    def restore(self, user, data, open_file, written_paths):
        # Nur Projekte und Tickets der Unternehmen des Kontos (wie `with_companies`), und nur, was auch
        # `TicketLink.save` erlaubt: dasselbe Unternehmen, dieselbe Organisation - `bulk_create` ruft es nicht.
        from core.backend.database.companies import member_ids

        mine = member_ids(user)
        projects = {pk: (company, org) for pk, company, org in apps.get_model("projekte", "Project").objects
                    .filter(company_id__in=mine).values_list("pk", "company_id", "organization_id")}
        skipped = 0
        Ticket = TicketLink._meta.get_field("ticket").related_model
        tickets_known = {pk: (company, org) for pk, company, org in Ticket.objects.filter(company_id__in=mine)
                         .values_list("pk", "company_id", "organization_id")}
        linked = set(TicketLink.objects.values_list("ticket_id", flat=True))
        new_links = []
        for row in data.get("projekte_ticket_links") or []:
            pk, project, ticket = as_uuid(row.get("id")), as_uuid(row.get("project_id")), as_uuid(row.get("ticket_id"))
            if pk is None or project not in projects or ticket not in tickets_known or ticket in linked \
                    or not _fits(projects[project], tickets_known[ticket]):
                skipped += pk is not None
                continue
            new_links.append(TicketLink(id=pk, project_id=project, ticket_id=ticket))
            linked.add(ticket)
        TicketLink.objects.bulk_create(new_links)

        written = {"Tickets an Projekten": len(new_links)}
        if skipped:
            written["Tickets an Projekten: schon vorhanden oder ohne Bezug"] = skipped
        return written
