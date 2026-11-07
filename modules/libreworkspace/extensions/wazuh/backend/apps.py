from django.apps import AppConfig


class WazuhConfig(AppConfig):
    """
    Wazuh - eine Erweiterung des Servers (Server 0.1.5, Stufe 4): liest Alarme, den Agenten dieses
    Servers und die Dateiintegritaet aus Wazuh auf einem **anderen** Server (`wazuh.py`). Nur lesend;
    eigene Tabellen hat sie nicht.

    - Verbindungen des Core: Arten `wazuh` (Wazuh-API) und `wazuh_indexer` (Alarme im Indexer).
    - Router `/api/libreworkspace/wazuh` (nur mit Sitzung; Aendern frisch angemeldet).
    - Aufgabe `libreworkspace.wazuh.alarme`: neue Alarme ab der Schwelle als Ereignis
      `libreworkspace.wazuh.alarm` und als Meldung an die Administratoren.

    Aus heisst aus: alles traegt die Kennung `libreworkspace.wazuh`.
    """

    name = "modules.libreworkspace.extensions.wazuh.backend"
    label = "libreworkspace_wazuh"
    verbose_name = "Server: Wazuh"

    def ready(self):
        from core.backend.registry import (
            ConnectionKind,
            register_connection_kind,
            register_event,
            register_router,
            register_schedule,
        )

        from . import wazuh
        from .api import router

        module = wazuh.MODULE
        register_router("/libreworkspace/wazuh", router, module=module, session_only=True)
        register_connection_kind(
            ConnectionKind(kind=wazuh.KIND_API, label="libreworkspace.wazuh.connection.api",
                           fields=wazuh.connection_fields("libreworkspace.wazuh.connection.api"),
                           test=wazuh.test_api, in_use=wazuh.in_use, clean=wazuh.clean),
            module=module,
        )
        register_connection_kind(
            ConnectionKind(kind=wazuh.KIND_INDEXER, label="libreworkspace.wazuh.connection.indexer",
                           fields=wazuh.connection_fields("libreworkspace.wazuh.connection.indexer"),
                           test=wazuh.test_indexer, in_use=wazuh.in_use, clean=wazuh.clean),
            module=module,
        )
        register_event(wazuh.EVENT, label="libreworkspace.wazuh.events.alarm", module=module,
                       example={"id": "1761818400.123456", "time": "2026-10-30T10:00:00.000+0000", "level": 12,
                                "rule": "550", "description": "Integrity checksum changed.",
                                "groups": ["ossec", "syscheck"], "agent": "server", "path": "/etc/passwd"})
        register_schedule("libreworkspace.wazuh.alarme", label="libreworkspace.wazuh.schedule.alarms",
                          every=wazuh.interval, job=wazuh.watch, module=module)
