from django.apps import AppConfig


class ProjekteConfig(AppConfig):
    """
    Projekte - Arbeit fuer eine Organisation aus dem CRM, mit Meilensteinen und Aufgaben.

    Gemeinsame Daten wie im CRM (`scope="shared"`). Die Organisation kommt aus dem CRM
    (`depends_on`), verknuepft nur ueber Fremdschluessel als Text.
    """

    name = "modules.projekte.backend"
    label = "projekte"
    verbose_name = "Projekte"

    def ready(self):
        from core.backend.registry import connect_receiver, register_backup, register_mcp_tools, register_tables
        from modules.crm.public import organization_renumbered

        from .backup_io import ProjekteBackup
        from .mcp_tools import TOOLS
        from .tables import TABLES

        register_tables(TABLES, module="projekte")

        # Onboarding (Core 1.3.8): erledigt, sobald das Konto selbst so etwas angelegt hat - auch vorher schon.
        from core.backend.registry import register_onboarding_check, register_practice

        # Kommentare an Aufgaben: nur Datenbank und Meldungen an Konten. Anhaenge nicht (Dateien).
        register_practice("/api/projekte/tasks/{task_id}/comments", module="projekte")

        from .models import Project, Task

        register_onboarding_check("projekte.projekt-anlegen", lambda user: Project.objects.filter(user=user).exists(), module="projekte",
                                  who=lambda: Project.objects.values_list("user_id", flat=True).distinct())
        register_onboarding_check("projekte.aufgabe-anlegen", lambda user: Task.objects.filter(user=user).exists(), module="projekte",
                                  who=lambda: Task.objects.values_list("user_id", flat=True).distinct())
        register_backup(ProjekteBackup(), module="projekte")
        register_mcp_tools(TOOLS, module="projekte")
        # Ereignisse fuer Webhooks und den Ereignisspeicher (`webhook_events.py`).
        from . import webhook_events

        webhook_events.register()
        # Eine Organisation hat einmal eine neue Nummer bekommen (CRM, KontaktID): die Projekte ziehen mit.
        from . import renumber

        connect_receiver(organization_renumbered, renumber.on_organization_renumbered, module="projekte",
                         dispatch_uid="projekte_organization_renumbered")

        # Demo-Daten (Core 1.3.7) - nur auf einer Demo-Instanz (`MODULSTACK_DEMO=1`).
        from core.backend.registry import register_demo_data

        from . import demo

        register_demo_data("projekte", create=demo.create, label="demo.data.projekte", order=30, after=("crm", "leistungen"))

        # Leistungstest (Core 1.3.8) - Messpunkte mit Grenzen (`loadchecks.py`).
        from core.backend.registry import register_load_check

        from .loadchecks import CHECKS

        for check in CHECKS:
            register_load_check("projekte", check["name"], **{k: v for k, v in check.items() if k != "name"})

        # Projekt 0.8: Kommentare und Vorlagen (`api.py`), Suche in der Kopfzeile, Meldung faelliger Aufgaben.
        from core.backend.registry import register_router, register_schedule, register_search

        from .api import router
        from .notify import due_tasks
        from .search import search

        register_router("/projekte", router, module="projekte")
        register_search("projekte", search)
        register_schedule("projekte.due", label="projekte.schedule.due", every=60, job=due_tasks, module="projekte")

        # Projekt 0.9: Aufgaben aus CSV oder Excel (Import des Core) - dieselben Pruefungen wie die API.
        from core.backend.registry import register_import

        from .importing import TARGET

        register_import(TARGET)
