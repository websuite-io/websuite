from django.apps import AppConfig


class AnrufeConfig(AppConfig):
    """
    Anrufe - eine Erweiterung des CRM: Leads der Reihe nach anrufen, das Skript daneben,
    Anrufarten mit dem Status, der aus einem Ergebnis folgt. Braucht „Skript üben“ (`depends_on`).

    Ohne eigene Tabellen: die Anrufarten (`crm_calltype`) und die Felder eines Anrufs an
    `Activity` bleiben im Modul, die Chronik zeigt sie. Die Erweiterung bringt Endpunkte
    (`/api/crm/anrufe`), die Tabelle `crm_call_types` in `/api/db` und in der Sicherung
    (`backup_io.py`) und die Oberflaeche.
    """

    name = "modules.crm.extensions.anrufe.backend"
    label = "crm_anrufe"
    verbose_name = "CRM: Anrufe"

    def ready(self):
        from core.backend.registry import register_backup, register_router, register_tables

        from .api import router
        from .backup_io import CallTypeBackup
        from .tables import TABLES

        module = "crm.anrufe"
        register_tables(TABLES, module=module)
        register_backup(CallTypeBackup(), module=module)
        register_router("/crm/anrufe", router, module=module)
