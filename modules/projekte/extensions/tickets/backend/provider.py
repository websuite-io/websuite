"""Was die Erweiterung `projekte/public` anbietet - die Tickets eines Projekts, eine Zuordnung."""

from django.core.exceptions import ValidationError

from .models import TicketLink


class TicketLinks:
    def customer_tickets(self, project) -> list[dict]:
        # Nur Tickets der eigenen Organisation - verknuepfen kann jedes Teamkonto, auch fremde oder
        # interne (Sicherheits-Review 21.10.2026). Und nur, was der Kunde auch in seiner Liste sieht: des
        # Unternehmens des Projekts, nicht im Papierkorb - die Verknuepfung blendet ihn nicht von selbst aus.
        return [
            {"id": str(link.ticket_id), "number": link.ticket.display_id, "title": link.ticket.title,
             "status": link.ticket.status}
            for link in TicketLink.objects.filter(project=project, ticket__organization_id=project.organization_id,
                                                  ticket__company_id=project.company_id,
                                                  ticket__deleted_at__isnull=True)
            .select_related("ticket")
        ]

    def project_ids(self, ticket_ids) -> dict[str, str]:
        """Für die Rechte im Kunden-Portal: zu welchem Projekt jedes dieser Tickets gehört."""
        try:
            rows = TicketLink.objects.filter(ticket_id__in=list(ticket_ids)).values_list("ticket_id", "project_id")
            return {str(ticket): str(project) for ticket, project in rows}
        except (ValueError, ValidationError):
            return {}

    def link(self, project, ticket_id) -> None:
        TicketLink.objects.update_or_create(ticket_id=ticket_id, defaults={"project": project})
