"""
Tickets an Projekten (Projekt 0.3, seit 21.10.2026 eine Erweiterung).

Die Tabelle heisst weiter `projekte_ticketlink` (`db_table`) - beim Umzug aus dem Modul wurde
keine Zeile bewegt, nur Django lernte, wem das Modell gehoert (Migrationen
`projekte.0004` und `projekte_tickets.0001`, beide `SeparateDatabaseAndState`).
"""

from django.conf import settings
from django.db import models

from core.backend.database.errors import DataRuleError
from core.backend.database.models import Owned
from core.backend.i18n import tr


class TicketLink(Owned):
    """Ein Ticket gehoert zu einem Projekt - hoechstens zu einem. Die Tickets wissen nichts davon."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    project = models.ForeignKey("projekte.Project", on_delete=models.CASCADE, related_name="ticket_links")
    ticket = models.OneToOneField("tickets.Ticket", on_delete=models.CASCADE, related_name="+")

    class Meta:
        db_table = "projekte_ticketlink"
        ordering = ("-created_at",)

    def save(self, *args, **kwargs):
        ticket_org = self.ticket.organization_id
        if ticket_org and self.project.organization_id and str(ticket_org) != str(self.project.organization_id):
            raise DataRuleError(tr("Ticket und Projekt gehören zu verschiedenen Organisationen."))
        # Je Unternehmen (Core 1.3.5): ein Projekt eines anderen Unternehmens gibt es fuer das Ticket nicht.
        if str(self.ticket.company_id) != str(self.project.company_id):
            raise DataRuleError(tr("Dieses Projekt gibt es nicht."))
        return super().save(*args, **kwargs)
