"""
Zeitplaene der Module: was faellig ist, starten - und festhalten, wie es lief.

Ein Modul meldet seine Aufgaben mit `register_schedule()` an (`registry/__init__.py`).
Gestartet werden sie vom Dienst `manage.py run_schedules` - als Schleife neben dem
Server (`dev.sh`, Container) oder einmal je Minute per systemd-Timer.
Vorher fragten die Seiten des CRM `/api/crm/tick`, und ohne Besuch lief nichts.

Je Aufgabe zwei Dateien unter `DATA_DIR/schedules/`:

- `<name>.json` - der letzte Lauf: `state` (`running`, `done`, `failed`),
  `started_at`, `finished_at`, `result` oder `error`, `by` (`zeitplan`, ein Konto).
- `<name>.lock` - die Sperre (`flock`). Wer sie haelt, laeuft gerade; ein zweiter
  Start derselben Aufgabe (Schleife und „Jetzt ausfuehren“ zugleich) bekommt sie
  nicht und laesst es. Stirbt der Prozess, gibt das System die Sperre frei - ein
  `running` ohne gehaltene Sperre ist also ein abgebrochener Lauf.

Eine Datei je Aufgabe statt einer gemeinsamen, damit zwei Prozesse nie dieselbe
Datei schreiben.
"""

from __future__ import annotations

import fcntl
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.db import close_old_connections, connection
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from core.backend.registry import SCHEDULES, Schedule
from core.backend.registry.state import is_enabled

from . import events


def _dir() -> Path:
    path = Path(settings.DATA_DIR) / "schedules"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _file(name: str, suffix: str) -> Path:
    return _dir() / f"{name}{suffix}"


def _write(name: str, data: dict) -> None:
    path = _file(name, ".json")
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _tidy_connections() -> None:
    """
    Alte Verbindungen schliessen - im Dienst noetig, weil er lange laeuft. Startet eine Anfrage
    eine Aufgabe (etwa der Abgleich beim Oeffnen des Portals) und steckt in einer Transaktion,
    bleibt die Verbindung, wie sie ist.
    """
    if not connection.in_atomic_block:
        close_old_connections()


def _locked(name: str) -> bool:
    """Haelt gerade ein Prozess die Sperre dieser Aufgabe?"""
    with _file(name, ".lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return True
        fcntl.flock(handle, fcntl.LOCK_UN)
        return False


def last_run(name: str) -> dict:
    """Der letzte Lauf - ein `running`, dessen Prozess nicht mehr lebt, ist gescheitert."""
    try:
        data = json.loads(_file(name, ".json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    if data.get("state") == "running" and not _locked(name):
        data = {**data, "state": "failed", "error": "Der Lauf wurde unterbrochen."}
    return data


def find(name: str) -> Schedule | None:
    return SCHEDULES.get(name)


def due(schedule: Schedule, now: datetime | None = None) -> bool:
    """Faellig: mit Zeitplan, Modul eingeschaltet, letzter Start lange genug her."""
    minutes = schedule.interval_minutes()
    if not minutes or not is_enabled(schedule.module):
        return False
    started = parse_datetime(last_run(schedule.name).get("started_at") or "")
    return started is None or (now or timezone.now()) - started >= timedelta(minutes=minutes)


def run(schedule: Schedule, *, by: str = "zeitplan") -> bool:
    """
    Die Aufgabe hier ausfuehren, unter ihrer Sperre. `False`, wenn sie schon laeuft.

    Fehler der Aufgabe werden festgehalten, nicht weitergereicht - eine kaputte Aufgabe
    soll die anderen nicht aufhalten.
    """
    with _file(schedule.name, ".lock").open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        before = last_run(schedule.name).get("state")
        state = {"state": "running", "started_at": timezone.now().isoformat(), "by": by, "pid": os.getpid()}
        _write(schedule.name, state)
        # Ein langer Dienst haelt sonst Verbindungen, die die Datenbank laengst geschlossen hat.
        _tidy_connections()
        try:
            result = schedule.job()
        except Exception as error:  # noqa: BLE001 - jede Aufgabe darf scheitern, ohne den Dienst
            message = str(error) or type(error).__name__
            _write(schedule.name, {**state, "state": "failed", "finished_at": timezone.now().isoformat(),
                                   "error": message})
            # Ausfaelle in den Ereignisspeicher - jeder gescheiterte Lauf, und wann es wieder geht.
            events.notify("core.schedule.failed", {"id": schedule.name, "module": schedule.module, "error": message[:500]})
        else:
            _write(schedule.name, {**state, "state": "done", "finished_at": timezone.now().isoformat(),
                                   "result": str(result or "")[:500]})
            if before == "failed":
                events.notify("core.schedule.recovered", {"id": schedule.name, "module": schedule.module})
        finally:
            _tidy_connections()
            fcntl.flock(handle, fcntl.LOCK_UN)
    return True


def run_due(now: datetime | None = None) -> list[str]:
    """Alle faelligen Aufgaben nacheinander - die Namen der gestarteten."""
    started = []
    for schedule in list(SCHEDULES.values()):
        if due(schedule, now) and run(schedule):
            started.append(schedule.name)
    return started


def describe(module: str) -> list[dict]:
    """
    Die Aufgaben eines Moduls, wie Einstellungen → Module sie zeigt - die eigenen immer (bei
    abgeschaltetem Modul ausgegraut), die seiner Erweiterungen nur, solange sie an sind.
    """
    return [
        {
            "name": schedule.name,
            "label": schedule.label,
            "every_minutes": schedule.interval_minutes(),
            **{key: value for key, value in last_run(schedule.name).items() if key != "pid"},
        }
        for schedule in SCHEDULES.values()
        if schedule.module == module
        or (schedule.module.split(".", 1)[0] == module and is_enabled(schedule.module))
    ]


def launch(name: str, username: str) -> None:
    """„Jetzt ausfuehren“: die Aufgabe in einem eigenen Prozess, losgeloest vom Server."""
    root = Path(settings.REPO_ROOT)
    log = _file("schedules", ".log").open("a", encoding="utf-8")
    subprocess.Popen(
        [sys.executable, str(root / "core" / "backend" / "manage.py"), "run_schedules", "--only", name, "--by", username],
        cwd=root,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        env={**os.environ, "MODULSTACK_DATA_DIR": str(settings.DATA_DIR), "MODULSTACK_PRODUCT": settings.PRODUCT.name},
    )
