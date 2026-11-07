"""
Die Adresse von Cockpit (`DATA_DIR/libreworkspace-cockpit.json`) und sein Zustand.

Nur `https://` ohne Benutzer, Passwort, Abfrage oder Anker - die Oberflaeche macht daraus Links in
einem neuen Tab. Ob Cockpit laeuft, fragt das Modul die Erweiterung auf dem Server: Cockpit hoert
dort nur auf 127.0.0.1, und Caddy laesst nur private Netze hinein - ein Abruf von hier saehe meist
nur das 403 des Proxys.
"""

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from django.conf import settings

from core.backend.i18n import tr

MAX_URL = 300


class CockpitError(ValueError):
    pass


def _file() -> Path:
    return Path(settings.DATA_DIR) / "libreworkspace-cockpit.json"


def check_url(value: str) -> str:
    """Leer heisst: keine Adresse. Sonst `https://name[:port][/pfad]`, ohne Schraegstrich am Ende."""
    value = (value or "").strip()
    if not value:
        return ""
    if len(value) > MAX_URL or any(ch.isspace() or ord(ch) < 32 for ch in value):
        raise CockpitError(tr("Bitte eine gültige Adresse."))
    parts = urlsplit(value)
    if parts.scheme != "https":
        raise CockpitError(tr("Cockpit nur über https:// – die Anmeldung geht sonst unverschlüsselt."))
    if not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        raise CockpitError(tr("Bitte nur https://name[:port] – ohne Benutzer, Passwort, Abfrage."))
    try:
        port = parts.port
    except ValueError as exc:
        raise CockpitError(tr("Bitte eine gültige Adresse.")) from exc
    host = parts.hostname + (f":{port}" if port else "")
    return f"https://{host}{parts.path.rstrip('/')}"


def read_settings() -> dict:
    try:
        data = json.loads(_file().read_text())
    except (OSError, ValueError):
        data = {}
    try:
        url = check_url(str(data.get("url") or "")) if isinstance(data, dict) else ""
    except CockpitError:
        url = ""
    return {"url": url}


def write_settings(url: str) -> dict:
    path = _file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"url": check_url(url)}))
    os.replace(tmp, path)
    return read_settings()
