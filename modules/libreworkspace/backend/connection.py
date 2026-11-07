"""
Wo Libre Workspace ist - eingestellt in der Oberflaeche, `DATA_DIR/libreworkspace.json`.

Vorher nur ueber die Umgebung (``MODULSTACK_LW_EXT_URL``, ``_KEY``,
``_PORTAL_URL``); die gilt weiter, wenn die Datei einen Wert nicht nennt. So
laesst sich die Verbindung in der Einrichtung und in der App „Server" setzen,
ohne an den Dienst zu muessen, und ein bestehender Betrieb mit Umgebung bleibt,
wie er ist.

Der Schluessel laesst sich schreiben, aber nicht lesen: die API meldet nur, ob
einer da ist. Er steht im Klartext in der Datei, wie vorher in der Umgebung -
die Datei liegt bei der Datenbank und ist nur fuer den Dienst lesbar.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

CONNECTION_FILE = "libreworkspace.json"
FIELDS = ("url", "portal_url", "key")


def connection_path(data_dir: Path) -> Path:
    return Path(data_dir) / CONNECTION_FILE


def read_connection(data_dir: Path) -> dict:
    """Was in der Datei steht - leer, wenn es sie nicht gibt oder sie kaputt ist."""
    try:
        data = json.loads(connection_path(data_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {k: str(data[k]).strip() for k in FIELDS if isinstance(data.get(k), str) and data[k].strip()}


def write_connection(data_dir: Path, values: dict) -> None:
    """Atomar schreiben; leere Werte fallen heraus (dann gilt wieder die Umgebung)."""
    path = connection_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    clean = {k: str(values[k]).strip() for k in FIELDS if str(values.get(k) or "").strip()}
    tmp.write_text(json.dumps(clean, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def setting(name: str, env: str) -> str:
    """Erst die Datei, dann die Umgebung."""
    from django.conf import settings

    return read_connection(settings.DATA_DIR).get(name) or os.environ.get(env, "")
