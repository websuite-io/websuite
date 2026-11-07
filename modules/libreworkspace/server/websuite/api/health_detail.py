"""Gesundheit im Einzelnen - die Seite „Gesundheit“ der App Server (Server 0.1.3).

``app_health.py`` sagt je App „laeuft“, „gestoert“ oder „aus“. Hier steht, was
dahinter liegt:

* ``overview()`` - je App ihre Teile (Container, systemd-Unit) mit Zustand,
  Health-Check, Neustarts und „gestartet seit“; dazu die Dienste des Systems, die
  zu keiner App gehoeren (Caddy, Docker, Samba …). Ein ``docker ps``, ein
  ``docker inspect`` und ein ``systemctl show`` fuer den ganzen Server - billig
  genug fuer einen Blick je Minute.
* ``check()`` - erst auf Knopfdruck: je Teil die Pruefungen (laeuft,
  Health-Check mit letzter Ausgabe, Exit-Code, Neustarts, Abbild, Ports, Platz
  der Volumes), die Erreichbarkeit der Adresse der App und die letzten Zeilen
  Log (Container-Log oder Journal), geschwaerzt (``redact.py``).

Gefragt wird nur nach Teilen einer bekannten App - Namen kommen aus ``docker ps``
und den Listen unten, nie aus der Anfrage. Jeder Aufruf ohne Shell und mit Frist.
"""

import datetime
import json
import os
import socket
import ssl
import subprocess
import urllib.error
import urllib.request

from . import app_health, redact, server_health

TIMEOUT = 15
LOG_TIMEOUT = 10
REACH_TIMEOUT = 5
DEFAULT_LINES = 20
MAX_LINES = 200
#: Ab so vielen Neustarts ist die Pruefung „Neustarts“ rot.
RESTARTS_WARN = 3
#: Ab diesem Fuellstand ist der Platz eines Volumes rot.
VOLUME_WARN = 95

#: Dienste des Systems, die auch ohne App zaehlen. Fehlt einer auf dem Server, faellt er heraus.
SYSTEM_UNITS = (
    "caddy", "docker", "containerd", "mariadb", "postgresql", "redis-server", "samba-ad-dc",
    "postfix", "dovecot", "cron", "ssh", "libre-workspace-portal", "libreworkspace-modulstack-ext",
)

UNIT_PROPS = "Id,LoadState,ActiveState,SubState,Result,ExecMainStatus,NRestarts,ActiveEnterTimestamp,Description"


