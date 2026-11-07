"""Verlaeufe aus PCP (Performance Co-Pilot) fuer die Seite „Gesundheit“ (Server 0.1.5).

PCP sammelt die Messdaten, die auch Cockpit fuer seine Verlaeufe zeigt (Paket ``cockpit-pcp``:
``pmcd`` misst, ``pmlogger`` schreibt Archive). Zwei Wege, beide nur lesend:

1. **pmproxy REST** (``127.0.0.1:44322``): ``/series/query`` liefert Zeitreihen ueber Tage - aber nur,
   wenn pmproxy einen Schluessel-Wert-Server (Valkey/Redis) hat. ``/series/ping`` sagt, ob es geht.
   ``/pmapi/fetch`` kennt nur den Augenblick und reicht fuer Verlaeufe nicht.
2. **Archive von pmlogger** mit ``pmrep`` (ohne Shell, mit Frist) - so liest auch Cockpit. Der
   Normalfall nach ``websuite-host cockpit``.

Beide liefern Rohwerte; Zaehler (CPU-Zeit, Bytes) werden hier zu Raten. Ohne PCP: ``source: None``,
die Seite zeigt dann die eigene Messung wie bisher.
"""

import csv
import datetime
import io
import json
import os
import shutil
import subprocess
import urllib.parse
import urllib.request

PMPROXY = "http://127.0.0.1:44322"
ARCHIVES = "/var/log/pcp/pmlogger"
TIMEOUT = 25
MAX_OUTPUT = 8 * 1024 * 1024

#: Zeitraum -> (Stunden, Schritt in Sekunden): hoechstens ~170 Punkte.
RANGES = {"1h": (1, 60), "24h": (24, 600), "7d": (168, 3600)}

LOAD = "kernel.all.load"
CPU_IDLE = "kernel.all.cpu.idle"
NCPU = "hinv.ncpu"
MEM_AVAILABLE = "mem.util.available"
MEM_TOTAL = "mem.physmem"
DISK_READ = "disk.all.read_bytes"
DISK_WRITE = "disk.all.write_bytes"
NET_IN = "network.all.in.bytes"
NET_OUT = "network.all.out.bytes"
METRICS = (LOAD, CPU_IDLE, NCPU, MEM_AVAILABLE, MEM_TOTAL, DISK_READ, DISK_WRITE, NET_IN, NET_OUT)
COUNTERS = (CPU_IDLE, DISK_READ, DISK_WRITE, NET_IN, NET_OUT)


def clamp_range(value) -> str:
    return value if value in RANGES else "24h"


