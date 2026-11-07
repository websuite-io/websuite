"""The server's task queue: listing, details and cancelling.

Restricted to system administrators: these tasks install software as root and
their logs quote whatever the setup scripts print.

Deliberately absent from the response: the task script itself. Upstream writes
the whole environment into it as export lines, including ADMIN_PASSWORD, and
its own censoring only catches lines that literally contain "password" or
"secret". The log is enough to follow an installation.
"""

import os

from django.utils.translation import gettext as _
from rest_framework import status as http_status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

import idm.permissions

from . import addon_configs, task_cancel
from . import queue_health
from . import tasks as task_utils
from .errors import error_response


def _require_admin(request):
    if idm.permissions.is_system_admin(request.user):
        return None
    return error_response(
        "permission_denied", _("Only administrators may view tasks."), status=403
    )


def _app_ids() -> list:
    """Ids of every app the portal knows, to tell app tasks from system tasks."""
    import unix.unix_scripts.unix as unix

    addon_configs.fresh()
    try:
        return [m["id"] for m in unix.get_software_modules() if m.get("id")]
    except Exception:  # noqa: BLE001 - a broken module list must not hide the queue
        return []


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def task_list(request):
    denied = _require_admin(request)
    if denied:
        return denied

    import unix.unix_scripts.unix as unix

    app_ids = _app_ids()
    cancelled = task_cancel.cancelled_names()
    entries = []
    for raw in unix.get_all_tasks():
        entry = task_utils.to_summary(raw, app_ids)
        entry["cancelled"] = entry["id"] in cancelled
        entries.append(entry)
    return Response({"tasks": entries})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def task_detail(request, filename):
    denied = _require_admin(request)
    if denied:
        return denied

    # The name is about to be joined onto a path, so it is checked against the
    # exact pattern add_task generates before it goes anywhere near the disk.
    if not task_utils.is_valid_filename(filename):
        return error_response("not_found", _("This task does not exist."), status=404)

    import unix.unix_scripts.unix as unix

    details = unix.get_task_details(filename)
    if details is None:
        return error_response("not_found", _("This task does not exist."), status=404)

    status = task_utils.STATUS.get(details.get("status"), "queued")
    exit_code = details.get("exit_code")
    try:
        exit_code = int(exit_code)
    except (TypeError, ValueError):
        exit_code = None

    log = details.get("log") or ""
    cancelled_by = task_cancel.cancelled_by(filename)
    if cancelled_by and status == "completed":
        # German like the rest of the SPA; a gettext string here would stay
        # English, because the portal's catalogue is upstream's to change.
        log = log.rstrip("\n") + f"\n\nAbgebrochen von {cancelled_by}."

    return Response(
        {
            "id": filename,
            "status": status,
            "log": log,
            "cancelled": cancelled_by is not None,
            "exit_code": exit_code,
            "success": None if status != "completed" else exit_code == 0,
            "start_time": details.get("start_time"),
            "end_time": details.get("end_time"),
            "duration": details.get("duration"),
            # Wartet ungewöhnlich lange, während nichts läuft - der Dienst steht wohl.
            "stalled": status == "queued"
            and queue_health.is_stalled(
                os.path.join(task_utils.TASKS_DIR, "Queued", filename),
                bool(task_utils._names_in(("Running",))),
            ),
        }
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def task_cancel_view(request, filename):
    """Stop a queued or running task; the queue moves on to the next one."""
    denied = _require_admin(request)
    if denied:
        return denied

    if not task_utils.is_valid_filename(filename):
        return error_response("not_found", _("This task does not exist."), status=404)

    try:
        previous = task_cancel.cancel(filename, request.user.username)
    except task_cancel.NotFound:
        return error_response("not_found", _("This task does not exist."), status=404)
    except task_cancel.AlreadyFinished:
        return error_response(
            "task_finished", _("This task has already finished."), status=409
        )
    except task_cancel.ProcessNotFound:
        return error_response(
            "task_process_not_found",
            _("The process of this task was not found. Please try again in a moment."),
            status=409,
        )

    return Response(
        {"id": filename, "previous_status": previous, "cancelled": True},
        status=http_status.HTTP_202_ACCEPTED,
    )
