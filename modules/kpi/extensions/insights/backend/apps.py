from django.apps import AppConfig


class KpiInsightsConfig(AppConfig):
    """
    Frappe Insights - eine Erweiterung von KPI (KPI 0.2).

    Insights wertet die Daten in Frappe aus; die WebSuite zeigt davon, was in Insights fuer alle
    freigegeben ist: als Widgets auf dem Dashboard (gezeichnet von der WebSuite, Daten ueber die
    Verbindung des Moduls Frappe), als Eintraege in der Liste der Auswertungen von KPI und als
    Ereignis `kpi.insights.alert`, wenn eine Warnung aus Insights per Webhook eintrifft.

    Alles traegt die Kennung `kpi.insights` - Router, Webhook, Ereignis, die Anmeldung der
    Frappe-App `insights`. Ist die Erweiterung aus, sperrt der Core es („aus heisst aus“).
    Sie importiert aus dem Core, aus sich selbst und aus `modules.frappe.public`.
    """

    name = "modules.kpi.extensions.insights.backend"
    label = "kpi_insights"
    verbose_name = "KPI: Frappe Insights"

    def ready(self):
        from core.backend.registry import register_event, register_router
        from modules.frappe.public import require_apps

        from .api import hook_router, router, settings_router

        module = "kpi.insights"
        # Welche Frappe-App auf der Site sein muss - das Modul Frappe zeigt „da“ oder „fehlt“.
        require_apps(module, ["insights"])
        register_router("/kpi/insights", router, module=module)
        # Das Geheimnis des Webhooks: nur mit Sitzung, nie mit einem Schluessel.
        register_router("/kpi/insights/settings", settings_router, module=module, session_only=True)
        # Die Warnungen aus Insights (Kanal Webhook): oeffentlich, ohne CSRF, mit Geheimnis im Kopf.
        register_router("/kpi/insights/alert", hook_router, module=module, public=True, webhook=True)
        register_event(
            "kpi.insights.alert", label="kpi.insights.event.alert", module=module,
            example={"title": "Offene Rechnungen über 10.000 €", "message": "12 Rechnungen sind seit 30 Tagen offen.",
                     "query": "Offene Rechnungen", "count": 12, "triggered_at": "2026-10-26 08:00:00"},
        )