def _seconds(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    # Je nach Version schreibt pmproxy Sekunden oder Millisekunden.
    return number / 1000 if number > 1e11 else number


def _number(value) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if number == number and abs(number) != float("inf") else None


# --------------------------------------------------------------------------- #
# Weg 1: pmproxy
# --------------------------------------------------------------------------- #


def _get(path: str, **params):
    url = f"{PMPROXY}{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    request = urllib.request.Request(url, headers={"Accept": "application/json"})
    # Nur 127.0.0.1 - kein Proxy aus der Umgebung.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=TIMEOUT) as response:
        return json.loads(response.read(MAX_OUTPUT + 1)[:MAX_OUTPUT])


def from_pmproxy(hours: int, step: int) -> dict[str, list[tuple[float, float]]] | None:
    """{Metrik: [(Zeit, Wert)]} oder None, wenn pmproxy ohne Zeitreihen ist."""
    try:
        ping = _get("/series/ping")
        if not (isinstance(ping, dict) and ping.get("success")):
            return None
    except (OSError, ValueError):
        return None
    out: dict[str, list[tuple[float, float]]] = {}
    for metric in METRICS:
        expr = f"{metric}[start:-{hours}h,interval:{step}s]"
        try:
            rows = _get("/series/query", expr=expr)
        except (OSError, ValueError):
            continue
        if not isinstance(rows, list):
            continue
        wanted = None
        if metric == LOAD:
            wanted = _load_instance(rows)
        for row in rows:
            if not isinstance(row, dict):
                continue
            if wanted is not None and row.get("instance") != wanted:
                continue
            moment, value = _seconds(row.get("timestamp")), _number(row.get("value"))
            if moment is not None and value is not None:
                out.setdefault(metric, []).append((moment, value))
    return out or None


def _load_instance(rows) -> str | None:
    """Die Kennung der Instanz „1 minute“ von kernel.all.load (``/series/instances``)."""
    series = sorted({str(r.get("series")) for r in rows if isinstance(r, dict) and r.get("series")})
    if not series:
        return None
    try:
        names = _get("/series/instances", series=",".join(series[:8]))
    except (OSError, ValueError):
        return None
    for entry in names if isinstance(names, list) else []:
        if isinstance(entry, dict) and str(entry.get("name", "")).strip().startswith("1 minute"):
            return entry.get("instance")
    return None


# --------------------------------------------------------------------------- #
# Weg 2: Archive von pmlogger mit pmrep
# --------------------------------------------------------------------------- #


def archive_dir() -> str | None:
    """Der Ordner mit den juengsten Archiven unter ``/var/log/pcp/pmlogger/<rechner>/``."""
    best, newest = None, 0.0
    try:
        entries = list(os.scandir(ARCHIVES))
    except OSError:
        return None
    for entry in entries:
        if not entry.is_dir(follow_symlinks=False):
            continue
        try:
            stamp = max((f.stat().st_mtime for f in os.scandir(entry.path) if f.name.endswith(".meta")), default=0)
        except OSError:
            continue
        if stamp > newest:
            best, newest = entry.path, stamp
    return best


def from_pmrep(hours: int, step: int) -> dict[str, list[tuple[float, float]]] | None:
    folder = archive_dir()
    if not folder or not shutil.which("pmrep"):
        return None
    args = ["pmrep", "-a", folder, "-S", f"-{hours}hours", "-t", f"{step}s", "-o", "csv", "-r", "-p",
            "-Z", "UTC", "-f", "%Y-%m-%dT%H:%M:%S", "--ignore-unknown", *METRICS]
    try:
        done = subprocess.run(args, capture_output=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0:
        return None
    return parse_pmrep_csv((done.stdout or b"")[:MAX_OUTPUT].decode("utf-8", errors="replace"))


def _column(header: str) -> tuple[str, str] | None:
    """``kernel.all.load-1 minute`` / ``kernel.all.load[1 minute]`` -> (Metrik, Instanz)."""
    name = header.strip().strip('"')
    for metric in METRICS:
        if name == metric:
            return metric, ""
        if name.startswith(metric) and name[len(metric)] in "-[":
            return metric, name[len(metric) + 1:].rstrip("]").strip()
    return None


def parse_pmrep_csv(text: str) -> dict[str, list[tuple[float, float]]] | None:
    reader = csv.reader(io.StringIO(text))
    header = next(reader, None)
    if not header or len(header) < 2:
        return None
    columns = []
    for index, name in enumerate(header[1:], start=1):
        found = _column(name)
        if found and (found[0] != LOAD or found[1].startswith("1 minute")):
            columns.append((index, found[0]))
    out: dict[str, list[tuple[float, float]]] = {}
    for row in reader:
        if not row:
            continue
        try:
            moment = datetime.datetime.strptime(row[0].strip(), "%Y-%m-%dT%H:%M:%S").replace(
                tzinfo=datetime.timezone.utc).timestamp()
        except ValueError:
            continue
        for index, metric in columns:
            value = _number(row[index]) if index < len(row) else None
            if value is not None:
                out.setdefault(metric, []).append((moment, value))
    return out or None


# --------------------------------------------------------------------------- #
# Rohwerte -> Punkte
# --------------------------------------------------------------------------- #


def _buckets(samples: list[tuple[float, float]], step: int) -> dict[int, float]:
    """Letzter Wert je Schritt - fuer Zaehler und Mittelwerte gleichermassen gut genug."""
    out: dict[int, float] = {}
    for moment, value in sorted(samples):
        out[int(moment // step * step)] = value
    return out


def points(raw: dict[str, list[tuple[float, float]]], step: int) -> list[dict]:
    series = {metric: _buckets(raw.get(metric) or [], step) for metric in METRICS}
    ncpu = next(iter(series[NCPU].values()), None) or os.cpu_count() or 1
    times = sorted(set().union(*(series[m].keys() for m in METRICS if m != NCPU)))
    result = []
    previous: int | None = None
    for moment in times[-400:]:
        point = {"t": datetime.datetime.fromtimestamp(moment, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        point["load"] = _round(series[LOAD].get(moment))
        total, available = series[MEM_TOTAL].get(moment), series[MEM_AVAILABLE].get(moment)
        if total is None and series[MEM_TOTAL]:
            total = next(iter(series[MEM_TOTAL].values()))
        point["mem"] = _round((total - available) / total * 100) if total and available is not None else None
        rates = {}
        for metric in COUNTERS:
            now, before = series[metric].get(moment), series[metric].get(previous) if previous is not None else None
            if now is None or before is None or now < before:
                rates[metric] = None
            else:
                rates[metric] = (now - before) / (moment - previous)
        idle = rates[CPU_IDLE]
        # Leerlauf in ms je Sekunde ueber alle Kerne -> belegt in Prozent.
        point["cpu"] = _round(max(0.0, min(100.0, 100 - idle / (10 * ncpu)))) if idle is not None else None
        point["disk_read"] = _round(rates[DISK_READ] * 1024) if rates[DISK_READ] is not None else None
        point["disk_write"] = _round(rates[DISK_WRITE] * 1024) if rates[DISK_WRITE] is not None else None
        point["net_in"] = _round(rates[NET_IN]) if rates[NET_IN] is not None else None
        point["net_out"] = _round(rates[NET_OUT]) if rates[NET_OUT] is not None else None
        result.append(point)
        previous = moment
    # Der erste Punkt hat keine Raten - nur behalten, wenn er sonst etwas sagt.
    return result


def _round(value):
    return round(value, 2) if isinstance(value, (int, float)) else None


def history(range_name: str) -> dict:
    name = clamp_range(range_name)
    hours, step = RANGES[name]
    source, raw = "pmproxy", from_pmproxy(hours, step)
    if raw is None:
        source, raw = "pmlogger", from_pmrep(hours, step)
    if raw is None:
        return {"source": None, "range": name, "step": step, "points": []}
    return {"source": source, "range": name, "step": step, "points": points(raw, step)}
