"""
Zustand der Apps von Libre Workspace beobachten - Voreinstellung jede Minute, einstellbar 1-15
(`apps.py`, Aufgabe `libreworkspace.health`; Einstellung auf der Seite „Gesundheit“).

Jeder Blick fragt die Erweiterung nach der Uebersicht (`/api/v2/health/overview/`, Server 0.1.3)
und schreibt daraus:

- **Wechsel** einer App (`running`, `degraded`, `stopped`, `failed`, `unknown`) als Ereignis
  `libreworkspace.app.health_changed` - wie bisher, auch wenn die Erweiterung selbst nicht antwortet;
- **Ausfaelle** je App und Teil in die Tabelle (`outages.py`), auch der Monitore von aussen
  (`monitors.py`, Erweiterung `libreworkspace.uptimekuma`), mit den Ereignissen
  `libreworkspace.outage.started` / `.ended`.

Eine Erweiterung von vor 0.1.3 kennt die Uebersicht nicht (404): dann gilt `/api/v2/apps/health/`,
Ausfaelle gibt es dann nur fuer die App als Ganzes.

Der letzte Stand der Wechsel liegt in `DATA_DIR/libreworkspace-health.json`; der erste Blick nach
dem Start ist kein Wechsel. Die Einstellung in `DATA_DIR/libreworkspace-health-settings.json`.
"""

import json
import os
from pathlib import Path

from django.conf import settings

from core.backend.platform.events import notify

from . import client, monitors, outages

#: Minuten zwischen zwei Blicken - Voreinstellung und Grenzen.
DEFAULT_EVERY = 1
MIN_EVERY, MAX_EVERY = 1, 15
#: Warnschwellen fuer RAM, Swap und Platten in Prozent.
DEFAULT_WARN, DEFAULT_CRITICAL = 85, 95


def _state_file() -> Path:
    return Path(settings.DATA_DIR) / "libreworkspace-health.json"


def _settings_file() -> Path:
    return Path(settings.DATA_DIR) / "libreworkspace-health-settings.json"


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _read() -> dict:
    return _read_json(_state_file())


def _write(data: dict) -> None:
    _state_file().write_text(json.dumps(data))


def _clamp(value, low, high, default) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def read_settings() -> dict:
    data = _read_json(_settings_file())
    warn = _clamp(data.get("warn"), 50, 99, DEFAULT_WARN)
    return {
        "every": _clamp(data.get("every"), MIN_EVERY, MAX_EVERY, DEFAULT_EVERY),
        "warn": warn,
        "critical": max(warn + 1, _clamp(data.get("critical"), 51, 100, DEFAULT_CRITICAL)),
    }


def write_settings(values: dict) -> dict:
    current = read_settings()
    merged = {**current, **{k: values[k] for k in ("every", "warn", "critical") if k in values}}
    path = _settings_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(merged))
    os.replace(tmp, path)
    return read_settings()


def interval() -> int:
    """Nur mit Verbindung zu Libre Workspace."""
    return read_settings()["every"] if client.configured() else 0


def fetch_overview() -> dict:
    """Die Uebersicht der Erweiterung - bei einer alten Erweiterung aus `apps/health/` nachgebaut."""
    try:
        return client.get("health/overview/")
    except client.ExtensionError as exc:
        if getattr(exc, "status", None) != 404:
            raise
    apps = client.get("apps/health/").get("apps", {}) or {}
    return {
        "legacy": True,
        "apps": [{"id": app_id, "name": app_id, "health": str((info or {}).get("health") or "unknown"), "parts": []}
                 for app_id, info in apps.items()],
        "system": [],
        "server": None,
    }


def watch() -> str:
    before = _read()
    overview = None
    try:
        overview = fetch_overview()
        now = {str(a.get("id")): str(a.get("health") or "unknown") for a in overview.get("apps") or [] if a.get("id")}
        now["_extension"] = "running"
    except client.ExtensionError:
        now = {**{k: v for k, v in before.items() if k != "_extension"}, "_extension": "failed"}
    changed = 0
    for app_id, state in now.items():
        old = before.get(app_id)
        if old is not None and old != state:
            notify("libreworkspace.app.health_changed", {"id": app_id, "app": app_id, "from": old, "to": state})
            changed += 1
    _write(now)
    opened = closed = 0
    if overview is not None:
        overview["monitors"], overview["monitor_errors"] = monitors.collect()
        opened, closed = outages.record(overview)
    outages.cleanup()
    parts = [f"{changed} Wechsel"] if changed else []
    if opened:
        parts.append(f"{opened} Ausfall/Ausfälle begonnen")
    if closed:
        parts.append(f"{closed} beendet")
    return ", ".join(parts)
