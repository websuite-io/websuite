from django.apps import AppConfig


class ProtokollConfig(AppConfig):
    """
    Protokoll - eine Erweiterung des Servers (Server 0.1.5, Stufe 3): Anmeldungen, Befehle und
    sudo-Sitzungen, gelesen ueber die Erweiterung auf dem Server (`/api/v2/protocol/`). Nur lesend;
    eigene Tabellen hat sie nicht. Eingerichtet wird auf dem Server mit `websuite-host protokoll`.

    Seit Stufe 4 dazu der Zustand der Weitergabe an einen anderen Server (`weitergabe.py`): Abschnitt
    in der Gesundheit, Aufgabe `libreworkspace.protokoll.weitergabe` mit dem Ereignis
    `libreworkspace.protokoll.weitergabe_haengt` und einer Meldung an die Administratoren.

    Aus heisst aus: Router, Aufgabe und Ereignis tragen die Kennung `libreworkspace.protokoll`.
    """

    name = "modules.libreworkspace.extensions.protokoll.backend"
    label = "libreworkspace_protokoll"
    verbose_name = "Server: Protokoll"

    def ready(self):
        from core.backend.registry import register_event, register_router, register_schedule

        from . import weitergabe
        from .api import router

        module = "libreworkspace.protokoll"
        # Befehlszeilen und Sitzungen: nur mit Sitzung, nie mit einem API-Schluessel, immer frisch.
        register_router("/libreworkspace/protokoll", router, module=module, session_only=True)
        register_event(weitergabe.EVENT, label="libreworkspace.protokoll.events.stuck", module=module,
                       example={"target": "log.example.org:6514", "reasons": ["no_progress"], "queue": 4200,
                                "disk_bytes": 1048576, "last_success": "2026-10-30T08:00:00Z",
                                "since": "2026-10-30T08:00:00+00:00"})
        register_schedule("libreworkspace.protokoll.weitergabe", label="libreworkspace.protokoll.schedule.forwarding",
                          every=weitergabe.EVERY, job=weitergabe.watch, module=module)
