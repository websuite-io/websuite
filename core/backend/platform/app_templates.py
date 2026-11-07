"""
App-Vorlagen installieren - der Core bringt Vorlage (eines Moduls) und Installer (eines anderen
Moduls) zusammen, ohne einen von beiden zu kennen (docs/roadmap/v1-3/apps.md).

Ein Modul meldet mit `register_app_template` eine Compose-Datei an (Automationen: n8n,
Activepieces), ein anderes mit `register_app_installer` den Weg auf den Server (Libre Workspace:
als eigene App in dessen Warteschlange). Hier werden die Geheimnisse der Vorlage erzeugt - sie
verlassen den Server nur in der Compose-Datei, die der Installer dort ablegt.
"""

from __future__ import annotations

import re
import secrets
from pathlib import Path

from core.backend.registry import APP_INSTALLERS, APP_TEMPLATES, AppInstallError, AppInstaller, AppTemplate
from core.backend.registry.state import is_enabled
from core.backend.i18n import tr

SECRET = re.compile(r"__SECRET_([A-Z0-9_]{1,40})__")
STATES = ("missing", "installing", "installed", "failed")


def template(template_id: str) -> AppTemplate | None:
    found = APP_TEMPLATES.get(template_id)
    if found is None or (found.module != "core" and not is_enabled(found.module)):
        return None
    return found


def installer() -> AppInstaller | None:
    """Der erste eingeschaltete Installer - heute gibt es nur Libre Workspace."""
    return next((i for i in APP_INSTALLERS.values() if i.module == "core" or is_enabled(i.module)), None)


def fill_secrets(text: str) -> str:
    """Jedes `__SECRET_<NAME>__` durch einen neuen Zufallswert - gleicher Name, gleicher Wert."""
    values: dict[str, str] = {}
    return SECRET.sub(lambda m: values.setdefault(m.group(1), secrets.token_hex(16)), text)


def state(found: AppTemplate) -> dict:
    """`installer`: kann dieser Server sie installieren? `state`: wie weit ist sie dort."""
    way = installer()
    if way is None:
        return {"id": found.id, "installer": False, "state": "missing"}
    try:
        current = str(way.state(found.id))
    except AppInstallError as error:
        # Der Installer ist da, aber nicht nutzbar (Libre Workspace nicht eingerichtet, nicht
        # erreichbar) - dann bietet die Oberflaeche kein Installieren an, das nur scheitern wuerde.
        return {"id": found.id, "installer": False, "state": "missing", "error": str(error)}
    return {"id": found.id, "installer": True, "state": current if current in STATES else "missing"}


def install(found: AppTemplate, *, force: bool = False) -> dict:
    way = installer()
    if way is None:
        raise AppInstallError(tr("Dieser Server kann keine Apps installieren - kein Modul bietet es an."), status=409)
    compose = fill_secrets(Path(found.compose).read_text(encoding="utf-8"))
    result = way.install({
        "id": found.id, "name": found.name, "description": found.description, "compose": compose,
        "subdomain": found.subdomain, "port": found.port, "ram_mb": found.ram_mb, "disk_mb": found.disk_mb,
        "force": bool(force),
    })
    return {**state(found), "task": (result or {}).get("task")}
