"""
Die eigenen Werkzeuge der WebSuite ausfuehren (`register_mcp_tools`, Core 1.3.11) - ein Weg fuer jeden, der sie
aufruft: den MCP-Server (`core/extensions/mcp`) und den KI-Chat (Modul `ki`).

- **Welche:** nur Werkzeuge eingeschalteter Module, die das Konto nutzen darf (`is_allowed`); aendernde nur, wenn
  der Aufrufer sie zulaesst (`writes`). Nie fuer ein Demo-Konto auf einer Demo-Instanz.
- **Wie:** in einer Transaktion und unter dem Konto (`acting_as`, Weg `via`) - der Verlauf je Feld nennt, woher
  eine Aenderung kam. Das Werkzeug prueft wie `/api/db` selbst (`base_queryset`, Rechte je Spalte).
- **Antwort:** wie MCP (`content`, `structuredContent`, `isError`). Ein Fehler des Werkzeugs ist ein Satz, nie ein
  Text der Datenbank oder ein Stacktrace.
"""

from __future__ import annotations

import json
import logging

from django.db import IntegrityError, transaction

from core.backend.database.actor import acting_as
from core.backend.database.errors import integrity_message
from core.backend.i18n import tr
from core.backend.registry import MCP_TOOLS, McpToolError
from core.backend.registry.access import is_allowed
from core.backend.registry.state import is_enabled

log = logging.getLogger(__name__)


def usable(user, *, writes: bool) -> list:
    """Die eigenen Werkzeuge, die dieses Konto aufrufen darf - aendernde nur mit `writes`."""
    from core.backend.platform.demo import demo_locked

    if user is None or not getattr(user, "is_authenticated", False) or demo_locked(user):
        return []
    return [t for t in MCP_TOOLS.values()
            if is_enabled(t.module) and is_allowed(user, t.module) and (writes or not t.writes)]


def find(user, name: str, *, writes: bool):
    """Ein Werkzeug nach Namen - nur, wenn dieses Konto es aufrufen darf; sonst `None`."""
    tool = MCP_TOOLS.get(name)
    return tool if tool is not None and tool in usable(user, writes=writes) else None


def run(user, tool, arguments, *, via: str) -> dict:
    """Ein eigenes Werkzeug ausfuehren - geprueft wie `find`, in einer Transaktion, unter dem Konto."""
    if find(user, tool.name, writes=bool(tool.writes)) is None:
        return _error(tr("Dieses Werkzeug ist für dich nicht freigegeben."))
    if not isinstance(arguments, dict):
        return _error(tr("Die Argumente müssen ein Objekt sein."))
    try:
        with transaction.atomic(), acting_as(user, via=via):
            value = tool.handler(user, arguments)
    except McpToolError as exc:
        return _error(str(exc))
    except IntegrityError as exc:
        # Wie `/api/db`: der Satz einer Regel (`DataRuleError`), nie der Text der Datenbank.
        return _error(integrity_message(exc))
    except Exception:  # noqa: BLE001 - der Aufrufer erfaehrt, dass es scheiterte; Einzelheiten nur im Protokoll
        log.exception("Werkzeug %s ist gescheitert (%s)", tool.name, via)
        return _error(tr("Das Werkzeug ist gescheitert - Einzelheiten stehen im Protokoll des Servers."))
    payload = {"content": [{"type": "text", "text": json.dumps(value, ensure_ascii=False, indent=1, default=str)}],
               "isError": False}
    if isinstance(value, dict):
        payload["structuredContent"] = value
    return payload


def _error(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": True}
