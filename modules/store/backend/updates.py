"""
Updates der Community-Module aus ihren Quellen (Einzel-Updates, Stufe 4 - `docs/roadmap/v1-3-2/einzel-updates.md`).

Seit Core 1.3.9 (ein Repository) nur fuer Module, die nicht zur WebSuite gehoeren: die der WebSuite
kommen mit ihrem Update. Ein Modul aktualisiert sich aus der Quelle, aus der es kam (`origin`).

Der Installer kennt nur einen Auftrag zur Zeit (`installer/jobs.py`). „Alle aktualisieren“ ist
deshalb eine Warteschlange in `DATA_DIR/store-updates.json`: der Zeitplan `store.updates` startet,
sobald der Installer frei ist, das naechste Update - jedes mit dem erprobten Ablauf (pruefen,
entpacken, bauen, migrieren, Probestart, Rueckweg). Laeuft nichts in der Schlange, ruht er.
"""

from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from core.backend.installer import jobs
from core.backend.registry.activation import core_version, untested

from . import catalog


def _file() -> Path:
    return Path(settings.DATA_DIR) / "store-updates.json"


def _read() -> dict:
    try:
        data = json.loads(_file().read_text())
    except (OSError, ValueError):
        data = {}
    return data if isinstance(data, dict) else {}


def _write(data: dict) -> None:
    tmp = _file().with_suffix(".neu")
    tmp.write_text(json.dumps(data))
    tmp.replace(_file())


def _found() -> list[tuple]:
    """[(Quelle, Paket, beste Fassung)] je Community-Modul mit neuerer Fassung im Kanal."""
    from .api import _channel, _installed, _offer_for

    installed = _installed()
    versions = {k: v["version"] for k, v in installed.items()}
    kern = core_version()
    out = []
    for key, have in installed.items():
        if have["kind"] != "module" or have.get("builtin"):
            continue
        source, pkg = _offer_for(key, installed)
        if pkg is None:
            continue
        best = catalog.best_version(pkg, kern, versions, _channel(key, installed)[0])
        if best and catalog._vkey(best["version"]) > catalog._vkey(have["version"]):
            out.append((key, have, source, pkg, best))
    return out


def available() -> list[dict]:
    """Je installiertem Community-Modul: gibt es im Kanal seiner Quelle eine neuere Fassung, die passt?"""
    from .api import _channel, _installed

    installed = _installed()
    kern = core_version()
    out = []
    for key, have, source, _pkg, best in _found():
        tested = str(best.get("tested_core") or "")
        out.append({"key": key, "label": have["label"], "installed": have["version"], "version": best["version"],
                    "stage": best.get("stage", "release"), "channel": _channel(key, installed)[0], "testedCore": tested,
                    "untested": untested(kern, tested), "changes": best.get("changes", ""),
                    "news": catalog.news(best), "source": source.id, "auto": source.auto})
    return out


def state() -> dict:
    data = _read()
    return {"queue": list(data.get("queue") or []), "last": data.get("last"), "busy": jobs.busy(Path(settings.DATA_DIR))}


def enqueue(keys: list[str]) -> dict:
    """Nur, was wirklich ein Update hat - in der Reihenfolge des Katalogs."""
    wanted = set(keys)
    found = [u["key"] for u in available() if u["key"] in wanted]
    data = _read()
    queue = [k for k in data.get("queue") or [] if k not in found] + found
    data["queue"] = queue
    _write(data)
    return state()


def run_queue() -> str:
    """Das naechste Update starten, sobald der Installer frei ist (Zeitplan `store.updates`)."""
    data = _read()
    queue = list(data.get("queue") or [])
    if not queue:
        return ""
    if jobs.busy(Path(settings.DATA_DIR)):
        return "wartet auf den laufenden Auftrag"
    key = queue.pop(0)
    data["queue"] = queue
    result = _start(key)
    data["last"] = {"key": key, "at": timezone.now().isoformat(), "result": result}
    _write(data)
    return f"{key}: {result}"


def _start(key: str) -> str:
    from ninja.errors import HttpError

    from .api import install_from

    found = next((f for f in _found() if f[0] == key), None)
    if found is None:
        return "kein Update mehr"
    _key, _have, source, pkg, best = found
    try:
        job = install_from(source, pkg, best, "update", key)
    except (catalog.CatalogError, HttpError) as exc:
        return f"nicht gestartet: {getattr(exc, 'message', None) or exc}"
    return f"{best['version']} gestartet (Auftrag {job.get('id', '?')})"


def interval() -> int:
    """Jede Minute, solange etwas in der Schlange steht - sonst ruht der Zeitplan."""
    return 1 if _read().get("queue") else 0


#: Nach dem Fenster des Core (3:30-4:00, `modulstack-update-auto.timer`): erst der Core, dann die Module.
NIGHT_START, NIGHT_END = (4, 15), (5, 45)


def nightly() -> str:
    """
    Nachts automatisch (Einzel-Updates, Stufe 5; Store 0.2): je Quelle mit „automatisch“ reiht der
    Store einmal je Nacht die Updates ihrer Module ein - der Zeitplan `store.updates` spielt sie
    nacheinander ein, jedes mit eigenem Rueckweg. Nur aus Quellen, die eine Signatur verlangen und
    gueltig signiert sind; die Quelle des Betreibers folgt „Nachts automatisch aktualisieren“.
    """
    from . import sources

    if not any(s.auto for s in sources.all_sources()):
        return ""
    now = timezone.localtime()
    if not (NIGHT_START <= (now.hour, now.minute) <= NIGHT_END):
        return ""
    data = _read()
    today = now.date().isoformat()
    if data.get("auto_day") == today:
        return ""
    data["auto_day"] = today
    _write(data)
    found, unsigned = [], []
    for key, _have, source, _pkg, _best in _found():
        if not source.auto:
            continue
        # Von selbst nur signiert - von Hand geht es auch ohne (Stufe 7). Beim Katalog die Signatur des
        # Katalogs; bei Git prueft der Download die Signatur des Tags (die Quelle verlangt sie).
        try:
            signed = sources.load(source).signed and (source.require_signature or source.operator)
        except catalog.CatalogError:
            signed = False
        (found if signed else unsigned).append(key)
    if not found:
        return "nachts nur aus einem signierten Katalog - nichts eingereiht" if unsigned else "nachts: alles aktuell"
    enqueue(found)
    return f"nachts eingereiht: {', '.join(found)}"
