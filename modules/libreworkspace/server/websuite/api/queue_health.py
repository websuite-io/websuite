"""Does this server run its task queue at all?

Libre Workspace runs queued tasks only in ``libre-workspace-service``
(``unix/unix_scripts/service.py``), once a minute, and only when ``portal.conf``
says the server is configured (``LINUX_ARBEITSPLATZ_CONFIGURED=True``). Both
come from the setup wizard. Without them a queued task waits forever, while the
API happily answered 202.

So anything that queues asks here first and refuses with ``queue_unavailable``
and a sentence that says what is missing. ``/status/`` reports the same, for a
hint in the interface.
"""

import os
import time

from django.utils.translation import gettext as _

from .errors import error_response

PORTAL_CONF = "/etc/libre-workspace/portal/portal.conf"
CONFIG_KEYS = ("LINUX_ARBEITSPLATZ_CONFIGURED", "LIBRE_WORKSPACE_CONFIGURED")
#: How long a task may sit in Queued while nothing runs before it counts as stuck.
STALL_SECONDS = 120


def is_configured(path: str = PORTAL_CONF) -> bool:
    """Same reading as ``service.is_libre_workspace_configured`` upstream."""
    try:
        with open(path) as handle:
            for raw in handle:
                line = raw.strip()
                if line.startswith("#"):
                    continue
                if line.startswith("export "):
                    line = line[7:].strip()
                key, sep, value = line.partition("=")
                if sep and key.strip() in CONFIG_KEYS:
                    return value.strip().strip("\"'") == "True"
    except OSError:
        return False
    return False


def service_running() -> bool:
    import unix.unix_scripts.unix as unix

    try:
        return bool(unix.is_unix_service_running())
    except Exception:
        return False


def state() -> dict:
    """``{"runs": bool, "reason": str | None}`` for /status/ and the refusal."""
    if not is_configured():
        return {
            "runs": False,
            "reason": _(
                "Dieser Server ist noch nicht eingerichtet - erst den Einrichtungs-Assistenten "
                "von Libre Workspace durchlaufen."
            ),
        }
    if not service_running():
        return {"runs": False, "reason": _("Der Aufgaben-Dienst (libre-workspace-service) läuft nicht.")}
    return {"runs": True, "reason": None}


def refuse_unless_running():
    """``None`` when tasks will run, otherwise the 409 to return."""
    current = state()
    if current["runs"]:
        return None
    return error_response("queue_unavailable", current["reason"], status=409)


def is_stalled(queued_path: str, anything_running: bool, now: float | None = None) -> bool:
    """A queued task counts as stuck after STALL_SECONDS while nothing runs."""
    if anything_running:
        return False
    try:
        age = (now or time.time()) - os.path.getmtime(queued_path)
    except OSError:
        return False
    return age > STALL_SECONDS
