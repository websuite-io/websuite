from django.apps import AppConfig


class LibreWorkspaceConfig(AppConfig):
    """
    Libre Workspace - der Server unter WebSuite.

    Dieses Backend spricht mit der Erweiterung auf dem Server von Libre
    Workspace (`server/`, eigener Dienst auf 127.0.0.1), Server zu Server und
    mit eigenem Schluessel. Der Browser sieht die Erweiterung nie; hier wird
    entschieden, welcher Benutzer was sehen darf. Zwei eigene Tabellen: das Protokoll der
    Zugriffe auf die Sicherung und die Ausfaelle der Apps (`models.py`).
    """

    name = "modules.libreworkspace.backend"
    label = "libreworkspace"
    verbose_name = "Libre Workspace"

    def ready(self):
        from core.backend.registry import register_app_source, register_event, register_router, register_schedule

        from .api import icons_router, router, server_apps

        # Die Verwaltung des Servers (als root) - nie mit einem API-Schluessel (`session_only`).
        register_router("/libreworkspace", router, module="libreworkspace", session_only=True)
        # Die Sicherung: nur Administratoren, frische Anmeldung, Protokoll (`backups.py`).
        from .backups import router as backups_router

        register_router("/libreworkspace/backups", backups_router, module="libreworkspace", session_only=True)
        # Die Symbole der App-Kacheln braucht jedes Konto - das Modul selbst nur Administratoren.
        register_router("/libreworkspace-icons", icons_router, module="libreworkspace", everyone=True)
        register_app_source("libreworkspace", list=server_apps, module="libreworkspace")
        # App-Vorlagen der Module (n8n, Activepieces …) als eigene App installieren (`installer.py`).
        from core.backend.registry import register_app_installer

        from . import installer

        register_app_installer("libreworkspace", install=installer.install, state=installer.state,
                               module="libreworkspace")
        # Ausfaelle der Apps in den Ereignisspeicher des Core (`health.py`).
        from . import health

        register_event("libreworkspace.app.health_changed", label="libreworkspace.events.healthChanged",
                       module="libreworkspace",
                       example={"id": "nextcloud", "app": "nextcloud", "from": "running", "to": "failed"})
        register_schedule("libreworkspace.health", label="libreworkspace.schedule.health", every=health.interval,
                          job=health.watch, module="libreworkspace")
        # Gesundheit (Server 0.1.3): Ausfaelle je App und Teil (`outages.py`), Seite mit Pruefung und
        # Bericht (`health_api.py`) - Logs und Bericht nie mit einem API-Schluessel.
        from core.backend.registry import register_backup

        from .health_api import router as health_router
        from .outages import OutagesBackup

        register_router("/libreworkspace/health", health_router, module="libreworkspace", session_only=True)
        register_event("libreworkspace.outage.started", label="libreworkspace.events.outageStarted",
                       module="libreworkspace",
                       example={"id": "17", "app": "matrix", "app_name": "Matrix", "part": "matrix-db-1",
                                "kind": "container", "state": "down", "started_at": "2026-10-27T08:00:00+00:00",
                                "ended_at": None, "duration_seconds": None})
        register_event("libreworkspace.outage.ended", label="libreworkspace.events.outageEnded",
                       module="libreworkspace",
                       example={"id": "17", "app": "matrix", "app_name": "Matrix", "part": "matrix-db-1",
                                "kind": "container", "state": "down", "started_at": "2026-10-27T08:00:00+00:00",
                                "ended_at": "2026-10-27T08:12:00+00:00", "duration_seconds": 720})
        register_backup(OutagesBackup(), module="libreworkspace")
