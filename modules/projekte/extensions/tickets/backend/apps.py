from django.apps import AppConfig


class TicketsAnProjektenConfig(AppConfig):
    """
    Tickets an Projekten - eine Erweiterung der Projekte: am Ticket das Projekt waehlen, am Projekt
    seine Tickets sehen. Braucht das Modul Tickets (`depends_on`); die Projekte selbst brauchen es
    dann nicht. Das Label ist `projekte_tickets`; die Tabelle heisst weiter `projekte_ticketlink`.
    """

    name = "modules.projekte.extensions.tickets.backend"
    label = "projekte_tickets"
    verbose_name = "Projekte: Tickets"

    def ready(self):
        from core.backend.registry import connect_receiver, register_backup, register_tables
        from modules.projekte.public import project_renumbered, projects_renumbered, register_ticket_links
        from modules.tickets.public import register_ticket_parent, ticket_split

        from .backup_io import TicketLinksBackup
        from .provider import TicketLinks
        from .tables import TABLES

        module = "projekte.tickets"
        register_tables(TABLES, module=module)
        register_backup(TicketLinksBackup(), module=module)
        # Das Kunden-Portal zeigt die Tickets eines Projekts und haengt neue an - ueber `projekte/public`.
        register_ticket_links(TicketLinks(), module=module)
        # Nummern Stufe 3 (CRM 0.7): jedes neue Ticket kommt an ein Projekt, ohne Wahl an „Support“.
        from .parent import TicketParent

        register_ticket_parent(TicketParent(), module=module)
        # Beim einmaligen Umstellen der Projekte ziehen die Tickets mit (`renumber.py`).
        from . import renumber

        connect_receiver(project_renumbered, renumber.on_project_renumbered, module=module,
                         dispatch_uid="projekte_tickets_project_renumbered")
        connect_receiver(projects_renumbered, renumber.on_projects_renumbered, module=module,
                         dispatch_uid="projekte_tickets_projects_renumbered")
        # Aufteilen (Ticket 0.7): das neue Ticket kommt in das Projekt, in dem das alte jetzt steht.
        from .split import on_ticket_split

        connect_receiver(ticket_split, on_ticket_split, module=module, dispatch_uid="projekte_tickets_ticket_split")
