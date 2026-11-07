from django.apps import AppConfig


class ZahlenConfig(AppConfig):
    """
    Kennzahlen und Aktivität - eine Erweiterung des Dashboards (Dashboard 1.0, „keine
    Beispielzahlen mehr“): die Widgets Kennzahl, Verlauf und Aktivität mit echten Werten aus dem
    Ereignisspeicher des Core (`core.backend.platform.event_query`, `EventRecord`).

    Router unter `/dashboard/zahlen`, fuer sich abschaltbar (`module="dashboard.zahlen"`); dazu
    Messpunkte fuer den Leistungstest.
    """

    name = "modules.dashboard.extensions.zahlen.backend"
    label = "dashboard_zahlen"
    verbose_name = "Dashboard: Kennzahlen und Aktivität"

    def ready(self):
        from core.backend.registry import register_load_check, register_router

        from .api import CHECKS, router

        register_router("/dashboard/zahlen", router, module="dashboard.zahlen")
        for check in CHECKS:
            register_load_check("dashboard.zahlen", check["name"], **{k: v for k, v in check.items() if k != "name"})
