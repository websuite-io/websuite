"""Weitergabe der Protokolle an einen anderen Server (Server 0.1.5, Stufe 4) - nur lesend.

Eingerichtet mit ``websuite-host protokoll --weiterleiten`` (rsyslog mit TLS, Disk-Queue). Hier wird
nur der Zustand gelesen, ohne rsyslog zu fragen oder etwas zu aendern:

* ``/etc/websuite-weiterleiten.conf`` - Ziel, Puffergrenze, Ort der Zaehler (von ``websuite-host``);
* die Zaehler von rsyslog (``impstats``, je Minute eine Zeile je Objekt im JSON-Format): wie viel
  die Aktion ``websuite_fern`` uebergeben hat, ob sie gerade ausgesetzt ist, wie voll die
  Warteschlange ist und ob etwas verworfen wurde;
* die Dateien der Disk-Queue (``/var/spool/rsyslog/websuite_fern.*``) - was auf der Platte wartet;
* ``systemctl is-active rsyslog``.

Daraus: wann zuletzt etwas uebergeben wurde (der Zaehler ``processed`` stieg) und seit wann es
wartet. Ob das „haengt“, entscheidet das Modul mit seiner Schwelle.
"""

import datetime
import json
import os
import re
import shutil
import subprocess
import time

CONF = "/etc/websuite-weiterleiten.conf"
ACTION = "websuite_fern"
#: So viel vom Ende der Zaehlerdatei wird gelesen - einige Stunden bei einer Zeile je Minute.
MAX_TAIL = 512 * 1024
#: Datensaetze derselben Ausgabe liegen hoechstens so viele Sekunden auseinander.
SNAPSHOT_GAP = 5

_KEY = re.compile(r"^([A-Z_]{1,32})=(.*)$")
_TARGET = re.compile(r"^(?:\[[0-9A-Fa-f:.]{2,45}\]|[A-Za-z0-9.-]{1,253}):\d{1,5}$")
_SAFE_PATH = re.compile(r"^/[A-Za-z0-9._/-]{1,200}$")
_QUEUE_NAME = re.compile(r"^[A-Za-z0-9_]{1,64}$")


def _unquote(value: str) -> str:
    """``printf %q`` setzt Backslashes oder ``'…'`` - erlaubt sind hier nur harmlose Zeichen."""
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        value = value[1:-1]
    return value.replace("\\", "")


def read_conf(path: str | None = None) -> dict | None:
    """Die Einstellung von ``websuite-host`` - ``None``, wenn nicht eingerichtet. Werte geprueft."""
    try:
        with open(path or CONF, encoding="utf-8") as handle:
            lines = handle.read(16 * 1024).splitlines()
    except OSError:
        return None
    raw = {}
    for line in lines:
        found = _KEY.match(line.strip())
        if found:
            raw[found.group(1)] = _unquote(found.group(2))
    target = raw.get("ZIEL", "")
    if not _TARGET.match(target):
        return None
    conf = {"target": target, "peer": raw.get("PARTNER", "")[:300]}
    try:
        conf["max_disk_bytes"] = max(0, min(int(raw.get("PUFFER_MB", "0")), 1_000_000)) * 1024 * 1024
    except ValueError:
        conf["max_disk_bytes"] = 0
    try:
        conf["interval"] = max(10, min(int(raw.get("INTERVALL", "60")), 3600))
    except ValueError:
        conf["interval"] = 60
    stats = raw.get("ZAEHLER", "")
    conf["stats"] = stats if _SAFE_PATH.match(stats) and ".." not in stats else ""
    spool = raw.get("PUFFER_ORDNER", "/var/spool/rsyslog")
    conf["spool"] = spool if _SAFE_PATH.match(spool) and ".." not in spool else ""
    queue = raw.get("WARTESCHLANGE", ACTION)
    conf["queue"] = queue if _QUEUE_NAME.match(queue) else ACTION
    return conf


def _tail(path: str) -> tuple[str, float | None]:
    """(Ende der Datei als Text, Aenderungszeit) - ohne Symlinks zu folgen."""
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    except OSError:
        return "", None
    try:
        info = os.fstat(fd)
        size = info.st_size
        os.lseek(fd, max(0, size - MAX_TAIL), os.SEEK_SET)
        data = b""
        while len(data) < MAX_TAIL:
            chunk = os.read(fd, MAX_TAIL - len(data))
            if not chunk:
                break
            data += chunk
    finally:
        os.close(fd)
    text = data.decode("utf-8", errors="replace")
    if size > MAX_TAIL:
        text = text.split("\n", 1)[-1]
    return text, info.st_mtime


