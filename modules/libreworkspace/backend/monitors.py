"""
Monitore von aussen auf der Seite „Gesundheit“ - die Quelle bringt eine Erweiterung (heute
`libreworkspace.uptimekuma`). So kennt das Modul Uptime Kuma nicht.

Eine Quelle meldet sich mit `register_monitor_source(name, fetch, module=…)` an (`public/`);
`fetch()` liefert die Monitore als Liste von Dicts:

    {"name": "Matrix", "app": "matrix" | "", "state": "up" | "down" | "pending" | "maintenance",
     "type": "http", "url": "https://…", "response_ms": 120 | None}

Ist die Erweiterung aus, fragt hier niemand nach (aus heisst aus). Scheitert eine Quelle, steht ihr
Name in den Fehlern - ihre Ausfaelle bleiben dann offen, statt still geschlossen zu werden.
"""

from __future__ import annotations

import logging

from core.backend.registry.state import is_enabled

log = logging.getLogger(__name__)

_SOURCES: dict[str, tuple] = {}

STATES = ("up", "down", "pending", "maintenance")


def register_monitor_source(name: str, fetch, *, module: str) -> None:
    _SOURCES[name] = (fetch, module)


def collect() -> tuple[list[dict], list[str]]:
    """(Monitore aller eingeschalteten Quellen, Namen der Quellen, die gerade nicht antworten)."""
    found, failed = [], []
    for name, (fetch, module) in _SOURCES.items():
        if not is_enabled(module):
            continue
        try:
            rows = fetch()
        except Exception:  # noqa: BLE001 - eine Quelle darf die Seite nie mitreissen
            log.warning("Monitore aus %s nicht gelesen", name, exc_info=True)
            failed.append(name)
            continue
        for row in rows or []:
            state = str(row.get("state") or "")
            found.append({
                "source": name,
                "name": str(row.get("name") or "")[:200],
                "app": str(row.get("app") or "")[:64],
                "state": state if state in STATES else "pending",
                "type": str(row.get("type") or "")[:40],
                "url": str(row.get("url") or "")[:500],
                "response_ms": row.get("response_ms") if isinstance(row.get("response_ms"), (int, float)) else None,
            })
    return found, failed
