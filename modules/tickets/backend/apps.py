from django.apps import AppConfig


class TicketsConfig(AppConfig):
    """
    Tickets - Anliegen einer Organisation aus dem CRM, mit Verlauf.

    Gemeinsame Daten wie im CRM (`scope="shared"`): das Team sieht alle Tickets.
    Organisation und Kontakt kommen aus dem CRM (`depends_on`), verknüpft nur über
    Fremdschlüssel als Text (`"crm.Organization"`) - importiert wird aus dem CRM nichts.
    """

    name = "modules.tickets.backend"
    label = "tickets"
    verbose_name = "Tickets"

    def ready(self):
        from core.backend.registry import (connect_receiver, register_backup, register_mcp_tools, register_router,
                                           register_schedule, register_tables)
        from modules.crm.public import organization_renumbered

        from . import attachments, events, signals  # noqa: F401 - der Verlauf schreibt sich selbst, und meldet sich
        from .api import merge_router, router, split_router
        from .backup_io import TicketsBackup
        from .mcp_tools import TOOLS
        from .tables import TABLES

        register_tables(TABLES, module="tickets")

        # Onboarding (Core 1.3.8): erledigt, sobald das Konto selbst so etwas angelegt hat - auch vorher schon.
        from core.backend.registry import register_onboarding_check, register_practice

        # Antworten schreibt nur in die Datenbank; Mail und Abgleiche gehen erst nach `on_commit` - im
        # Uebungsmodus also nie. Anhaenge nicht (Dateien).
        register_practice("/api/tickets/{ticket_id}/comments", module="tickets")

        from .models import Ticket, TicketEvent

        register_onboarding_check("tickets.ticket-anlegen", lambda user: Ticket.objects.filter(user=user).exists(), module="tickets",
                                  who=lambda: Ticket.objects.values_list("user_id", flat=True).distinct())
        register_onboarding_check("tickets.antworten", lambda user: TicketEvent.objects.filter(user=user, kind=TicketEvent.COMMENT).exists(), module="tickets",
                                  who=lambda: TicketEvent.objects.filter(kind=TicketEvent.COMMENT)
                                  .values_list("user_id", flat=True).distinct())
        # Formulare der Webseite (Ticket 0.5): Verwaltung, und die oeffentliche Adresse der Einsendungen.
        from .webforms import hook_router, router as forms_router

        register_router("/tickets/hook", hook_router, module="tickets", public=True, webhook=True)
        # Die Verwaltung nur mit Sitzung - eine Formular-Adresse ist ein Eingang ohne Anmeldung (Ticket 1.0).
        register_router("/tickets/webforms", forms_router, module="tickets", session_only=True)
        register_router("/tickets", router, module="tickets")
        # Zusammenfuehren (Ticket 0.6): nur mit Sitzung - nie mit einem API-Schluessel oder MCP.
        register_router("/tickets/merge", merge_router, module="tickets", session_only=True)
        # Aufteilen (Ticket 0.7): ebenso nur mit Sitzung.
        register_router("/tickets/split", split_router, module="tickets", session_only=True)
        register_backup(TicketsBackup(), module="tickets")
        # Suche ueber alle Module (Core 1.3.8) - Nummer, Betreff, Organisation.
        from core.backend.registry import register_search

        from .search import search

        register_search("tickets", search)
        register_mcp_tools(TOOLS, module="tickets")

        # Fristen (Ticket 0.5): verstrichene melden, alle fuenf Minuten.
        from . import sla

        register_schedule("tickets.sla", label="tickets.sla.schedule", every=5, job=sla.check, module="tickets")
        # Faelligkeiten neu rechnen (Ticket 1.0), wenn das Speichern der Fristen es bei vielen Tickets abgab.
        register_schedule("tickets.sla.refresh", label="tickets.sla.refreshSchedule", every=1, job=sla.refresh_pending,
                          module="tickets")

        # Ereignisse fuer andere Programme, als Webhook ueber den Core (Automationen, n8n).
        from . import webhook_events

        webhook_events.register()

        # Eine Organisation hat einmal eine neue Nummer bekommen (CRM, KontaktID): die Tickets ziehen mit.
        from . import renumber

        connect_receiver(organization_renumbered, renumber.on_organization_renumbered, module="tickets",
                         dispatch_uid="tickets_organization_renumbered")

        # Demo-Daten (Core 1.3.7) - nur auf einer Demo-Instanz (`MODULSTACK_DEMO=1`).
        from core.backend.registry import register_demo_data

        from . import demo

        register_demo_data("tickets", create=demo.create, label="demo.data.tickets", order=40, after=("crm", "projekte"))

        # Leistungstest (Core 1.3.8) - Messpunkte mit Grenzen (`loadchecks.py`).
        from core.backend.registry import register_load_check

        from .loadchecks import CHECKS

        for check in CHECKS:
            register_load_check("tickets", check["name"], **{k: v for k, v in check.items() if k != "name"})
