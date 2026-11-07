"""What the app's containers are doing right now.

Read-only on purpose. Starting and stopping is not offered as its own HTTP
channel: a module that wants that declares it as an action in its manifest,
where it goes through the same whitelist as everything else. What is left here
is looking -- the compose file is shown by the file browser, this adds the
running state, the log, and which version each container runs on which runtime
(`container_versions.py`, from `docker inspect` -- nothing runs inside).

docker is invoked with an argument list, never a shell string, and only with
paths the containment check has already resolved.
"""

import json
import os
import subprocess

from django.utils.translation import gettext as _
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import app_manifest, app_roots, container_versions
from .errors import error_response
from .views_app_files import require_admin
from .views_apps import _compose

# docker compose reaches out to the daemon; a hung daemon must not hold the
# worker for longer than the browser is willing to wait.
TIMEOUT = 15
MAX_TAIL = 500
SERVICE_NAME_MAX = 120


# Docker's own usage text is hundreds of words long; printing it into the panel
# tells the admin nothing they can act on.
MAX_ERROR_CHARS = 400


def _run(args: list) -> tuple:
    try:
        done = subprocess.run(args, capture_output=True, text=True, timeout=TIMEOUT)
    except FileNotFoundError:
        return None, "Docker ist auf diesem Server nicht installiert."
    except subprocess.TimeoutExpired:
        return None, "Docker hat nicht innerhalb von %d Sekunden geantwortet." % TIMEOUT
    except OSError as error:
        return None, str(error)

    if done.returncode != 0:
        message = (done.stderr or done.stdout or "").strip()
        return None, message[:MAX_ERROR_CHARS] + ("…" if len(message) > MAX_ERROR_CHARS else "")
    return done.stdout, None


def _compose_available() -> str | None:
    """None if `docker compose` works here, otherwise why it does not.

    Asked separately because a docker CLI without the compose plugin answers a
    compose call with its full usage text -- several hundred words that say
    nothing about the app.
    """
    try:
        done = subprocess.run(
            ["docker", "compose", "version"], capture_output=True, text=True, timeout=TIMEOUT
        )
    except FileNotFoundError:
        return "Docker ist auf diesem Server nicht installiert."
    except subprocess.TimeoutExpired:
        return "Docker hat nicht innerhalb von %d Sekunden geantwortet." % TIMEOUT
    except OSError as error:
        return str(error)

    if done.returncode != 0:
        return "Docker Compose ist auf diesem Server nicht verfügbar."
    return None


def _parse_ps(output: str) -> list:
    """docker compose ps --format json: an array on newer versions, one object
    per line on older ones. Both shapes occur in the field."""
    text = (output or "").strip()
    if not text:
        return []

    try:
        data = json.loads(text)
        rows = data if isinstance(data, list) else [data]
    except ValueError:
        rows = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue

    services = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        services.append(
            {
                "name": row.get("Service") or row.get("Name") or "",
                "container": row.get("Name") or "",
                "image": row.get("Image") or "",
                "state": (row.get("State") or "").lower(),
                "status": row.get("Status") or "",
                "ports": row.get("Publishers") and _ports(row["Publishers"]) or row.get("Ports") or "",
            }
        )
    return services


def _ports(publishers) -> str:
    if not isinstance(publishers, list):
        return ""
    parts = []
    for entry in publishers:
        if not isinstance(entry, dict):
            continue
        published, target = entry.get("PublishedPort"), entry.get("TargetPort")
        if published:
            parts.append(f"{published}->{target}/{entry.get('Protocol', 'tcp')}")
    return ", ".join(parts)


def _compose_file(app_id: str):
    manifest, _error = app_manifest.load(app_id)
    ref = _compose(app_id, manifest)
    if ref is None:
        return None, None
    root_path = app_roots.app_root(app_id, ref["root"])
    target = app_roots.resolve(root_path, ref["path"]) if root_path else None
    if target is None or not os.path.isfile(target):
        return None, None
    return ref, target


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def app_docker(request, app_id):
    denied = require_admin(request)
    if denied:
        return denied

    ref, compose_path = _compose_file(app_id)
    if compose_path is None:
        return error_response(
            "not_found", _("Diese App hat keine docker-compose.yml."), status=404
        )

    unavailable = _compose_available()
    if unavailable:
        return Response(
            {
                "root": ref["root"],
                "path": ref["path"],
                "compose_path": compose_path,
                "services": [],
                "error": unavailable,
            }
        )

    service = (request.query_params.get("service") or "").strip()
    if service:
        if len(service) > SERVICE_NAME_MAX or "/" in service or service.startswith("-"):
            return error_response("validation_failed", fields={"service": ["Ungültiger Dienst."]})
        try:
            tail = min(int(request.query_params.get("tail") or 200), MAX_TAIL)
        except ValueError:
            tail = 200
        output, error = _run(
            ["docker", "compose", "-f", compose_path, "logs", "--no-color", "--tail", str(tail), service]
        )
        return Response({"service": service, "log": output or "", "error": error})

    output, error = _run(["docker", "compose", "-f", compose_path, "ps", "-a", "--format", "json"])
    services = _parse_ps(output) if output is not None else []
    _add_versions(services)
    return Response(
        {
            "root": ref["root"],
            "path": ref["path"],
            "compose_path": compose_path,
            "services": services,
            "error": error,
        }
    )


def _add_versions(services: list) -> None:
    """Version and runtimes per container - one `docker inspect` for all. Without it the panel
    shows the image alone; a failing inspect is not an error of the app."""
    names = [s["container"] for s in services if s.get("container") and not s["container"].startswith("-")]
    found = {}
    if names:
        output, _error = _run(["docker", "inspect", "--type", "container", "--", *names])
        found = container_versions.by_container(output or "")
    for service in services:
        service.update(found.get(service.get("container") or "")
                       or {"version": "", "version_source": "", "runtimes": []})
