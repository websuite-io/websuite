from django.apps import AppConfig


class TicketsZufriedenheitConfig(AppConfig):
    """
    Zufriedenheit (`tickets.zufriedenheit`, Ticket 0.7): nach „erledigt“ bewertet der Kunde mit 1 bis 5
    Sternen - ueber den Link in der Mail (ohne Anmeldung) oder im Portal. Die Tickets kennen die
    Erweiterung nicht: sie hoert auf `ticket_event_created`, meldet eine Tabelle (nur lesbar), zwei Router
    und das Ereignis `tickets.rating.submitted` an - alles mit ihrer Kennung, aus heisst aus.
    """

    name = "modules.tickets.extensions.zufriedenheit.backend"
    label = "tickets_zufriedenheit"
    verbose_name = "Tickets: Zufriedenheit"

    def ready(self):
        from core.backend.registry import (connect_receiver, register_backup, register_event, register_router,
                                           register_tables)
        from modules.tickets.public import ticket_event_created

        from .api import link_router, portal_router
        from .ratings import EVENT, MODULE, on_ticket_event
        from .tables import TABLES

        register_tables(TABLES, module=MODULE)
        from .backup_io import RatingsBackup

        register_backup(RatingsBackup(), module=MODULE)
        # Der Link aus der Mail - ohne Anmeldung (`ANONYMOUS` im Sicherheitsvertrag), CSRF wie die Anmeldung.
        register_router("/tickets-zufriedenheit", link_router, module=MODULE, public=True)
        # Im Portal: die Erweiterung nennt `kundenportal` in `depends_on` und hat `portal` - so erreicht ein
        # Zugang des Kunden-Portals diesen Router (`platform.portal.serves_portal`).
        register_router("/tickets-zufriedenheit/portal", portal_router, module=MODULE, portal=True)
        connect_receiver(ticket_event_created, on_ticket_event, module=MODULE, dispatch_uid="tickets.zufriedenheit.ask")
        # Eine Mail statt zwei (Kunden-Portal 0.6): der Link steht in der Mail „erledigt“ des Portals.
        from modules.kundenportal.public import register_done_mail_part

        from .ratings import done_mail_part

        register_done_mail_part(done_mail_part, module=MODULE)
        # Demo-Daten (Core 1.3.7): Bewertungen zu erledigten Tickets der Demo - nach den Tickets.
        from core.backend.registry import register_demo_data

        from . import demo

        register_demo_data(MODULE, create=demo.create, label="tickets.zufriedenheit.demo", order=41, after=("tickets",))
        register_event(EVENT, label="tickets.zufriedenheit.event", module=MODULE,
                       example={"id": "9", "number": "O12T9", "score": 4, "via": "mail", "organization_id": "12",
                                "organization_name": "Muster GmbH", "company_id": "7", "commented": True})
