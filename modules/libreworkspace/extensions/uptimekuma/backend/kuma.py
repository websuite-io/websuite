"""
Uptime Kuma lesen - die Monitore aus `/metrics` (Prometheus-Text), mit API-Schluessel.

Uptime Kuma gibt dort je Monitor `monitor_status` (0 aus, 1 an, 2 wartet, 3 Wartung) und
`monitor_response_time` aus. Angemeldet wird mit dem API-Schluessel als Passwort (Basic, ohne
Benutzer) - so verlangt es Uptime Kuma fuer `/metrics`. Nur lesend.

Eingestellt in `DATA_DIR/libreworkspace-uptimekuma.json` (Adresse, Schluessel, Zuordnung
Monitor -> App), nur fuer den Dienst lesbar. Der Schluessel laesst sich schreiben, nie lesen.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings

from core.backend.i18n import tr
from core.backend.outbound import OutboundError, request as outbound

FILE = "libreworkspace-uptimekuma.json"
STATUS = {"0": "down", "1": "up", "2": "pending", "3": "maintenance"}
APP_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_LINE = re.compile(r"^(monitor_status|monitor_response_time)\{(.*)\}\s+(\S+)\s*$")
_LABEL = re.compile(r'(\w+)="((?:[^"\\]|\\.)*)"')


class KumaError(Exception):
    """Ein Satz fuer die Oberflaeche - ohne Adresse, ohne Ausnahme darin."""


def _path() -> Path:
    return Path(settings.DATA_DIR) / FILE


def read_settings() -> dict:
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"url": "", "key": "", "apps": {}}
    if not isinstance(data, dict):
        return {"url": "", "key": "", "apps": {}}
    apps = data.get("apps") if isinstance(data.get("apps"), dict) else {}
    return {
        "url": str(data.get("url") or ""),
        "key": str(data.get("key") or ""),
        "apps": {str(k)[:200]: str(v) for k, v in apps.items() if isinstance(v, str) and APP_ID.match(v)},
    }


def check_url(url: str) -> str:
    """https:// ueberall, http:// nur auf diesem Rechner - der Schluessel geht mit."""
    url = url.strip().rstrip("/")
    if not url:
        return ""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise KumaError(tr("Die Adresse beginnt mit http:// oder https://."))
    if parsed.scheme == "http" and parsed.hostname not in ("localhost", "127.0.0.1", "::1"):
        raise KumaError(tr("Uptime Kuma über http:// nur auf diesem Rechner (127.0.0.1) – sonst https://."))
    return url


def write_settings(values: dict) -> dict:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(values, ensure_ascii=False), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    return read_settings()


def configured() -> bool:
    current = read_settings()
    return bool(current["url"] and current["key"])


def parse(text: str) -> dict[str, dict]:
    """{Name: {state, type, url, response_ms}} aus dem Text von `/metrics`."""
    found: dict[str, dict] = {}
    for line in text.splitlines():
        match = _LINE.match(line.strip())
        if not match:
            continue
        metric, raw_labels, value = match.groups()
        labels = {k: v.replace('\\"', '"').replace("\\\\", "\\") for k, v in _LABEL.findall(raw_labels)}
        name = labels.get("monitor_name", "")
        if not name:
            continue
        entry = found.setdefault(name, {"name": name, "type": labels.get("monitor_type", ""),
                                        "url": "" if labels.get("monitor_url") in (None, "null", "https://") else labels["monitor_url"],
                                        "state": "pending", "response_ms": None})
        if metric == "monitor_status":
            entry["state"] = STATUS.get(value.split(".")[0], "pending")
        else:
            try:
                entry["response_ms"] = round(float(value))
            except ValueError:
                pass
    return found


def fetch(url: str, key: str) -> dict[str, dict]:
    try:
        response = outbound("GET", f"{url}/metrics", auth=("", key), purpose="libreworkspace.uptimekuma", timeout=15,
                            headers={"Accept": "text/plain"})
    except OutboundError as exc:
        if exc.status in (401, 403):
            raise KumaError(tr("Uptime Kuma lehnt den API-Schlüssel ab.")) from exc
        raise KumaError(tr("Uptime Kuma antwortet nicht.")) from exc
    return parse(response.text)


def monitors() -> list[dict]:
    """Die Quelle fuer die Seite „Gesundheit“ (`register_monitor_source`) - leer ohne Einrichtung."""
    current = read_settings()
    if not (current["url"] and current["key"]):
        return []
    rows = fetch(current["url"], current["key"])
    return [{**row, "app": current["apps"].get(name, "")} for name, row in sorted(rows.items())]
