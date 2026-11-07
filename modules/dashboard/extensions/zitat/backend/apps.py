from django.apps import AppConfig


class ZitatConfig(AppConfig):
    """
    Zitat des Tages - eine Erweiterung des Dashboards.

    Das Label ist `dashboard_zitat` (`<modul>_<name>`): daran haengen Tabellen
    und Migrationen, falls sie je welche hat. Ihr Router liegt unter dem ihres
    Moduls und ist trotzdem fuer sich abschaltbar (`module="dashboard.zitat"`).
    """

    name = "modules.dashboard.extensions.zitat.backend"
    label = "dashboard_zitat"
    verbose_name = "Dashboard: Zitat des Tages"

    def ready(self):
        from core.backend.registry import register_router

        from .api import router

        register_router("/dashboard/zitat", router, module="dashboard.zitat")
