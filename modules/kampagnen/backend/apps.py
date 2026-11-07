from django.apps import AppConfig


class KampagnenConfig(AppConfig):
    """
    Kampagnen - woher die Leads kommen, und spaeter, was sie gekostet haben.

    0.1: Leads aus OpnForm-Formularen per Webhook ins CRM, mit UTM und Klick-Kennungen als
    Herkunft am Lead. Organisation, Kontakt und Lead legt das CRM an (`modules/crm/public/`).
    """

    name = "modules.kampagnen.backend"
    label = "kampagnen"
    verbose_name = "Kampagnen"

    def ready(self):
        from core.backend.registry import register_backup, register_right, register_router, register_tables

        from .api import hook_router, router
        from .backup_io import KampagnenBackup
        from .tables import TABLES

        # Auswerten - Übersicht und Herkunft je Lead; Vorgabe nur Administratoren, vergeben unter
        # Benutzer und Gruppen (Sicherheits-Review 21.10.2026, entschieden 22.10.2026).
        register_right("kampagnen.analytics", module="kampagnen")
        register_tables(TABLES, module="kampagnen")
        register_router("/kampagnen", router, module="kampagnen")
        # Von OpnForm aus aufgerufen - ohne Anmeldung und ohne CSRF; der Schluessel steht in der Adresse.
        register_router("/kampagnen/hook", hook_router, module="kampagnen", public=True, webhook=True)
        register_backup(KampagnenBackup(), module="kampagnen")

        # Suche über alle Module (Kampagnen 1.0): Kampagnen (mit `kampagnen.analytics`) und Formulare (Administratoren).
        from core.backend.registry import register_search

        from .search import search

        register_search("kampagnen", search)

        # Leistungstest (Core 1.3.8): Übersicht, Einsendungen und Formulare bei 50 000 Einsendungen.
        from core.backend.registry import register_load_check

        from .loadchecks import CHECKS

        for check in CHECKS:
            register_load_check("kampagnen", check["name"], **{k: v for k, v in check.items() if k != "name"})

        # Demo-Daten (Core 1.3.7) - nur auf einer Demo-Instanz (`MODULSTACK_DEMO=1`).
        from core.backend.registry import register_demo_data

        from . import demo

        register_demo_data("kampagnen", create=demo.create, label="demo.data.kampagnen", order=50, after=("crm",))