def _run(args, timeout=TIMEOUT, merge=False):
    """stdout eines Programms - oder None, wenn es fehlt, haengt oder scheitert."""
    try:
        done = subprocess.run(
            args, capture_output=not merge, text=True, timeout=timeout, errors="replace",
            **({"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT} if merge else {}),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode != 0 and not merge:
        return None
    return done.stdout


# --------------------------------------------------------------------------- #
# Rohdaten
# --------------------------------------------------------------------------- #


def inspect_containers(names: list[str]) -> dict:
    """{name: docker inspect} in einem Aufruf."""
    if not names:
        return {}
    output = _run(["docker", "inspect", "--type", "container", *names])
    try:
        entries = json.loads(output or "[]")
    except ValueError:
        return {}
    return {str(e.get("Name") or "").lstrip("/"): e for e in entries if isinstance(e, dict)}


def show_units(units: list[str]) -> dict:
    """{unit: {Eigenschaft: Wert}} aus einem ``systemctl show``; nur Units, die es gibt."""
    if not units:
        return {}
    output = _run(["systemctl", "show", "--timestamp=unix", "-p", UNIT_PROPS, *[f"{u}.service" for u in units]])
    result = {}
    for block in (output or "").split("\n\n"):
        props = {}
        for line in block.splitlines():
            key, sep, value = line.partition("=")
            if sep:
                props[key] = value
        unit = props.get("Id", "").removesuffix(".service")
        if unit and props.get("LoadState") == "loaded":
            result[unit] = props
    return result


def _iso(value: str | None) -> str | None:
    """Docker schreibt Nanosekunden; ``0001-01-01`` heisst nie gestartet."""
    if not value or value.startswith("0001-"):
        return None
    return value[:19] + "Z" if len(value) >= 19 else None


def _unit_time(value: str | None) -> str | None:
    """``@1698400000`` (``--timestamp=unix``) als ISO-Zeit."""
    if not value or not value.startswith("@"):
        return None
    try:
        seconds = int(value[1:])
    except ValueError:
        return None
    if seconds <= 0:
        return None
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# Teile
# --------------------------------------------------------------------------- #


def container_part(ps: dict, info: dict | None) -> dict:
    state = (info or {}).get("State") or {}
    health = (state.get("Health") or {}).get("Status") or ""
    if not health:
        status = ps.get("status", "").lower()
        health = next((h for h in ("unhealthy", "healthy", "starting") if f"({h}" in status), "")
    raw = (state.get("Status") or ps.get("state") or "").lower()
    if raw == "running" and health != "unhealthy":
        part_state = "up"
    elif raw in ("running", "restarting"):
        part_state = "trouble"
    else:
        part_state = "down"
    return {
        "name": ps["name"],
        "kind": "container",
        "state": part_state,
        "raw_state": raw,
        "status": redact.text(ps.get("status", "")),
        "health": health or "none",
        "restarts": _int((info or {}).get("RestartCount")),
        "started_at": _iso(state.get("StartedAt")) if raw == "running" else None,
        "image": str(((info or {}).get("Config") or {}).get("Image") or ""),
    }


def unit_part(unit: str, props: dict) -> dict:
    active = props.get("ActiveState", "")
    if active == "active":
        part_state = "up"
    elif active in ("activating", "reloading", "deactivating"):
        part_state = "trouble"
    else:
        part_state = "down"
    return {
        "name": unit,
        "kind": "unit",
        "state": part_state,
        "raw_state": active,
        "status": props.get("SubState", ""),
        "health": "none",
        "restarts": _int(props.get("NRestarts")),
        "started_at": _unit_time(props.get("ActiveEnterTimestamp")) if active == "active" else None,
        "image": "",
    }


def _collect(apps: list, compose_dirs: dict):
    """(Teile je App, Rohdaten je Teil, Dienste des Systems)."""
    installed = [a for a in apps if a.get("installed")]
    containers = app_health.docker_containers() or []
    matched: dict[str, list[dict]] = {}
    for app in installed:
        if app["id"] in app_health.SYSTEMD_UNITS:
            continue
        compose_dir = compose_dirs.get(app["id"])
        names = app_health.NAMED_CONTAINERS.get(app["id"], [])
        matched[app["id"]] = [
            c for c in containers
            if (compose_dir and app_health._same_dir(c["working_dir"], compose_dir)) or c["name"] in names
        ]
    inspected = inspect_containers(sorted({c["name"] for found in matched.values() for c in found}))
    app_units = sorted({u for a in installed for u in app_health.SYSTEMD_UNITS.get(a["id"], [])})
    units = show_units(sorted(set(app_units) | set(SYSTEM_UNITS)))

    parts: dict[str, list[dict]] = {}
    raw: dict[tuple, dict] = {}
    for app in installed:
        app_id = app["id"]
        found = []
        if app_id in app_health.SYSTEMD_UNITS:
            for unit in app_health.SYSTEMD_UNITS[app_id]:
                if unit in units:
                    found.append(unit_part(unit, units[unit]))
                    raw[(app_id, unit)] = {"kind": "unit", "props": units[unit]}
        for container in matched.get(app_id, []):
            info = inspected.get(container["name"])
            found.append(container_part(container, info))
            raw[(app_id, container["name"])] = {"kind": "container", "info": info or {}}
        parts[app_id] = found

    system = [unit_part(u, units[u]) for u in SYSTEM_UNITS if u in units and u not in app_units]
    return installed, parts, raw, system


def overview(apps: list, compose_dirs: dict, urls: dict) -> dict:
    """Apps mit ihren Teilen, Dienste ohne App, Werte des Servers."""
    installed, parts, _raw, system = _collect(apps, compose_dirs)
    out = []
    for app in installed:
        app_parts = parts.get(app["id"], [])
        last = app.get("last_task") or {}
        out.append({
            "id": app["id"],
            "name": app.get("name") or app["id"],
            "health": app_health.combine([p["state"] for p in app_parts], last.get("success") is False),
            "url": urls.get(app["id"], ""),
            "parts": app_parts,
        })
    return {
        "checked_at": _now(),
        "apps": sorted(out, key=lambda a: a["name"].lower()),
        "system": system,
        "server": server_health.values(),
    }


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- #
# Pruefung einer App
# --------------------------------------------------------------------------- #


def _check(check_id: str, ok, value="", detail="") -> dict:
    """Eine Pruefung: ``ok`` True/False, None heisst nur zur Auskunft."""
    return {"id": check_id, "ok": ok, "value": str(value), "detail": redact.text(str(detail or ""))[:2000]}


def _ports(info: dict) -> list[str]:
    out = []
    for inner, bindings in sorted(((info.get("NetworkSettings") or {}).get("Ports") or {}).items()):
        for bind in bindings or []:
            host = bind.get("HostPort")
            if host:
                out.append(f"{bind.get('HostIp') or '0.0.0.0'}:{host} → {inner}")
        if not bindings:
            out.append(inner)
    return out


def _image_created(info: dict) -> str | None:
    image_id = str(info.get("Image") or "")
    if not image_id.startswith("sha256:"):
        return None
    output = _run(["docker", "image", "inspect", "--format", "{{.Created}}", image_id])
    return _iso((output or "").strip())


def container_checks(name: str, info: dict) -> list[dict]:
    state = info.get("State") or {}
    status = (state.get("Status") or "").lower()
    checks = [_check("running", status == "running", status or "unknown",
                     state.get("Error") or "")]
    health = state.get("Health") or {}
    if health:
        log = (health.get("Log") or [])[-1:] or [{}]
        checks.append(_check("health", health.get("Status") == "healthy", health.get("Status") or "",
                             (log[0].get("Output") or "").strip()))
    exit_code = _int(state.get("ExitCode"))
    checks.append(_check("exit_code", status == "running" or exit_code == 0,
                         "" if exit_code is None else exit_code))
    restarts = _int(info.get("RestartCount")) or 0
    checks.append(_check("restarts", restarts < RESTARTS_WARN and status != "restarting", restarts))
    image = str((info.get("Config") or {}).get("Image") or "")
    checks.append(_check("image", None, image, _image_created(info) or ""))
    ports = _ports(info)
    checks.append(_check("ports", None, ", ".join(ports) if ports else "–"))
    for mount in (info.get("Mounts") or [])[:10]:
        source = mount.get("Source") or ""
        if not source or not os.path.isabs(source):
            continue
        stats = server_health.disk(source)
        if stats is None:
            continue
        # Wert: belegt in Prozent und frei in MiB - die Oberflaeche formuliert, die Erweiterung nicht.
        checks.append(_check("volume", stats["percent"] < VOLUME_WARN,
                             f"{stats['percent']} % · {stats['free_bytes'] // (1024 * 1024)} MiB",
                             mount.get("Destination") or source))
    return checks


def unit_checks(props: dict) -> list[dict]:
    active = props.get("ActiveState", "")
    restarts = _int(props.get("NRestarts")) or 0
    exit_status = _int(props.get("ExecMainStatus"))
    return [
        _check("running", active == "active", f"{active} ({props.get('SubState', '')})"),
        _check("result", props.get("Result", "success") == "success", props.get("Result", "")),
        _check("exit_code", exit_status in (None, 0) or active == "active", "" if exit_status is None else exit_status),
        _check("restarts", restarts < RESTARTS_WARN, restarts),
    ]


def logs(kind: str, name: str, count: int) -> tuple[list[str], bool]:
    """(letzte Zeilen, gelesen?) - Container-Log oder Journal, geschwaerzt."""
    if kind == "container":
        output = _run(["docker", "logs", "--tail", str(count), "--timestamps", name], timeout=LOG_TIMEOUT, merge=True)
    else:
        output = _run(["journalctl", "-u", f"{name}.service", "-n", str(count), "--no-pager", "-o", "short-iso"],
                      timeout=LOG_TIMEOUT)
    if output is None:
        return [], False
    found = [line[:2000] for line in output.splitlines()][-count:]
    return redact.lines(found), True


def reachable(url: str) -> dict:
    """Antwortet die Adresse der App? Mit Pruefung des Zertifikats - nie ohne."""
    if not url:
        return _check("reachable", None, "–")
    request = urllib.request.Request(url, method="GET", headers={"User-Agent": "websuite-health"})
    try:
        with urllib.request.urlopen(request, timeout=REACH_TIMEOUT, context=ssl.create_default_context()) as response:
            code = response.status
    except urllib.error.HTTPError as exc:
        code = exc.code
    except urllib.error.URLError as exc:
        reason = exc.reason
        if isinstance(reason, ssl.SSLError):
            return _check("reachable", False, url, "certificate")
        if isinstance(reason, (socket.timeout, TimeoutError)):
            return _check("reachable", False, url, "timeout")
        if isinstance(reason, socket.gaierror):
            return _check("reachable", False, url, "dns")
        if isinstance(reason, ConnectionRefusedError):
            return _check("reachable", False, url, "refused")
        return _check("reachable", False, url, "unreachable")
    except (TimeoutError, socket.timeout):
        return _check("reachable", False, url, "timeout")
    except (OSError, ValueError):
        return _check("reachable", False, url, "unreachable")
    return _check("reachable", code < 500, url, f"HTTP {code}")


def clamp_lines(value) -> int:
    count = _int(value)
    if count is None:
        return DEFAULT_LINES
    return max(1, min(MAX_LINES, count))


def check(app_id: str, apps: list, compose_dirs: dict, urls: dict, lines: int = DEFAULT_LINES) -> dict | None:
    """Alle Pruefungen einer installierten App - None, wenn es sie nicht gibt."""
    installed, parts, raw, _system = _collect(apps, compose_dirs)
    app = next((a for a in installed if a["id"] == app_id), None)
    if app is None:
        return None
    lines = clamp_lines(lines)
    out_parts = []
    for part in parts.get(app_id, []):
        data = raw.get((app_id, part["name"])) or {}
        if data.get("kind") == "container":
            checks = container_checks(part["name"], data.get("info") or {})
        else:
            checks = unit_checks(data.get("props") or {})
        log_lines, log_ok = logs(part["kind"], part["name"], lines)
        out_parts.append({**part, "checks": checks, "logs": log_lines, "logs_read": log_ok})
    app_parts = parts.get(app_id, [])
    last = app.get("last_task") or {}
    url = urls.get(app_id, "")
    return {
        "checked_at": _now(),
        "lines": lines,
        "app": {
            "id": app_id,
            "name": app.get("name") or app_id,
            "health": app_health.combine([p["state"] for p in app_parts], last.get("success") is False),
            "url": url,
        },
        "checks": [reachable(url)],
        "parts": out_parts,
        "server": server_health.values(),
    }
