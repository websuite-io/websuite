from django.apps import AppConfig


class BausteineConfig(AppConfig):
    """
    Bausteine - eine Erweiterung der Projekte: was zum Kunden gehoert (Marketing-Thesis, Zielgruppe,
    Logo & CI) und worauf Projekte aufbauen. Ein Meilenstein kann einen Baustein haben - ist er beim
    Kunden fertig, ist der Meilenstein erreicht.

    Alles traegt die Kennung `projekte.bausteine` - Tabellen, Router, Recht, Sicherung, Suche, MCP,
    Demo, Leistungstest, der Teil an Vorlagen, der Anbieter fuers Kunden-Portal und das Signal, das
    Dateien mit ihrer Zeile loescht. Ist sie aus, sperrt der Core es („aus heisst aus“) - bis auf dieses Aufraeumen (`cleanup=True`):
    Geloeschtes geht auch dann von der Platte. Sie importiert aus dem Core, aus sich selbst,
    aus `modules.projekte.public` und `modules.crm.public` (die Projekte haengen am CRM).
    """

    name = "modules.projekte.extensions.bausteine.backend"
    label = "projekte_bausteine"
    verbose_name = "Projekte: Bausteine"

    def ready(self):
        from django.db.models.signals import post_delete

        from core.backend.registry import (
            connect_receiver, register_right, register_router, register_tables,
        )
        from modules.projekte.public import register_asset_portal, register_template_part

        from . import milestones
        from .api import router
        from .files import remove_file
        from .tables import RIGHT, TABLES

        module = milestones.MODULE
        register_tables(TABLES, module=module)
        register_right(RIGHT, module=module)
        register_router("/projekte/bausteine", router, module=module)
        register_template_part(milestones.PART, clean=milestones.clean_part, apply=milestones.apply_part,
                               collect=milestones.collect_part, module=module)
        # Kunden beantworten freigegebene Fragen im Portal (0.4, `kundenportal.bausteine`) - was sie sehen
        # und aendern duerfen, prueft `portal.py`; ist diese Erweiterung aus, gibt es den Anbieter nicht.
        from .portal import AssetPortal

        register_asset_portal(AssetPortal(), module=module)
        connect_receiver(post_delete, remove_file, module=module, dispatch_uid="projekte_bausteine_remove_file",
                         cleanup=True)

        from core.backend.registry import (
            register_backup, register_demo_data, register_load_check, register_mcp_tools, register_search,
        )

        from . import demo
        from .backup_io import AssetsBackup
        from .loadchecks import CHECKS
        from .mcp_tools import TOOLS
        from .search import search

        register_backup(AssetsBackup(), module=module)
        register_search(module, search)
        register_mcp_tools(TOOLS, module=module)
        register_demo_data(module, create=demo.create, label="projekte.bausteine.demo", order=31, after=("projekte",))
        for check in CHECKS:
            register_load_check(module, check["name"], **{k: v for k, v in check.items() if k != "name"})
