from django.apps import AppConfig


class CoreConfig(AppConfig):
    """
    Die Plattform.

    Nicht deinstallierbar, und das einzige Paket, von dem Module importieren
    duerfen. Alles, was hier `ready()` spaeter tun wird, ist die Registry
    aufzubauen, in die sich die Module eintragen.
    """

    name = "core.backend.platform"
    #: Das Label bleibt `core`: daran haengen Tabellennamen und Migrationen.
    label = "core"
    verbose_name = "Plattform"

    def ready(self):
        """
        Auch die Plattform traegt sich ein, statt sich auszunehmen.

        Haette `core` seine Tabellen direkt an den Dialekt gehaengt, saehe die
        Kollisionspruefung der Registry sie nicht - ein Modul mit einer Tabelle
        namens `user_settings` wuerde sie dann still verdecken statt laut zu
        scheitern. Wer eine Regel aufstellt, haelt sich als Erster daran.

        `core` steht in INSTALLED_APPS vor den Modulen, laeuft hier also zuerst
        und belegt die Plattformnamen, bevor ein Modul sie greifen kann.
        """
        from core.backend.platform.backup import CoreBackup, CustomFieldsBackup, TermOverridesBackup
        from core.backend.platform.platform_tables import TABLES
        from core.backend.registry import register_backup, register_mcp_tools, register_tables

        register_tables(TABLES, module="core")
        register_backup(CoreBackup(), module="core")
        # Eigene Begriffe der Oberflaeche (Core 1.3.4) - einlesen nur Admins.
        register_backup(TermOverridesBackup(), module="core")
        # Zusatzfelder (Core 1.3.4): Definitionen und Werte in der Sicherung, nach allen Modulen.
        register_backup(CustomFieldsBackup(), module="core")
        # ... und fuer KI-Programme ueber MCP - mit denselben Pruefungen wie `/api/db`.
        from core.backend.database.custom_fields_mcp import TOOLS as CUSTOM_FIELD_TOOLS

        register_mcp_tools(CUSTOM_FIELD_TOOLS, module="core")
        # Eigene Tabellen (Core 1.3.4, Stufe 4): Definitionen und Datensaetze in der Sicherung - vor den
        # Werten der Zusatzfelder; ueber MCP lesen, anlegen, loeschen. Die Tabellen selbst kommen zur
        # Laufzeit aus der Datenbank in die Registry (`database/custom_tables.ensure_current`).
        from core.backend.database.custom_tables import mcp_tools
        from core.backend.platform.backup import CustomTablesBackup

        register_backup(CustomTablesBackup(), module="core")
        register_mcp_tools(mcp_tools(), module="core")

        # Daten exportieren (Sicherung, Dateien, API-Schluessel, MCP) - `platform/exports.py`.
        from core.backend.registry import register_right

        from .exports import EXPORT_RIGHT

        register_right(EXPORT_RIGHT, module="core")

        # MCP-Verbindungen (Core 1.3.6): die WebSuite als Client fremder MCP-Server - eine Art der
        # Verbindungen wie die der Module, nur vom Core (`platform/mcp_connections.py`).
        from core.backend.registry import register_connection_kind

        from .mcp_connections import KIND_SPEC

        register_connection_kind(KIND_SPEC, module="core")

        from core.backend.registry import register_schedule

        # Fehlversuche beim Anmelden zaehlen - ueberall, wo Django ein Passwort prueft.
        from django.contrib.auth.signals import user_logged_in, user_login_failed

        from core.backend.accounts import throttle

        user_login_failed.connect(throttle.on_login_failed, dispatch_uid="core_login_failed")
        user_logged_in.connect(throttle.on_logged_in, dispatch_uid="core_logged_in")

        # Das Profilbild geht mit dem Konto (`accounts/avatar_api.py`) - auf jedem Weg des Löschens.
        from django.contrib.auth import get_user_model
        from django.db.models.signals import post_delete

        from core.backend.accounts import avatar_api

        post_delete.connect(avatar_api.on_user_deleted, sender=get_user_model(), dispatch_uid="core_avatar_delete")
        # Auf einer Demo-Instanz ist jedes neue Konto ausser einem Superuser ein Demo-Konto (`platform/demo.py`).
        from django.db.models.signals import post_save

        from . import demo as core_demo

        post_save.connect(core_demo.on_user_created, sender=get_user_model(), dispatch_uid="core_demo_account")
        # Freigaben haengen am Namen der Gruppe (`platform/shares_api.py`): umbenennen und loeschen ziehen nach.
        from django.contrib.auth.models import Group
        from django.db.models.signals import pre_save

        from . import shares_api

        pre_save.connect(shares_api.on_group_saved, sender=Group, dispatch_uid="core_share_group_renamed")
        post_delete.connect(shares_api.on_group_deleted, sender=Group, dispatch_uid="core_share_group_deleted")

        # Der Ereignisspeicher behaelt `MODULSTACK_EVENT_LOG_DAYS` Tage (`platform/event_log.py`).
        from . import event_log

        # Ausfaelle der Aufgaben als Ereignisse (Webhook, Ereignisspeicher, Datenkatalog).
        from core.backend.registry import register_event

        schedule_example = {"id": "crm.nocodb_sync", "module": "crm", "error": "Gegenseite antwortet nicht"}
        register_event("core.schedule.failed", label="events.schedule.failed", module="core", example=schedule_example)
        register_event("core.schedule.recovered", label="events.schedule.recovered", module="core",
                       example={"id": "crm.nocodb_sync", "module": "crm"})
        register_schedule("core.events.cleanup", label="events.cleanup.schedule", every=24 * 60,
                          job=event_log.cleanup, module="core")
        # Was ein abgebrochener Upload im Zwischenspeicher (`FILE_UPLOAD_TEMP_DIR`) liegen laesst.
        from .uploads import cleanup_temp

        register_schedule("core.uploads.cleanup", label="uploads.cleanup.schedule", every=24 * 60,
                          job=cleanup_temp, module="core")
        # Medien im Core (Core 1.3.11): unbenutzte nach 30 Tagen, nie gespeicherte nach 2 Tagen - eigener Zeitplan,
        # nicht `register_retention` (dort waere die Frist einstellbar, und fuer `core` loeschte es auch Dateien
        # abgeschalteter Module).
        from . import media

        register_schedule("core.media.cleanup", label="media.cleanup.schedule", every=24 * 60,
                          job=media.cleanup, module="core")
        # Die Pruefseite des Blockeditors (`/dev/editor`) bekommt eine echte Ablage - nur in der Entwicklung, ein Ort je
        # Konto (`core.dev:<id>`). Im Betrieb gibt es keinen Zugriff fuer `core` (`register_media_access` lehnt ab).
        from django.conf import settings as django_settings

        if django_settings.DEBUG:
            from core.backend.registry import register_media_access

            def own_dev_place(user, place):
                return place == f"core.dev:{user.pk}"

            register_media_access("core", read=own_dev_place, write=own_dev_place)

        # Verlauf je Feld und Papierkorb (Core 1.3.8): erfasst am Modell, fuer jede Tabelle mit
        # `history=True`; aufgeraeumt nach den Fristen unter Einstellungen → Daten → Papierkorb.
        from core.backend.database import history, trash

        history.connect()
        register_schedule("core.history.cleanup", label="records.history.schedule", every=24 * 60,
                          job=history.cleanup, module="core")
        register_schedule("core.trash.purge", label="records.trash.schedule", every=24 * 60,
                          job=trash.purge_expired, module="core")
        # Aufbewahrungsfristen der Module (Core 1.3.8): taeglich loeschen, was aelter ist - mit Protokoll.
        from . import retention

        register_schedule("core.retention", label="retention.schedule", every=24 * 60, job=retention.cleanup,
                          module="core")
        # Die Edition: nachts beim Lizenzserver nachfragen (gesperrt? Kulanz?) - ohne Adresse nichts.
        from .edition import scheduled_check

        register_schedule("core.edition.check", label="edition.check.schedule", every=24 * 60,
                          job=scheduled_check, module="core")
