"""Is an installed app actually running?

"Installed" only means /root/<id> exists. This module answers the next
question for every installed app at once, cheaply enough to poll:

  * Docker apps -- one `docker ps -a` for the whole server. A compose
    container carries the label com.docker.compose.project.working_dir, the
    directory its compose file lives in; that is matched against the app's
    compose directory. collabora and onlyoffice are started with a plain
    `docker run --name <id>` and are matched by container name.
  * Native modules -- `systemctl is-active` for the units they consist of.
  * Anything else (xfce, an app without containers) is "unknown".

Every container or unit is one part: "up", "trouble" (unhealthy, restarting)
or "down". All up is running, all down is stopped -- or failed when the last
action on the app failed -- and anything in between is degraded.
"""

import glob
import json
import os
import subprocess

from . import app_roots

TIMEOUT = 15

RUNNING = "running"
DEGRADED = "degraded"
STOPPED = "stopped"
FAILED = "failed"
UNKNOWN = "unknown"

COMPOSE_DIR_LABEL = "com.docker.compose.project.working_dir"

# Started by upstream with `docker run --name <id>`, no compose file.
NAMED_CONTAINERS = {"collabora": ["collabora"], "onlyoffice": ["onlyoffice"]}

# Native modules and the units that make them up.
SYSTEMD_UNITS = {
    "nextcloud": ["mariadb", "caddy"],
    "mail": ["postfix", "dovecot"],
    "samba_dc": ["samba-ad-dc"],
}


def _run(args):
    """stdout of a command, or None if it is missing, hangs or fails."""
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=TIMEOUT)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout


def _labels(raw) -> dict:
    """`docker ps --format json` gives labels as one "k=v,k=v" string."""
    if isinstance(raw, dict):
        return raw
    labels = {}
    for pair in (raw or "").split(","):
        key, sep, value = pair.partition("=")
        if sep:
            labels[key.strip()] = value.strip()
    return labels


def docker_containers():
    """Every container on the server, running or not. None if Docker is unavailable."""
    output = _run(["docker", "ps", "-a", "--no-trunc", "--format", "{{json .}}"])
    if output is None:
        return None
    containers = []
    for line in output.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        labels = _labels(entry.get("Labels"))
        containers.append(
            {
                "name": entry.get("Names", ""),
                "state": (entry.get("State") or "").lower(),
                "status": entry.get("Status", ""),
                "working_dir": labels.get(COMPOSE_DIR_LABEL, ""),
            }
        )
    return containers


def container_part(container: dict) -> str:
    state = container["state"]
    status = container["status"].lower()
    if state == "running" and "unhealthy" not in status:
        return "up"
    if state in ("running", "restarting"):
        return "trouble"
    return "down"


def unit_states(units) -> dict:
    """{unit: 'active' | 'inactive' | 'failed' | ...} in one systemctl call."""
    if not units:
        return {}
    output = _run(["systemctl", "is-active", *units])
    if output is None:
        return {}
    states = output.split()
    return dict(zip(units, states)) if len(states) == len(units) else {}


def combine(parts: list, last_failed: bool) -> str:
    if not parts:
        return UNKNOWN
    if all(part == "up" for part in parts):
        return RUNNING
    if all(part == "down" for part in parts):
        return FAILED if last_failed else STOPPED
    return DEGRADED


def _same_dir(a: str, b: str) -> bool:
    if not a or not b:
        return False
    return os.path.realpath(a) == os.path.realpath(b)


def evaluate(apps: list, compose_dirs: dict) -> dict:
    """{app_id: {health, detail}} for the installed apps.

    `compose_dirs` maps an app id to the directory of its compose file.
    """
    installed = [app for app in apps if app.get("installed")]
    containers = docker_containers()
    wanted_units = sorted(
        {unit for app in installed for unit in SYSTEMD_UNITS.get(app["id"], [])}
    )
    units = unit_states(wanted_units)

    result = {}
    for app in installed:
        app_id = app["id"]
        last = app.get("last_task") or {}
        last_failed = last.get("success") is False
        parts, detail = [], []

        if app_id in SYSTEMD_UNITS:
            for unit in SYSTEMD_UNITS[app_id]:
                state = units.get(unit)
                if state is None:
                    continue
                parts.append("up" if state == "active" else "down")
                detail.append({"name": unit, "kind": "service", "state": state})
        elif containers is not None:
            compose_dir = compose_dirs.get(app_id)
            names = NAMED_CONTAINERS.get(app_id, [])
            for container in containers:
                if (compose_dir and _same_dir(container["working_dir"], compose_dir)) or (
                    container["name"] in names
                ):
                    parts.append(container_part(container))
                    detail.append(
                        {
                            "name": container["name"],
                            "kind": "container",
                            "state": container["state"],
                            "status": container["status"],
                        }
                    )

        result[app_id] = {"health": combine(parts, last_failed), "detail": detail}
    return result


# --------------------------------------------------------------------------- #
# Which app a dashboard tile belongs to
# --------------------------------------------------------------------------- #


def host_to_app(domain: str, read_conf) -> dict:
    """{host: app_id} from each module's subdomain labels ("cloud" -> cloud.<domain>).

    Read from the conf files directly rather than the full app list: the tile
    grid is fetched on every page load, also by anonymous visitors.
    """
    if not domain:
        return {}
    hosts = {}
    for folder in sorted(glob.glob(os.path.join(app_roots.MODULES_DIR, "*"))):
        app_id = os.path.basename(folder)
        if not os.path.isdir(folder):
            continue
        for label in (read_conf(app_id).get("url") or "").split(","):
            label = label.strip()
            if label:
                hosts.setdefault(f"{label}.{domain}".lower(), app_id)
    return hosts
