from django.apps import AppConfig


class KundenportalKiConfig(AppConfig):
    """
    KI im Portal (KI 0.3) - eine Erweiterung des Kunden-Portals mit `depends_on: ["ki"]`: Kunden
    fragen die KI („Fragen Sie uns“), sie antwortet nur aus dem, was der Zugang im Portal sieht,
    und aus dem Text „Antworten für Kunden“ des Teams.

    Zwei Router, beide nur mit Sitzung:

    - `/api/portal/ki` fuer Portal-Konten (`portal=True`): Stand und Frage (`api.py`).
    - `/api/kundenportal-ki` fuer Admins des Teams: die Einstellungen (in den Einstellungen des CRM,
      Platz `kundenportal.settings`).

    Eigene Tabellen: die Einstellungen (eine Zeile) und die Zaehlung je Zugang und Tag fuer die
    Bremse - die Unterhaltungen selbst werden nicht gespeichert. Alles traegt die Kennung
    `kundenportal.ki`: ist die Erweiterung aus, gibt es weder Knopf noch Endpunkt.
    """

    name = "modules.kundenportal.extensions.ki.backend"
    label = "kundenportal_ki"
    verbose_name = "Kunden-Portal: KI"

    def ready(self):
        from core.backend.registry import register_router

        from .api import portal_router, team_router

        module = "kundenportal.ki"
        # Jede Frage geht an einen fremden Dienst: nur mit Sitzung, nie mit einem Schluessel.
        register_router("/portal/ki", portal_router, module=module, portal=True, session_only=True)
        register_router("/kundenportal-ki", team_router, module=module, session_only=True)
        # Zusammenfuehren im CRM (0.8): die Zaehlung der Fragen je Organisation zieht mit (Kennung als Text).
        from core.backend.registry import connect_receiver
        from modules.crm.public import organization_merged

        from .models import AskCount

        def merged(sender, source_id, target_id, user, **kwargs):
            AskCount.objects.filter(organization_id=str(source_id)).update(organization_id=str(target_id))

        connect_receiver(organization_merged, merged, module=module, dispatch_uid="kundenportal_ki.merged")
