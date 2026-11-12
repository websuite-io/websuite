from django.apps import AppConfig


class ScriptsConfig(AppConfig):
    """
    „Skript ueben" - das erste Modul.

    Noch liegt es neben der Plattform statt unter `plugins/`, aber es traegt
    sich schon so ein, wie ein Plugin es tun wird: nicht indem die Plattform es
    kennt, sondern indem es sich meldet.
    """

    name = "modules.scripts.backend"
    #: Das Label bleibt `scripts`: daran haengen Tabellennamen, Migrationen und
    #: die Zeile `ModuleSettings(module="scripts")`.
    label = "scripts"
    verbose_name = "Skript üben"

    def ready(self):
        """
        Der Haken, den Django ohnehin hat.

        Genau einmal gerufen, nach dem Laden aller Modelle und vor dem ersten
        Request. Frueher gaebe es die Modelle noch nicht, spaeter waere die API
        schon gebaut.

        Der Import steht absichtlich *hier* und nicht oben: beim Import von
        `apps.py` sind die Modelle noch nicht geladen, und `tables.py` braucht sie.
        """
        from core.backend.registry import (
            register_backup,
            register_mcp_tools,
            register_router,
            register_tables,
        )

        from . import signals  # noqa: F401 - meldet die Aufraeumer beim Loeschen an
        from .backup_io import ScriptsBackup
        from .media import router as media_router
        from .tables import TABLES

        register_tables(TABLES, module="scripts")

        # Onboarding (Core 1.3.8): erledigt, sobald das Konto selbst so etwas angelegt hat - auch vorher schon.
        from core.backend.registry import register_onboarding_check

        from .models import Script

        register_onboarding_check("scripts.skript-anlegen", lambda user: Script.objects.filter(user=user).exists(), module="scripts",
                                  who=lambda: Script.objects.values_list("user_id", flat=True).distinct())

        # Aufnahmen und Word-Vorlagen: Upload, Loeschen und besitzgepruefte
        # Auslieferung. Konto, Passwort und Sicherung lagen bis zum Umbau nach
        # dem White Paper ebenfalls hier und gehoeren jetzt dem Core.
        register_router("/media", media_router, module="scripts")

        # 1.0: Lernstand des Teams (Recht `scripts.team`) und der Platz der eigenen Aufnahmen.
        from core.backend.registry import register_right, register_schedule

        from .api import router as scripts_router, scheduled_cleanup, send_reminders

        register_right("scripts.team", module="scripts")
        register_router("/scripts", scripts_router, module="scripts")
        # Suche in der Kopfzeile (Core 1.3.8) - nur eigene und geteilte Skripte.
        from core.backend.registry import register_search

        from .search import search

        register_search("scripts", search)
        # Einmal am Tag: Aufnahmen aelter als die Frist des Kontos (Einstellungen) loeschen.
        register_schedule("scripts.cleanup", label="scripts.schedule.cleanup", every=24 * 60,
                          job=scheduled_cleanup, module="scripts")
        # Stuendlich nachsehen, einmal am Tag erinnern (`dedupe` je Tag) - ueber die Meldungen des Core.
        register_schedule("scripts.reminder", label="scripts.schedule.reminder", every=60,
                          job=send_reminders, module="scripts")

        # Was dieses Modul zur Sicherung beitraegt - Tabellen, Dateien und deren
        # Groesse. Der Rahmen - Transaktion, Reihenfolge, Aufraeumen - gehoert
        # der Plattform.
        register_backup(ScriptsBackup(), module="scripts")

        # Was eine KI ueber MCP mit den Skripten tun kann (Einstellungen -> Schnittstellen).
        from .mcp_tools import TOOLS

        register_mcp_tools(TOOLS, module="scripts")

        # Demo-Daten (Core 1.3.7) - nur auf einer Demo-Instanz (`MODULSTACK_DEMO=1`).
        from core.backend.registry import register_demo_data

        from . import demo

        register_demo_data("scripts", create=demo.create, label="demo.data.scripts", order=15)

        # Leistungstest (Core 1.3.8) - Messpunkte mit Grenzen (`loadchecks.py`).
        from core.backend.registry import register_load_check

        from .loadchecks import CHECKS

        for check in CHECKS:
            register_load_check("scripts", check["name"], **{k: v for k, v in check.items() if k != "name"})
