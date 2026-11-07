"""
Welche Frappe-Apps die Erweiterungen der Module brauchen - angemeldet ueber `require_apps`.

Eine Erweiterung, die auf Frappe laeuft, sagt in ihrem `ready()`, welche Apps auf der Site sein
muessen (`require_apps("tickets.helpdesk", ["helpdesk"])`). Die Einstellungsseite des Moduls
vergleicht das mit den installierten Apps der Instanz; spaeter leitet die Installation daraus ab,
was nachzuinstallieren ist (Frappe 0.1, `docs/module/frappe/roadmap/v0-1/`).

Angemeldet ist sie auch, wenn sie aus ist - gezeigt wird dann „aus“, gebraucht wird nichts
(„aus heisst aus“).
"""

from __future__ import annotations

import re

from core.backend.registry import RegistryError

from .client import APP_NAME

#: `crm.frappe_crm`, `kpi.insights` - die Kennung eines Moduls oder einer Erweiterung.
MODULE_KEY = re.compile(r"^[a-z][a-z0-9_]{0,31}(\.[a-z][a-z0-9_]{0,31})?$")

REQUIRED: dict[str, tuple[str, ...]] = {}


def require_apps(module: str, apps) -> None:
    """Die Frappe-Apps, die `module` (eine Erweiterung oder ein Modul) auf der Site braucht."""
    if not isinstance(module, str) or not MODULE_KEY.match(module):
        raise RegistryError(f"require_apps: {module!r} ist keine Kennung eines Moduls oder einer Erweiterung.")
    names = tuple(dict.fromkeys(apps if not isinstance(apps, str) else (apps,)))
    if not names or not all(isinstance(app, str) and APP_NAME.match(app) for app in names):
        raise RegistryError(f"require_apps({module!r}): {list(names)!r} sind keine Namen von Frappe-Apps.")
    known = REQUIRED.get(module)
    if known is not None and known != names:
        raise RegistryError(f"require_apps: {module!r} hat schon {list(known)!r} angemeldet.")
    REQUIRED[module] = names


def required_apps(*, enabled_only: bool = True) -> dict[str, tuple[str, ...]]:
    """`{modul: (app, …)}` - ohne `enabled_only=False` nur, was gerade an ist; ist Frappe aus, nichts."""
    from core.backend.registry.state import is_enabled

    if enabled_only and not is_enabled("frappe"):
        return {}
    return {module: apps for module, apps in REQUIRED.items() if not enabled_only or is_enabled(module)}


def _label(module: str) -> str:
    from django.conf import settings

    product = getattr(settings, "PRODUCT", None)
    if "." in module:
        spec = next((e for e in getattr(product, "extensions", ()) if e.id == module), None)
    else:
        spec = product.spec(module) if hasattr(product, "spec") else None
    return str(getattr(spec, "label", "") or module)


def requirement_status(installed: set[str] | None) -> list[dict]:
    """
    Je Anmeldung: Kennung, Name, ob sie an ist, und je App, ob sie auf der Site ist -
    `installed=None` heisst: unbekannt (keine Verbindung), dann steht dort `None`.
    """
    from core.backend.registry.state import is_enabled

    rows = []
    for module in sorted(REQUIRED):
        apps = [{"name": app, "installed": None if installed is None else app in installed} for app in REQUIRED[module]]
        rows.append({"module": module, "label": _label(module), "enabled": is_enabled(module), "apps": apps})
    return rows
