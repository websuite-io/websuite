from django.apps import AppConfig


class WebseitenConfig(AppConfig):
    """
    Webseiten - alle WordPress-Seiten mit ihrem Status.

    Gemeinsame Daten wie im CRM (`scope="shared"`): das Team sieht alle Seiten. Geprueft
    wird vom Dienst des Core (`run_schedules`): Erreichbarkeit und Zertifikat alle
    15 Minuten, Fassungen und Updates aus dem Plugin „WebSuite für WordPress“ einmal am Tag.
    Dazu Sicherung (`backup_io.py`), Suche in der Kopfzeile (`search.py`), Demo-Daten (`demo.py`)
    und Messpunkte fuer den Leistungstest (`loadchecks.py`).
    """

    name = "modules.webseiten.backend"
    label = "webseiten"
    verbose_name = "Webseiten"

    def ready(self):
        from core.backend.registry import (
            ConnectionKind,
            register_backup,
            register_connection_kind,
            register_event,
            register_router,
            register_schedule,
            register_tables,
        )

        from . import checks, umami, wordpress
        from .api import router
        from .backup_io import WebseitenBackup
        from .tables import TABLES

        register_tables(TABLES, module="webseiten")
        # Besucherzahlen sehen, Seiten mit WordPress und Umami verbinden - Einstellungen → Gruppen.
        from core.backend.registry import register_right

        register_right("webseiten.analytics", module="webseiten")
        register_right("webseiten.connect", module="webseiten")
        register_router("/webseiten", router, module="webseiten")
        register_backup(WebseitenBackup(), module="webseiten")

        # Je WordPress-Seite ein Zugang (Einstellungen → Verbindungen): Adresse, Benutzer,
        # Anwendungspasswort - fuer den Endpunkt des Plugins.
        register_connection_kind(
            ConnectionKind(
                kind="wordpress",
                label="webseiten.connection.wordpress",
                fields=(
                    {"name": "url", "label": "webseiten.connection.url", "type": "url"},
                    {"name": "username", "label": "webseiten.connection.username", "type": "text"},
                    {"name": "secret", "label": "webseiten.connection.password", "type": "secret",
                     "open": {"path": "/wp-admin/profile.php#application-passwords-section", "label": "webseiten.connection.password.open"}},
                ),
                test=wordpress.test_connection,
                in_use=wordpress.connection_in_use,
            ),
            module="webseiten",
        )

        # Wechsel der Erreichbarkeit - Ausfall und Wiederkehr (`checks.apply_reachability`).
        register_event("webseiten.site.status_changed", label="webseiten.events.statusChanged", module="webseiten",
                       example={"id": "3", "name": "Shop", "url": "https://shop.example", "from": "ok", "to": "down",
                                "http_status": None, "response_ms": None})
        register_schedule("webseiten.reachability", label="webseiten.schedule.reachability",
                          every=15, job=checks.check_all_reachability, module="webseiten")
        register_connection_kind(
            ConnectionKind(
                kind="umami",
                label="webseiten.connection.umami",
                fields=(
                    {"name": "url", "label": "webseiten.connection.umamiUrl", "type": "url"},
                    {"name": "secret", "label": "webseiten.connection.umamiKey", "type": "secret"},
                    {"name": "username", "label": "webseiten.connection.umamiUser", "type": "text"},
                ),
                test=umami.test_connection,
                in_use=umami.connection_in_use,
            ),
            module="webseiten",
        )
        register_schedule("webseiten.umami", label="webseiten.schedule.umami",
                          every=60, job=checks.check_all_umami, module="webseiten")
        register_schedule("webseiten.wordpress", label="webseiten.schedule.wordpress",
                          every=24 * 60, job=checks.check_all_wordpress, module="webseiten")

        # Suche in der Kopfzeile, Demo-Daten und Messpunkte des Leistungstests (Core 1.3.7/1.3.8).
        from core.backend.registry import register_demo_data, register_load_check, register_search

        from . import demo
        from .loadchecks import CHECKS
        from .search import search

        register_search("webseiten", search)
        register_demo_data("webseiten", create=demo.create, label="webseiten.demo.data", order=55)
        for check in CHECKS:
            register_load_check("webseiten", check["name"], **{k: v for k, v in check.items() if k != "name"})
