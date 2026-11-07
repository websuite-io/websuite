from django.apps import AppConfig


class FrappeCrmConfig(AppConfig):
    """
    Frappe CRM - eine Erweiterung des CRM: die WebSuite fuehrt, Frappe CRM bekommt eine Kopie
    fuer Pipeline, E-Mail und Aufgaben; der Status eines Deals kommt zurueck.

    Das Label ist `crm_frappe_crm` (`<modul>_<name>`): daran haengen Tabellen und Migrationen.
    Die Verbindungsart `frappe` meldet auch der Helpdesk der Tickets an - eine Verbindung fuer
    beide, der Core fuehrt die Anmeldungen zusammen. Solange das Modul `frappe` an ist (`depends_on`),
    zeigt die Art dessen Texte und Pruefung.
    """

    name = "modules.crm.extensions.frappe_crm.backend"
    label = "crm_frappe_crm"
    verbose_name = "CRM: Frappe CRM"

    def ready(self):
        from core.backend.registry import (
            ConnectionKind,
            connect_receiver,
            register_connection_kind,
            register_router,
            register_schedule,
        )
        from modules.crm.public import record_changed
        from modules.frappe.public import require_apps

        from . import hooks, sync
        from .api import router
        from .frappecrm import test_connection
        from .models import FrappeCrmSettings

        module = "crm.frappe_crm"
        # Welche Frappe-App auf der Site sein muss - das Modul Frappe zeigt „da“ oder „fehlt“.
        require_apps(module, ["crm"])
        register_router("/crm/frappe", router, module=module)
        register_connection_kind(
            ConnectionKind(
                kind="frappe",
                label="crm.frappe_crm.connection.frappe",
                fields=(
                    {"name": "url", "label": "crm.frappe_crm.connection.url", "type": "url"},
                    {"name": "public_url", "label": "crm.frappe_crm.connection.publicUrl", "type": "text"},
                    {"name": "api_key", "label": "crm.frappe_crm.connection.apiKey", "type": "text",
                     "open": {"path": "/app/user", "label": "crm.frappe_crm.connection.apiKey.open"}},
                    {"name": "secret", "label": "crm.frappe_crm.connection.apiSecret", "type": "secret"},
                ),
                test=test_connection,
                in_use=hooks.connection_in_use,
            ),
            module=module,
        )

        def interval() -> int:
            try:
                settings = FrappeCrmSettings.objects.filter(pk=1).first()
            except Exception:  # Tabelle noch nicht angelegt (vor der ersten Migration)
                return 0
            return settings.interval_minutes if settings and settings.ready else 0

        register_schedule("crm.frappe_crm.sync", label="crm.frappe_crm.schedule", every=interval, job=sync.run,
                          module=module)
        connect_receiver(record_changed, hooks.on_record_changed, module=module, dispatch_uid="crm_frappe_crm_changed")
