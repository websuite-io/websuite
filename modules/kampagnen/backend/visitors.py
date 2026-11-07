"""
Besucher je Kampagne oder Quelle - die Zahlen bringt eine Erweiterung (heute `kampagnen.umami`).

Die Erweiterung meldet eine Quelle an (`register_visitor_source`); ohne sie, oder abgeschaltet, hat
die Uebersicht keine Besucher-Spalten. So kennen die Kampagnen Umami nicht.
"""

from __future__ import annotations

from core.backend.registry.state import is_enabled

_SOURCE: dict = {}


def register_visitor_source(source, *, module: str) -> None:
    """`source.available()`, `source.by_campaign(start, end)`, `source.by_source(start, end)` - je `{key: anzahl}`."""
    _SOURCE["source"], _SOURCE["module"] = source, module


def source():
    found = _SOURCE.get("source")
    if found is None or not is_enabled(_SOURCE["module"]):
        return None
    return found if found.available() else None
