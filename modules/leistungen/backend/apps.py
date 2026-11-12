from django.apps import AppConfig


class LeistungenConfig(AppConfig):
    """
    Leistungen - was ein Kunde gekauft hat (Server, Webseite, Wartung, Rack …), mit Produktkatalog.

    Gemeinsame Daten wie im CRM (`scope="shared"`). Die Organisation kommt aus dem CRM
    (`depends_on`), verknüpft nur über Fremdschlüssel als Text.
    """

    name = "modules.leistungen.backend"
    label = "leistungen"
    verbose_name = "Leistungen"

    def ready(self):
        from core.backend.registry import register_backup, register_tables

        from .backup_io import LeistungenBackup
        from .tables import TABLES

        register_tables(TABLES, module="leistungen")

        # Onboarding (Core 1.3.8): erledigt, sobald das Konto selbst so etwas angelegt hat - auch vorher schon.
        from core.backend.registry import register_onboarding_check

        from .models import Product, Service

        register_onboarding_check("leistungen.leistung-anlegen", lambda user: Service.objects.filter(user=user).exists(), module="leistungen",
                                  who=lambda: Service.objects.values_list("user_id", flat=True).distinct())
        register_onboarding_check("leistungen.produkt-anlegen", lambda user: Product.objects.filter(user=user).exists(), module="leistungen",
                                  who=lambda: Product.objects.values_list("user_id", flat=True).distinct())
        register_backup(LeistungenBackup(), module="leistungen")

        # Suche über alle Module (Leistungen 1.0): Leistungen und Produkte, nur was `/api/db` dem Konto zeigt.
        from core.backend.registry import register_search

        from .search import search

        register_search("leistungen", search)

        # Leistungstest (Core 1.3.8): Liste, Karte an der Organisation und Katalog bei 40 000 Leistungen.
        from core.backend.registry import register_load_check

        from .loadchecks import CHECKS

        for check in CHECKS:
            register_load_check("leistungen", check["name"], **{k: v for k, v in check.items() if k != "name"})

        # Demo-Daten (Core 1.3.7) - nur auf einer Demo-Instanz (`MODULSTACK_DEMO=1`).
        from core.backend.registry import register_demo_data

        from . import demo

        register_demo_data("leistungen", create=demo.create, label="demo.data.leistungen", order=20, after=("crm",))
