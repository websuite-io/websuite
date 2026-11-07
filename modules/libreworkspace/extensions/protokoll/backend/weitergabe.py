"""
Weitergabe der Protokolle an einen anderen Server (Server 0.1.5, Stufe 4) - Zustand und Alarm.

Eingerichtet wird nur auf dem Server, als root: `websuite-host protokoll --weiterleiten` (rsyslog mit
TLS und Puffer auf der Platte). Die WebSuite liest den Zustand bei der Erweiterung neben Libre
Workspace (`/api/v2/protocol/forwarding/`) und entscheidet hier, ob die Weitergabe **haengt**:

- rsyslog laeuft nicht, oder seine Zaehler sind alt (rsyslog schreibt sie jede Minute);
- es wartet etwas (Warteschlange oder Dateien auf der Platte), und seit der Schwelle ging nichts
  hinueber (Vorgabe 15 Minuten, einstellbar 5-1440);
- rsyslog hat zuletzt etwas verworfen (der Puffer war voll).

Ohne Zaehler (eben eingerichtet) ist der Zustand „unbekannt“, kein Alarm. Wechselt er auf „haengt“,
meldet die Aufgabe `libreworkspace.protokoll.weitergabe` das Ereignis
`libreworkspace.protokoll.weitergabe_haengt` und eine Meldung an die Administratoren (Glocke) - einmal
je Haenger, wieder erst, nachdem es dazwischen lief.

Einstellung in `DATA_DIR/libreworkspace-protokoll.json`, letzter Zustand in
`DATA_DIR/libreworkspace-protokoll-weitergabe.json`.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model

from core.backend.platform import events, notifications
from modules.libreworkspace.public import ExtensionUnavailable, extension_get

MODULE = "libreworkspace.protokoll"
EVENT = "libreworkspace.protokoll.weitergabe_haengt"
DEFAULT_MINUTES, MIN_MINUTES, MAX_MINUTES = 15, 5, 1440
#: Minuten zwischen zwei Blicken der Aufgabe.
EVERY = 5


def _file(name: str) -> Path:
    return Path(settings.DATA_DIR) / name


def _read(name: str) -> dict:
    try:
        data = json.loads(_file(name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write(name: str, data: dict) -> None:
    path = _file(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


def read_settings() -> dict:
    value = _read("libreworkspace-protokoll.json").get("stuck_minutes")
    if not isinstance(value, int) or isinstance(value, bool) or not MIN_MINUTES <= value <= MAX_MINUTES:
        value = DEFAULT_MINUTES
    return {"stuck_minutes": value}


def write_settings(minutes: int) -> dict:
    if not isinstance(minutes, int) or isinstance(minutes, bool) or not MIN_MINUTES <= minutes <= MAX_MINUTES:
        raise ValueError(minutes)
    _write("libreworkspace-protokoll.json", {**_read("libreworkspace-protokoll.json"), "stuck_minutes": minutes})
    return read_settings()


def _when(value) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def _count(value) -> int:
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else 0


def evaluate(data: dict | None, minutes: int, now: datetime | None = None) -> dict:
    """`{state: off|unknown|ok|stuck, reasons: [...], waiting, since}` - nur aus den Zahlen der Erweiterung."""
    now = now or datetime.now(timezone.utc)
    if not isinstance(data, dict) or not data.get("configured"):
        return {"state": "off", "reasons": [], "waiting": False, "since": None}
    reasons = []
    if data.get("active") is False:
        reasons.append("inactive")
    stats_at = _when(data.get("stats_at"))
    interval = data.get("interval") if isinstance(data.get("interval"), int) else 60
    waiting = _count(data.get("queue")) > 0 or _count(data.get("disk_bytes")) > 0
    reference = _when(data.get("last_success")) or _when(data.get("window_start"))
    if stats_at is None:
        return {"state": "stuck" if reasons else "unknown", "reasons": reasons, "waiting": waiting, "since": None}
    if now - stats_at > timedelta(seconds=interval * 3 + 120):
        reasons.append("stale")
    if waiting and reference is not None and now - reference > timedelta(minutes=minutes):
        reasons.append("no_progress")
    if data.get("dropped_recently"):
        reasons.append("dropped")
    return {
        "state": "stuck" if reasons else "ok",
        "reasons": reasons,
        "waiting": waiting,
        "since": reference.isoformat() if reasons and reference else None,
    }


def fetch() -> dict:
    """Zustand und Bewertung - fuer die Seite Gesundheit. Ohne Erweiterung: `error` mit Satz."""
    current = read_settings()
    try:
        data = extension_get("protocol/forwarding/")
    except ExtensionUnavailable as exc:
        return {"forwarding": None, "error": str(exc), "evaluation": evaluate(None, current["stuck_minutes"]),
                "settings": current}
    return {"forwarding": data, "error": "", "evaluation": evaluate(data, current["stuck_minutes"]), "settings": current}


def _admins():
    return get_user_model().objects.filter(is_staff=True, is_active=True)


def watch() -> str:
    """Die Aufgabe: haengt die Weitergabe neu, Ereignis und Glocke - sonst nur den Stand merken."""
    try:
        data = extension_get("protocol/forwarding/")
    except ExtensionUnavailable:
        return "Erweiterung nicht erreichbar"
    result = evaluate(data, read_settings()["stuck_minutes"])
    before = _read("libreworkspace-protokoll-weitergabe.json")
    stuck = result["state"] == "stuck"
    now = datetime.now(timezone.utc).isoformat()
    if stuck and not before.get("stuck"):
        payload = {
            "target": str(data.get("target") or "")[:300],
            "reasons": result["reasons"],
            "queue": _count(data.get("queue")),
            "disk_bytes": _count(data.get("disk_bytes")),
            "last_success": data.get("last_success"),
            "since": result["since"],
        }
        events.notify(EVENT, payload)
        for user in _admins():
            notifications.notify(user, module=MODULE, key="libreworkspace.protokoll.weitergabe.notify",
                                 params={"target": payload["target"]}, href="/libreworkspace/gesundheit",
                                 dedupe=f"weitergabe-{now}")
    if result["state"] in ("ok", "stuck", "off"):
        _write("libreworkspace-protokoll-weitergabe.json", {"stuck": stuck, "at": now})
    return f"Weitergabe: {result['state']}" + (f" ({', '.join(result['reasons'])})" if result["reasons"] else "")