def _stamp(prefix: str) -> float | None:
    """impstats schreibt ``Thu Oct 30 10:00:00 2026:`` (Ortszeit) vor jede Zeile."""
    prefix = prefix.strip().rstrip(":").strip()
    for fmt in ("%a %b %d %H:%M:%S %Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            return time.mktime(time.strptime(" ".join(prefix.split()), fmt))
        except (ValueError, OverflowError):
            continue
    try:
        moment = datetime.datetime.fromisoformat(prefix.replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment.timestamp()


def _number(record: dict, key: str) -> int:
    value = record.get(key)
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def parse_stats(text: str, name: str = ACTION, mtime: float | None = None, interval: int = 60) -> list[dict]:
    """
    Die Ausgaben von impstats fuer die Aktion ``name`` - je Ausgabe ``{time, processed, failed,
    suspended, resumed, queue, discarded}``, aelteste zuerst. Zeilen ohne Zeit bekommen eine aus
    der Aenderungszeit der Datei und dem Abstand der Ausgaben.
    """
    records = []
    for line in text.splitlines():
        start = line.find("{")
        if start < 0:
            continue
        try:
            record = json.loads(line[start:])
        except ValueError:
            continue
        if not isinstance(record, dict):
            continue
        label = record.get("name")
        if label not in (name, f"{name} queue", f"{name} queue[DA]"):
            continue
        records.append((_stamp(line[:start]), label, record))
    snapshots: list[dict] = []
    for moment, label, record in records:
        current = snapshots[-1] if snapshots else None
        if current is None or label in current["_seen"] or (
                moment is not None and current["time"] is not None and moment - current["time"] > SNAPSHOT_GAP):
            current = {"time": moment, "processed": None, "failed": 0, "suspended": False, "queue": 0,
                       "discarded": 0, "_seen": set()}
            snapshots.append(current)
        current["_seen"].add(label)
        if current["time"] is None:
            current["time"] = moment
        if label == name:
            current["processed"] = _number(record, "processed")
            current["failed"] = _number(record, "failed")
            current["suspended"] = _number(record, "suspended") > _number(record, "resumed")
        else:
            current["queue"] += _number(record, "size")
            current["discarded"] += _number(record, "discarded.full") + _number(record, "discarded.nf")
    snapshots = [s for s in snapshots if s["processed"] is not None]
    # Ohne Zeit: rueckwaerts von der Aenderungszeit der Datei.
    if snapshots and mtime is not None:
        for index, snapshot in enumerate(snapshots):
            if snapshot["time"] is None:
                snapshot["time"] = mtime - (len(snapshots) - 1 - index) * interval
    for snapshot in snapshots:
        snapshot.pop("_seen", None)
    return [s for s in snapshots if s["time"] is not None]


def _iso(seconds: float | None) -> str | None:
    if seconds is None:
        return None
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def summarize(snapshots: list[dict]) -> dict:
    """Letzter Stand, letzte Uebergabe (``processed`` stieg) und ob zuletzt etwas verworfen wurde."""
    if not snapshots:
        return {"stats_at": None, "window_start": None, "last_success": None, "queue": None,
                "processed": None, "failed": None, "suspended": None, "discarded": None, "dropped_recently": False}
    last = snapshots[-1]
    success = None
    for before, after in zip(snapshots, snapshots[1:]):
        if after["processed"] > before["processed"]:
            success = after["time"]
        elif after["processed"] < before["processed"]:  # rsyslog neu gestartet - Zaehler bei 0
            if after["processed"] > 0:
                success = after["time"]
    return {
        "stats_at": _iso(last["time"]),
        "window_start": _iso(snapshots[0]["time"]),
        "last_success": _iso(success),
        "queue": last["queue"],
        "processed": last["processed"],
        "failed": last["failed"],
        "suspended": last["suspended"],
        "discarded": last["discarded"],
        "dropped_recently": last["discarded"] > snapshots[0]["discarded"],
    }


def disk_queue_bytes(spool: str, queue: str) -> int | None:
    """Was auf der Platte wartet: die Dateien ``<queue>.<nummer>`` im Ordner (ohne ``.qi``)."""
    if not spool:
        return None
    try:
        entries = list(os.scandir(spool))
    except OSError:
        return None
    total = 0
    pattern = re.compile(rf"^{re.escape(queue)}\.\d{{1,10}}$")
    for entry in entries:
        if pattern.match(entry.name) and entry.is_file(follow_symlinks=False):
            try:
                total += entry.stat(follow_symlinks=False).st_size
            except OSError:
                continue
    return total


def rsyslog_active() -> bool | None:
    if not shutil.which("systemctl"):
        return None
    try:
        done = subprocess.run(["systemctl", "is-active", "rsyslog"], capture_output=True, timeout=10, check=False,
                              env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LC_ALL": "C"})
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.decode("utf-8", errors="replace").strip() == "active"


def status() -> dict:
    conf = read_conf()
    if conf is None:
        return {"configured": False}
    text, mtime = _tail(conf["stats"]) if conf["stats"] else ("", None)
    summary = summarize(parse_stats(text, conf["queue"], mtime, conf["interval"]))
    return {
        "configured": True,
        "target": conf["target"],
        "peer": conf["peer"],
        "interval": conf["interval"],
        "active": rsyslog_active(),
        "stats_available": bool(text),
        "disk_bytes": disk_queue_bytes(conf["spool"], conf["queue"]),
        "max_disk_bytes": conf["max_disk_bytes"] or None,
        "checked_at": _iso(time.time()),
        **summary,
    }
