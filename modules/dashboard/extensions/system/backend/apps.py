from django.apps import AppConfig


class SystemConfig(AppConfig):
    """
    Serverüberwachung - eine Erweiterung des Dashboards: die Werte des Servers für die Widgets
    „Server“ und „Dienste“, nur für Administratoren. Die Adresse ist dieselbe wie vorher, als
    das Dashboard sie selbst brachte (`/api/dashboard/system`).
    """

    name = "modules.dashboard.extensions.system.backend"
    label = "dashboard_system"
    verbose_name = "Dashboard: Serverüberwachung"

    def ready(self):
        from core.backend.registry import register_router

        from .api import router

        register_router("/dashboard/system", router, module="dashboard.system")
