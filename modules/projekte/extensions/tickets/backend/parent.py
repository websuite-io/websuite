"""
Jedes neue Ticket kommt an ein Projekt (Nummern Stufe 3, CRM 0.7) - solange diese Erweiterung an ist.

Die Tickets fragen beim Anlegen (`tickets/public`, `register_ticket_parent`); hier steht die Regel,
fuer jeden Weg gleich (Formular im Team, `/api/db`, MCP, Formulare der Webseite, Kunden-Portal,
Abgleich mit Deck oder Helpdesk):

1. Ein gewaehltes Projekt (`project_id`) - es muss es geben, es muss zur Organisation des Tickets
   gehoeren, und wer gerade schreibt (`current_actor`, gesetzt von `/api/db` und MCP), muss das Modul
   Projekte sehen duerfen (Einstellungen → Gruppen). Hat das Ticket keine Organisation, bekommt es
   die des Projekts.
2. Sonst das Projekt, dessen Kennung der Aufrufer vorn in der Nummer will (das Kunden-Portal, das
   nur Projekte nennt, die der Kunde sieht) - an der Organisation des Tickets.
3. Sonst das Projekt „Support“ der Organisation, angelegt beim ersten Bedarf.
4. Ohne Organisation und ohne Projekt: keines - die Nummer bleibt `T{n}`.

Je Unternehmen (Core 1.3.5, Stufe 3): das Projekt muss dem Unternehmen des Tickets gehoeren - ein
fremdes „gibt es nicht“; „Support“ gibt es je Organisation und Unternehmen.

Die Nummer des Tickets beginnt mit der Kennung des Projekts (`O10012P1001PR4T1`, `n` je Projekt);
die Zuordnung (`TicketLink`) entsteht in derselben Transaktion.
"""

from core.backend.database.actor import current_actor
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.registry.access import is_allowed
from modules.projekte.public import support_project, ticket_project
from modules.tickets.public import Placement

from .models import TicketLink


class TicketParent:
    def place(self, ticket, choice, hint):
        project = None
        if choice:
            # Wer die Projekte nicht sehen darf, waehlt keines - dieselbe Meldung wie ohne Projekt, damit
            # sich nicht ausprobieren laesst, welche es gibt. Ohne Akteur (Befehle, Uebernahme) gilt die Wahl.
            actor = current_actor()
            if actor is not None and not is_allowed(actor, "projekte"):
                raise DataRuleError(tr("Dieses Projekt gibt es nicht."))
            project = ticket_project(project_id=choice)
            if project is None or str(project.company_id) != str(ticket.company_id):
                raise DataRuleError(tr("Dieses Projekt gibt es nicht."))
            if ticket.organization_id and project.organization_id and \
                    str(ticket.organization_id) != str(project.organization_id):
                raise DataRuleError(tr("Ticket und Projekt gehören zu verschiedenen Organisationen."))
            if not ticket.organization_id and project.organization_id:
                ticket.organization_id = project.organization_id
        elif hint and ticket.organization_id:
            project = ticket_project(number=hint, organization_id=ticket.organization_id)
            if project is not None and str(project.company_id) != str(ticket.company_id):
                project = None
        if project is None:
            if not ticket.organization_id:
                return None
            project = support_project(ticket.organization_id, ticket.company_id)

        def attach(saved):
            TicketLink.objects.update_or_create(ticket_id=saved.pk, defaults={"project": project})

        return Placement(prefix=project.display_id, attach=attach)
