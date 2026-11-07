from django.apps import AppConfig


class CrmConfig(AppConfig):
    """
    Das CRM - Organisationen (mit ihrem Status in der Pipeline), Kontakte und ihre Chronik.

    Das zweite Modul, und das erste mit **gemeinsamen** Daten: jedes
    angemeldete Konto sieht und bearbeitet dieselben Organisationen (`scope="shared"`
    in `tables.py`). Seit CRM 0.8 ohne Abhaengigkeit vom Modul Skript: das Anrufen
    mit Skript bringt die Erweiterung `crm.anrufe` (mit `depends_on: scripts`).
    """

    name = "modules.crm.backend"
    #: Das Label ist `crm`: daran haengen die Tabellennamen (`crm_*`) und die
    #: Migrationen. Der Installer lehnt deshalb jedes Paket namens `crm` ab,
    #: solange dieses Modul installiert ist.
    label = "crm"
    verbose_name = "CRM"

    def ready(self):
        from core.backend.registry import register_backup, register_mcp_tools, register_tables

        from . import events, signals  # noqa: F401 - die Chronik schreibt sich selbst, Erweiterungen hoeren mit
        from .backup_io import CrmBackup
        from .tables import TABLES

        register_tables(TABLES, module="crm")
        register_backup(CrmBackup(), module="crm")

        # Was eine KI ueber MCP mit dem CRM tun kann (Einstellungen -> Schnittstellen).
        from .mcp_tools import TOOLS

        register_mcp_tools(TOOLS, module="crm")

        # Ereignisse fuer andere Programme, als Webhook ueber den Core (Automationen, n8n).
        from . import webhook_events

        webhook_events.register()

        from core.backend.registry import register_router

        from .api import merge_router, router

        register_router("/crm", router, module="crm")
        # Zusammenfuehren ist endgueltig: nur mit Sitzung, nie mit einem Schluessel (CRM 0.8).
        register_router("/crm/merge", merge_router, module="crm", session_only=True)

        # Demo-Daten (Core 1.3.7) - nur auf einer Demo-Instanz (`MODULSTACK_DEMO=1`).
        from core.backend.registry import register_demo_data

        from . import demo

        register_demo_data("crm", create=demo.create, clear=demo.clear, label="demo.data.crm", order=10)

        # Leistungstest (Core 1.3.8): Ziel 50 000 Organisationen, 200 000 Eintraege der Chronik.
        from core.backend.registry import register_load_check

        from .loadchecks import CHECKS

        for check in CHECKS:
            register_load_check("crm", check["name"], **{k: v for k, v in check.items() if k != "name"})

        # CRM 0.8: Suche in der Kopfzeile, Import aus CSV/Excel/vCard, Meldung faelliger Wiedervorlagen.
        from core.backend.registry import register_import, register_schedule, register_search

        from .followups import send_reminders
        from .importing import TARGET
        from .search import search

        register_search("crm", search)
        register_import(TARGET)
        register_schedule("crm.followups", label="crm.schedule.followups", every=60, job=send_reminders,
                          module="crm")
