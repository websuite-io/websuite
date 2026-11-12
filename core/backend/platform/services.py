"""
Dienste mit langer Laufzeit (Core 1.3.8, `docs/roadmap/v1-3-8/index.md#dienste-mit-langer-laufzeit-python-pakete-der-module`).

Ein Modul meldet einen Dienst an (`register_service`) - etwa Mail, das je Postfach IMAP `IDLE` haelt. Betreut werden
die Dienste vom Prozess der Zeitplaene (`run_schedules --loop`: systemd `modulstack-schedules`, im Container der
Dienst `websuite-scheduler`) - mit dessen Neustart, Haertung und Speichergrenze; eine eigene Einheit braucht es
dafuer nicht. Jeder Dienst laeuft in einem eigenen Faden:

- **an mit dem Modul:** `sync()` startet, was an ist, und haelt an, was aus ist (aus heisst aus);
- **Absturz:** neu gestartet nach 5 s, dann laenger, hoechstens alle 5 Minuten - `stop` beendet auch das Warten;
- **Stand:** `DATA_DIR/services.json` (laeuft, wartet, Neustarts, letzter Fehler ohne Einzelheiten).
"""

from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path

from django.conf import settings
from django.db import close_old_connections, connections

log = logging.getLogger(__name__)
FIRST_PAUSE, MAX_PAUSE = 5, 300
#: So lange wartet `stop_all` hoechstens je Dienst.
STOP_SECONDS = 10


class _Running:
    def __init__(self, service):
        self.service = service
        self.stop = threading.Event()
        self.state = "startet"
        self.restarts = 0
        self.error = ""
        self.since = time.time()
        self.thread = threading.Thread(target=self._loop, name=f"dienst:{service.name}", daemon=True)

    def _loop(self):
        pause = FIRST_PAUSE
        while not self.stop.is_set():
            self.state, self.since = "laeuft", time.time()
            try:
                close_old_connections()
                self.service.run(self.stop)
                if self.stop.is_set():
                    break
                self.error = ""
            except Exception as exc:  # noqa: BLE001 - ein Dienst darf die anderen nicht mitreissen
                log.exception("Dienst %s abgestuerzt", self.service.name)
                self.error = type(exc).__name__
            finally:
                connections.close_all()
            if self.stop.is_set():
                break
            # Kehrte er zurueck, ohne angehalten zu sein, ist das wie ein Absturz - neu, nach einer Pause.
            self.restarts += 1
            self.state = "wartet"
            self.stop.wait(pause)
            pause = min(MAX_PAUSE, pause * 2)
        self.state = "aus"


class Supervisor:
    """Haelt die Dienste der eingeschalteten Module am Laufen - `sync()` regelmaessig, `stop_all()` am Ende."""

    def __init__(self):
        self.running: dict[str, _Running] = {}

    def sync(self) -> None:
        from core.backend.registry import SERVICES
        from core.backend.registry.state import is_enabled

        for name, service in SERVICES.items():
            entry = self.running.get(name)
            alive = entry is not None and entry.thread.is_alive()
            if is_enabled(service.module):
                if not alive:
                    entry = _Running(service)
                    self.running[name] = entry
                    entry.thread.start()
            elif alive:
                entry.stop.set()
        for name in [n for n, e in self.running.items() if n not in SERVICES]:
            self.running[name].stop.set()
        self._write()

    def stop_all(self) -> None:
        for entry in self.running.values():
            entry.stop.set()
        for entry in self.running.values():
            entry.thread.join(STOP_SECONDS)
        self._write()

    def status(self) -> dict:
        return {name: {"state": e.state if e.thread.is_alive() or e.state == "aus" else "aus",
                       "restarts": e.restarts, "error": e.error, "since": int(e.since)}
                for name, e in self.running.items()}

    def _write(self) -> None:
        try:
            path = Path(settings.DATA_DIR) / "services.json"
            tmp = path.with_suffix(".neu")
            tmp.write_text(json.dumps(self.status(), indent=2, sort_keys=True), encoding="utf-8")
            tmp.replace(path)
        except OSError:
            log.warning("Stand der Dienste nicht geschrieben")
