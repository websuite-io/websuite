"""
Was das CRM an NocoDB einstellt - `DATA_DIR/crm_nocodb.json`, nur fuer Admins.

Die **Zugangsdaten stehen hier nicht**: das CRM speichert nur die `id` einer
Verbindung aus dem Core (Einstellungen → Verbindungen, `core.Connection`) und
holt Adresse und Token zur Laufzeit mit `connections.get()`. Hier steht, was nur
das CRM betrifft:

- `connection_id`, `base_id` - welche Verbindung, welches Projekt in NocoDB
- `people_table` - die Tabelle, deren Zeilen Personen bei Firmen sind (Kontakte; der Status geht an die Organisation)
- `tables` - je Tabelle der Base (Id von NocoDB): Titel, Spalten, Zeilen,
  `enabled` (uebernehmen), `label`, `in_sidebar`, `gone` (in NocoDB verschwunden)
- `mapping` - die Feldzuordnung der Personentabelle (`nocodb.DEFAULT_FIELDS`)
- `interval_minutes` - Abgleich nach Zeitplan (0 = nur von Hand), `schedule.py`
- `write_back` - Status-Aenderungen im CRM nach NocoDB zurueckschreiben

Daneben `DATA_DIR/crm_sync.json`: der Stand des Abgleichs im Hintergrund.

Geschrieben wird atomar und nur fuer den Dienst lesbar, wie
`modules/libreworkspace/backend/connection.py`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from django.conf import settings

CONFIG_FILE = "crm_nocodb.json"
SYNC_FILE = "crm_sync.json"


def _path(name: str) -> Path:
    return Path(settings.DATA_DIR) / name


def _read(name: str) -> dict:
    try:
        data = json.loads(_path(name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(name: str, data: dict) -> None:
    path = _path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def read() -> dict:
    data = _read(CONFIG_FILE)
    data.setdefault("connection_id", "")
    data.setdefault("base_id", "")
    data.setdefault("people_table", "")
    data.setdefault("tables", {})
    data.setdefault("mapping", {})
    return data


def write(data: dict) -> None:
    _write(CONFIG_FILE, data)


def table_settings(table_id: str) -> dict:
    """Wie eine Tabelle eingestellt ist - Vorgabe fuer eine neue: uebernehmen, in der Seitenleiste."""
    entry = read()["tables"].get(table_id) or {}
    return {
        "enabled": entry.get("enabled", True),
        "label": entry.get("label") or "",
        "in_sidebar": entry.get("in_sidebar", True),
    }


def read_sync() -> dict:
    return _read(SYNC_FILE) or {"state": "idle"}


def write_sync(data: dict) -> None:
    _write(SYNC_FILE, data)
