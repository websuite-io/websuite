from django.apps import AppConfig


class NocoDBConfig(AppConfig):
    """
    NocoDB - eine Erweiterung des CRM: Organisationen (mit Status) und Kontakte aus NocoDB einlesen,
    weitere Tabellen spiegeln (mit eigenen Seiten unter `/crm/nocodb/…`), den Status
    zurueckschreiben, Abgleich nach Zeitplan und per Webhook.

    Das Label ist `crm_nocodb`; die Tabellen heissen weiter `crm_externalrecord`,
    `crm_externallink`, `crm_externaltable`, die Einstellungen weiter `crm_nocodb.json` und
    `crm_sync.json` im Datenordner, die Aufgabe weiter `crm.nocodb_sync`.
    """

    name = "modules.crm.extensions.nocodb.backend"
    label = "crm_nocodb"
    verbose_name = "CRM: NocoDB"

    def ready(self):
        from core.backend.registry import (
            ConnectionKind,
            connect_receiver,
            register_backup,
            register_connection_kind,
            register_router,
            register_schedule,
            register_tables,
        )
        from modules.crm.public import organization_status_changed, register_mirror

        from .api import router
        from .backup_io import NocoDBMirrorBackup
        from .mirror import Mirror
        from .nocodb import connection_in_use, on_organization_status_changed, test_connection
        from .schedule import interval_minutes, sync
        from .tables import TABLES

        module = "crm.nocodb"
        register_tables(TABLES, module=module)
        # Der Spiegel in der Sicherung - ohne die Zugangsdaten, die bleiben in der Verbindung (`backup_io.py`).
        register_backup(NocoDBMirrorBackup(), module=module)
        # NocoDB als Verbindungsart (Einstellungen → Verbindungen).
        register_connection_kind(
            ConnectionKind(
                kind="nocodb",
                label="crm.connection.nocodb",
                fields=(
                    {"name": "url", "label": "crm.connection.url", "type": "url"},
                    {"name": "secret", "label": "crm.connection.token", "type": "secret",
                     "open": {"path": "/#/account/tokens", "label": "crm.connection.token.open"}},
                ),
                test=test_connection,
                in_use=connection_in_use,
            ),
            module=module,
        )
        register_router("/crm/nocodb", router, module=module)
        # Der Spiegel fuer die Uebernahmen der anderen Module (`leistungen.nocodb` …, Nummern Stufe 4).
        register_mirror(Mirror(), module=module)
        # Der Abgleich nach Zeitplan laeuft im Dienst des Core (`run_schedules`).
        register_schedule("crm.nocodb_sync", label="crm.schedule.nocodbSync", every=interval_minutes, job=sync,
                          module=module)
        # Ein neuer Status geht nach NocoDB zurueck, wenn `write_back` an ist.
        connect_receiver(organization_status_changed, on_organization_status_changed, module=module,
                         dispatch_uid="crm_nocodb_push_status")
