"""
Der Rust-Teil des Core - `modulstack_native`, gebaut aus `core/native/` (Plan:
`docs/roadmap/v1-3-10/rust.md`).

Python fragt hier, ob Rust da ist, und nimmt sonst seine eigene Fassung: Solange eine Rust-Fassung
neu ist, bleibt die Python-Fassung daneben, und `MODULSTACK_NATIVE=0` schaltet auf sie zurueck.
Fehlt die Erweiterung (nicht gebaut, andere Plattform), laeuft alles in Python weiter - das ist kein
Fehler, nur langsamer.

    from core.backend import native

    if native.available():
        native.module().check_size(data, max_bytes)

Fehler aus Rust kommen als `NativeError` (ein `ValueError`), nur mit eigenem Satz, nie mit Pfaden;
ein Panic in Rust wird `NativeError("interner Fehler")`.
"""

from __future__ import annotations

import importlib
import os
from types import ModuleType

#: Die Fassung, die der Code erwartet - passt die gebaute Erweiterung nicht, gilt sie als nicht da.
EXPECTED_VERSION = "0.1.0"


class NativeError(ValueError):
    """Ersatz, solange die Erweiterung fehlt - dieselbe Art Fehler wie aus Rust."""


_loaded: ModuleType | None = None
_tried = False


def enabled() -> bool:
    """`MODULSTACK_NATIVE=0` schaltet Rust ab (Rueckweg, solange eine Rust-Fassung neu ist)."""
    return os.environ.get("MODULSTACK_NATIVE", "1").strip() != "0"


def module() -> ModuleType | None:
    """Die Erweiterung, wenn sie da ist, eingeschaltet und zur erwarteten Fassung passt."""
    global _loaded, _tried
    if not enabled():
        return None
    if not _tried:
        _tried = True
        try:
            candidate = importlib.import_module("modulstack_native")
        except ImportError:
            candidate = None
        if candidate is not None and getattr(candidate, "version", lambda: "")() == EXPECTED_VERSION:
            _loaded = candidate
    return _loaded


def available() -> bool:
    return module() is not None


def error_type() -> type[ValueError]:
    """Die Fehlerklasse, die ein Aufruf werfen kann - aus Rust oder der Ersatz."""
    loaded = module()
    return getattr(loaded, "NativeError", NativeError) if loaded is not None else NativeError


def status() -> dict:
    """Fuer Einstellungen → Über: ist Rust da, welche Fassung, abgeschaltet?"""
    loaded = module()
    return {
        "enabled": enabled(),
        "available": loaded is not None,
        "version": loaded.version() if loaded is not None else None,
    }


def reset_for_tests() -> None:
    global _loaded, _tried
    _loaded, _tried = None, False
