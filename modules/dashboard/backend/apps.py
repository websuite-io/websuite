from django.apps import AppConfig


class DashboardConfig(AppConfig):
    """
    Das Dashboard - die Startseite im Steckplatz `home`.

    Ein System-Modul: es erscheint nicht als App, sondern stellt die Seite unter
    `/dashboard`. Die Anordnung steht je Konto in den Modul-Einstellungen (`ModuleSettings`,
    Modul `dashboard`); die einzige Tabelle sind die Vorlagen fuer Seiten (0.4, `models.py`). Die Werte des Servers
    fuer die Ueberwachungs-Widgets bringt die Erweiterung `dashboard.system`.

    Die Anordnung prueft `state.py` bei jedem Speichern, egal ueber welchen Weg (Seite, Import,
    Text, `/api/db`) - Dashboard 0.3, „Dashboard als YAML“.
    """

    name = "modules.dashboard.backend"
    label = "dashboard"
    verbose_name = "Dashboard"

    def ready(self):
        from django.db.models.signals import pre_save

        from core.backend.registry import connect_receiver

        from .state import on_module_settings_save

        connect_receiver(pre_save, on_module_settings_save, module="dashboard",
                         dispatch_uid="dashboard.state.check")

        # Vorlagen fuer Seiten (0.4): Tabelle mit Teilen des Core, Recht fuer die Vorgabe je Gruppe,
        # Sicherung, Suche und Leistungstest.
        from core.backend.registry import (register_backup, register_load_check, register_right,
                                           register_search, register_tables)

        from .state import on_template_save
        from .tables import TABLES
        from .templates import CHECKS, TemplatesBackup, search

        register_tables(TABLES, module="dashboard")
        register_right("dashboard.vorgabe", module="dashboard")
        connect_receiver(pre_save, on_template_save, module="dashboard",
                         dispatch_uid="dashboard.templates.check")
        register_backup(TemplatesBackup(), module="dashboard")
        register_search("dashboard", search)
        for check in CHECKS:
            register_load_check("dashboard", check["name"], **{k: v for k, v in check.items() if k != "name"})

        # Demo-Daten (Core 1.3.7) - nur auf einer Demo-Instanz (`MODULSTACK_DEMO=1`).
        from core.backend.registry import register_demo_data

        from . import demo

        register_demo_data("dashboard", create=demo.create, clear=demo.clear, label="demo.data.dashboard", order=70, after=("kpi",))
