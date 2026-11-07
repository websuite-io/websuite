"""An app's files, in both of its roots -- read and, for the module root, write.

Restricted to system administrators throughout: these are the shell scripts
that run as root during installation, and /root/<id> is the live service.

Writing exists so that "erweiterte Installation" is possible at all -- adjusting
setup_<id>.sh before the first install. Every write is also recorded in the
overlay, see overlay.py for why.
"""

import os

from django.utils.translation import gettext as _
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

import idm.permissions

from . import app_roots, overlay
from . import tasks as task_utils
from .errors import VALIDATION_FAILED, error_response
from .serializers import AppFileWriteSerializer

# Why a path may not be written, in words the admin can act on.
REFUSAL_TEXT = {
    "instance_read_only": _(
        "Dateien im Serverordner sind schreibgeschützt. "
        "WEBSUITE_ALLOW_INSTANCE_WRITE=True gibt sie frei."
    ),
    "symlink": _("Diese Datei ist eine Verknüpfung und wird nicht überschrieben."),
    "not_a_file": _("Nur vorhandene Dateien können gespeichert werden."),
    "denied_type": _("Diese Art von Datei darf über das Portal nicht geändert werden."),
}


def require_admin(request):
    if idm.permissions.is_system_admin(request.user):
        return None
    return error_response(
        "permission_denied", _("Only administrators may read app files."), status=403
    )


def _root_of(app_id, request):
    """(root name, absolute path) or (name, None) when the app has no such root."""
    root = request.query_params.get("root") or "module"
    if root not in app_roots.ROOTS:
        return root, None
    return root, app_roots.app_root(app_id, root)


def _busy(app_id: str) -> bool:
    return app_id in task_utils.busy_app_ids([app_id])


def _file_response(app_id, root, root_path, relative):
    target = app_roots.resolve(root_path, relative)
    if target is None or not os.path.isfile(target):
        return error_response("not_found", _("This file does not exist."), status=404)

    size = os.path.getsize(target)
    common = {
        "path": relative,
        "root": root,
        "size": size,
        "writable": app_roots.is_writable(root, root_path, target),
        "overlay": relative in overlay.read_meta(app_id) if root == "module" else False,
    }

    if size > app_roots.MAX_INLINE_BYTES:
        return Response({**common, "binary": False, "truncated": True, "content": "", "sha256": None})

    with open(target, "rb") as handle:
        raw = handle.read()

    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError:
        # Icons and the like: report them, do not pretend they are text.
        return Response({**common, "binary": True, "content": "", "sha256": None})

    return Response(
        {
            **common,
            "binary": False,
            "truncated": False,
            "content": content,
            "sha256": app_roots.sha256_of_bytes(raw),
        }
    )


def _write(request, app_id):
    serializer = AppFileWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(VALIDATION_FAILED, fields=serializer.errors)
    data = serializer.validated_data

    root = data["root"]
    root_path = app_roots.app_root(app_id, root)
    if root_path is None:
        return error_response("not_found", _("This app has no files on this server."), status=404)

    # A setup script must not be swapped out while the queue is executing it.
    if _busy(app_id):
        return error_response(
            "action_running",
            _("Für diese App läuft gerade eine Aufgabe. Speichern ist so lange gesperrt."),
            status=409,
        )

    target = app_roots.resolve(root_path, data["path"])
    if target is None or not os.path.exists(target):
        return error_response("not_found", _("This file does not exist."), status=404)

    refusal = app_roots.write_refusal(root, root_path, target)
    if refusal:
        return error_response("not_writable", REFUSAL_TEXT.get(refusal, refusal), status=403)

    payload = data["content"].encode("utf-8")
    if len(payload) > app_roots.MAX_WRITE_BYTES:
        return error_response(
            "file_too_large",
            _("Die Datei ist größer als %(kb)d KiB.") % {"kb": app_roots.MAX_WRITE_BYTES // 1024},
            status=413,
        )

    with open(target, "rb") as handle:
        current = handle.read()

    expected = data.get("expected_sha256")
    actual = app_roots.sha256_of_bytes(current)
    if expected and expected != actual:
        # Someone or something wrote to the file after the editor loaded it;
        # overwriting now would drop that change without a trace.
        return error_response(
            "stale_content",
            _("Die Datei wurde zwischenzeitlich geändert."),
            fields={"current_sha256": [actual]},
            status=409,
        )

    if root == "module":
        # Recorded before the module copy changes, so the overlay keeps the
        # version that shipped rather than the one we are about to replace.
        overlay.record(app_id, data["path"], payload, current, request.user.username or "?")

    try:
        app_roots.write_atomic(target, payload, mode_from=target)
    except OSError as error:
        return error_response("write_failed", str(error), status=500)

    return Response(
        {
            "path": data["path"],
            "root": root,
            "size": len(payload),
            "sha256": app_roots.sha256_of_bytes(payload),
            "overlay": root == "module",
        }
    )


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def app_files(request, app_id):
    """List an app's files, return one file's content via ?path=, or write one.

    ?root=module (default) walks the module directory recursively -- it is a
    handful of scripts. ?root=instance lists one level at a time: /root/nextcloud
    is a symlink to the whole Nextcloud installation, and walking it would
    serialise tens of thousands of entries.
    """
    denied = require_admin(request)
    if denied:
        return denied

    if request.method == "PUT":
        return _write(request, app_id)

    root, root_path = _root_of(app_id, request)
    if root not in app_roots.ROOTS:
        return error_response(VALIDATION_FAILED, fields={"root": ["Unbekannte Wurzel."]})
    if root_path is None:
        return error_response("not_found", _("This app has no files on this server."), status=404)

    relative = request.query_params.get("path")
    if relative is not None:
        return _file_response(app_id, root, root_path, relative)

    directory = request.query_params.get("dir")
    if root == "module" and directory is None:
        # Unchanged shape, so the existing tree view keeps working.
        return Response({"id": app_id, "root": root, "files": app_roots.walk(root_path)})

    listing = app_roots.list_dir(root_path, directory or "")
    if listing is None:
        return error_response("not_found", _("This folder does not exist."), status=404)
    entries, truncated = listing
    return Response(
        {
            "id": app_id,
            "root": root,
            "dir": directory or "",
            "entries": entries,
            "truncated": truncated,
        }
    )


@api_view(["POST", "DELETE"])
@permission_classes([IsAuthenticated])
def app_overlay(request, app_id):
    """Re-apply the administrator's edits, or drop one of them.

    POST  mirrors every stored edit back into the module directory. Needed after
          an apt update replaced the module's files.
    DELETE ?path=... restores the version that shipped.
    """
    denied = require_admin(request)
    if denied:
        return denied

    root_path = app_roots.app_root(app_id, "module")
    if root_path is None:
        return error_response("not_found", _("This app has no files on this server."), status=404)

    if _busy(app_id):
        return error_response(
            "action_running", _("Für diese App läuft gerade eine Aufgabe."), status=409
        )

    if request.method == "POST":
        applied = overlay.apply(app_id, root_path)
        return Response({"applied": applied})

    relative = request.query_params.get("path")
    if not relative:
        return error_response(VALIDATION_FAILED, fields={"path": ["Pflichtfeld."]})
    if not overlay.forget(app_id, relative, root_path):
        return error_response("not_found", _("Für diese Datei ist keine Anpassung gespeichert."), status=404)
    return Response({"path": relative, "restored": True})
