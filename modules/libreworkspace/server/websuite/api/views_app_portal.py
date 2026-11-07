"""A module's own settings pages, and the actions they may trigger.

The page is delivered from here and framed with sandbox="allow-scripts
allow-forms" but WITHOUT allow-same-origin, so it runs on an opaque origin: no
session cookie, no access to /api/v2, no reach into the portal's DOM. Its only
channel is the MessagePort the portal hands it after loading, and every request
that arrives through it is checked here again.

Two consequences of that opaque origin shape the code below:

  * The document cannot rely on carrying a cookie, so a short-lived token in the
    path authenticates the delivery instead. It grants nothing but reading
    portal/pages and portal/assets of one app.
  * A CSP with 'self' would be evaluated against the opaque origin and never
    match -- the page could not even load its own stylesheet. The portal's
    origin is therefore written out in full.

Actions are a whitelist: only what the module declared in portal/manifest.json
can be started, and its parameters are handed over as LW_ARG_* environment
variables. Nothing a page sends is ever interpolated into a shell string.
"""

import os
import secrets

from django.core.cache import cache
from django.http import HttpResponse, HttpResponseNotFound
from django.utils.translation import gettext as _
from django.views.decorators.http import require_GET
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import app_manifest, app_roots, envfile, overlay, queue, queue_health
from . import tasks as task_utils
from . import views_app_env
from .errors import VALIDATION_FAILED, error_response
from .serializers import PortalActionSerializer, PortalConfigSerializer, PortalSessionSerializer
from .views_app_files import require_admin
from .views_apps import DANGEROUS_ADDON_IDS, DISABLE_DANGEROUS_ADMIN_FUNCTIONS

TOKEN_PREFIX = "websuite_portal_token:"
TOKEN_SECONDS = 600

# Everything a settings page may consist of. Anything else is a 404 rather than
# a 415, so probing cannot map the module's directory.
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".ico": "image/x-icon",
    ".woff2": "font/woff2",
}

# Only these two directories are reachable; portal/actions/*.sh and
# manifest.json stay on the server.
SERVABLE = ("pages/", "assets/")

MAX_ASSET_BYTES = 8 * 1024 * 1024

# The bridge library, served under a reserved path so a module cannot shadow it.
BRIDGE_PATH = "_lw/lw.js"
BRIDGE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bridge", "lw.js")

# A settings page that queues a root script every second would fill the queue
# faster than the service drains it.
ACTION_LIMIT = 20
ACTION_WINDOW = 300


def _manifest_or_error(app_id):
    """(manifest, error response). A broken manifest is a 409, never a 500."""
    manifest, error = app_manifest.load(app_id)
    if error:
        return None, error_response("manifest_invalid", error, status=409)
    if manifest is None:
        return None, error_response(
            "not_found", _("Diese App bringt keine eigenen Einstellungen mit."), status=404
        )
    return manifest, None


# --------------------------------------------------------------------------- #
# Handing out a delivery token
# --------------------------------------------------------------------------- #


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def portal_session(request, app_id):
    denied = require_admin(request)
    if denied:
        return denied

    serializer = PortalSessionSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(VALIDATION_FAILED, fields=serializer.errors)

    manifest, failed = _manifest_or_error(app_id)
    if failed:
        return failed

    page = app_manifest.page_of(manifest, serializer.validated_data["page"])
    if page is None:
        return error_response("not_found", _("Diese Seite gibt es nicht."), status=404)

    token = secrets.token_urlsafe(32)
    cache.set(
        f"{TOKEN_PREFIX}{token}",
        {"app_id": app_id, "user_pk": request.user.pk, "page": page["id"]},
        TOKEN_SECONDS,
    )

    return Response(
        {
            "token": token,
            "expires_in": TOKEN_SECONDS,
            "url": f"/api/v2/apps/{app_id}/portal/{token}/{page['file']}",
            "page": {"id": page["id"], "title": page["title"], "height": page["height"]},
        }
    )


# --------------------------------------------------------------------------- #
# Delivering the page
# --------------------------------------------------------------------------- #


def _harden(response, request):
    origin = f"{request.scheme}://{request.get_host()}"
    response["Content-Security-Policy"] = (
        f"default-src 'none'; script-src {origin} 'unsafe-inline'; "
        f"style-src {origin} 'unsafe-inline'; img-src {origin} data:; "
        f"font-src {origin}; connect-src 'none'; frame-ancestors {origin}; "
        "base-uri 'none'; form-action 'none'"
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Referrer-Policy"] = "no-referrer"
    response["Cache-Control"] = "private, no-store"
    # "same-site" would block every subresource: the sandboxed document has an
    # opaque origin, which counts as cross-site, so the page could load neither
    # its own lw.js nor its stylesheet. What guards these files is the token in
    # the path, not this header.
    response["Cross-Origin-Resource-Policy"] = "cross-origin"
    return response


@require_GET
def portal_file(request, app_id, token, relative):
    """Serve one file of a module's settings page.

    Authenticated by the token alone: the framed document has an opaque origin
    and cannot be relied on to send the session cookie. The token is bound to
    one app and one user, lives ten minutes, and unlocks nothing but reading.
    """
    entry = cache.get(f"{TOKEN_PREFIX}{token}") if token else None
    if not entry or entry.get("app_id") != app_id:
        return HttpResponseNotFound("")

    if relative == BRIDGE_PATH:
        try:
            with open(BRIDGE_FILE, "rb") as handle:
                body = handle.read()
        except OSError:
            return HttpResponseNotFound("")
        return _harden(HttpResponse(body, content_type=CONTENT_TYPES[".js"]), request)

    module_root = app_roots.app_root(app_id, "module")
    if module_root is None:
        return HttpResponseNotFound("")

    portal_root = app_roots.resolve(module_root, "portal")
    if portal_root is None or not os.path.isdir(portal_root):
        return HttpResponseNotFound("")

    target = app_roots.resolve(portal_root, relative)
    if target is None or not os.path.isfile(target):
        return HttpResponseNotFound("")

    # Checked on the resolved path, not on the request: "pages/../manifest.json"
    # passes a prefix test on the raw string but lands on the manifest.
    inside = os.path.relpath(target, portal_root)
    if not inside.startswith(SERVABLE):
        return HttpResponseNotFound("")

    content_type = CONTENT_TYPES.get(os.path.splitext(target)[1].lower())
    if content_type is None:
        return HttpResponseNotFound("")

    try:
        if os.path.getsize(target) > MAX_ASSET_BYTES:
            return HttpResponseNotFound("")
        with open(target, "rb") as handle:
            body = handle.read()
    except OSError:
        return HttpResponseNotFound("")

    return _harden(HttpResponse(body, content_type=content_type), request)


# --------------------------------------------------------------------------- #
# Running a declared action
# --------------------------------------------------------------------------- #


def _rate_limited(user_pk) -> bool:
    key = f"websuite_portal_actions:{user_pk}"
    count = cache.get(key) or 0
    if count >= ACTION_LIMIT:
        return True
    # Not atomic, and does not need to be: this bounds a queue, it does not
    # guard a secret.
    cache.set(key, count + 1, ACTION_WINDOW)
    return False


def start_action(request, app_id, manifest, action, params):
    """Shared by the action endpoint and the config endpoint's on_change hook."""
    module_root = app_roots.app_root(app_id, "module")
    if module_root is None:
        return None, error_response("not_found", _("This app does not exist."), status=404)

    portal_root = app_roots.resolve(module_root, "portal")
    script = app_roots.resolve(portal_root, action["script"]) if portal_root else None
    if script is None or not os.path.isfile(script):
        return None, error_response(
            "action_not_available",
            _("Das hinterlegte Skript '%(script)s' fehlt.") % {"script": action["script"]},
            status=409,
        )

    env_params, errors = app_manifest.validate_params(action, params)
    if errors:
        return None, error_response(VALIDATION_FAILED, fields=errors)

    if app_id in task_utils.busy_app_ids([app_id]):
        return None, error_response(
            "action_running", _("An action for this app is already running."), status=409
        )

    refused = queue_health.refuse_unless_running()
    if refused:
        return None, refused

    if _rate_limited(request.user.pk):
        return None, error_response(
            "rate_limited", _("Zu viele Aktionen in kurzer Zeit. Bitte kurz warten."), status=429
        )

    instance_root = app_roots.app_root(app_id, "instance")
    env = queue.base_env(app_id, action["id"], module_root, instance_root)
    env.update(env_params)

    filename = queue.queue_action(
        app_id, action["id"], script, module_root, env, signal=action.get("signal")
    )

    task = None
    if filename:
        task = task_utils.to_summary(
            {"filename": filename, "status": "Queued", "name": filename}, [app_id]
        )
    return task, None


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def portal_action(request, app_id):
    denied = require_admin(request)
    if denied:
        return denied

    serializer = PortalActionSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(VALIDATION_FAILED, fields=serializer.errors)

    manifest, failed = _manifest_or_error(app_id)
    if failed:
        return failed

    action = app_manifest.action_of(manifest, serializer.validated_data["action"])
    if action is None:
        return error_response(
            "action_not_available", _("This action is not available for this app."), status=409
        )

    # Mirrors the guard on install/uninstall: an addon that hands out a shell
    # must not become reachable through its own settings page either.
    if (
        DISABLE_DANGEROUS_ADMIN_FUNCTIONS
        and request.user.username != "!superadmin"
        and app_id in DANGEROUS_ADDON_IDS
    ):
        return error_response(
            "app_disabled", _("This addon has been disabled by the system administrator."), status=403
        )

    task, failed = start_action(
        request, app_id, manifest, action, serializer.validated_data.get("params") or {}
    )
    if failed:
        return failed

    return Response({"app_id": app_id, "action": action["id"], "task": task}, status=202)


# --------------------------------------------------------------------------- #
# The declared configuration keys
# --------------------------------------------------------------------------- #


def _config_entries(app_id, config, lines):
    """Only the declared keys, in the order the manifest lists them."""
    values = envfile.values_of(lines)
    entries = []
    for spec in config["keys"]:
        key = spec["key"]
        secret = bool(spec.get("secret"))
        present = key in values
        entry = {
            "key": key,
            "label": spec.get("label") or key,
            "type": spec.get("type", "string"),
            "help": spec.get("help") or "",
            "secret": secret,
            "value": None if secret else (values.get(key) if present else (spec.get("default") or "")),
            "has_value": bool(values.get(key)),
            "missing": not present,
        }
        if entry["type"] == "enum":
            entry["values"] = spec.get("values", [])
        for bound in ("min", "max", "max_length"):
            if spec.get(bound) is not None:
                entry[bound] = spec[bound]
        entries.append(entry)
    return entries


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def portal_config(request, app_id):
    denied = require_admin(request)
    if denied:
        return denied

    manifest, failed = _manifest_or_error(app_id)
    if failed:
        return failed

    config = manifest.get("config")
    if not config:
        return error_response(
            "not_found", _("Diese App deklariert keine Einstellungen."), status=404
        )

    location = views_app_env.locate(app_id)
    if location is None or not location["exists"]:
        return error_response(
            "not_found",
            _("Die Konfigurationsdatei '%(path)s' gibt es noch nicht.") % {"path": config["path"]},
            status=404,
        )

    lines = views_app_env._read(location)
    if lines is None:
        return error_response("not_found", _("Die Konfigurationsdatei ist nicht lesbar."), status=404)

    if request.method == "GET":
        return Response(
            {
                "path": location["path"],
                "root": location["root"],
                "entries": _config_entries(app_id, config, lines),
            }
        )

    serializer = PortalConfigSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(VALIDATION_FAILED, fields=serializer.errors)

    if views_app_env._write_refusal(location):
        return error_response("not_writable", _("Diese Datei ist schreibgeschützt."), status=403)
    if app_id in task_utils.busy_app_ids([app_id]):
        return error_response(
            "action_running", _("Für diese App läuft gerade eine Aufgabe."), status=409
        )

    declared = {spec["key"]: spec for spec in config["keys"]}
    current = envfile.values_of(lines)
    values, errors = {}, {}

    for key, value in serializer.validated_data["entries"].items():
        spec = declared.get(key)
        if spec is None:
            errors[key] = [_("Dieser Wert ist nicht deklariert.")]
            continue
        if not value and spec.get("secret") and current.get(key):
            continue  # empty box means "keep the stored secret"
        normalised, message = app_manifest.check_value(spec, value)
        if message:
            errors[key] = [message]
            continue
        values[key] = normalised

    if errors:
        return error_response(VALIDATION_FAILED, fields=errors)

    lines, unknown = envfile.apply_values(lines, values, allow_new=config.get("allow_new", True))
    if unknown:
        return error_response(
            "env_key_unknown",
            _("Diese Einträge stehen nicht in der Datei: %(keys)s")
            % {"keys": ", ".join(sorted(unknown))},
            status=409,
        )

    payload = envfile.render(lines).encode("utf-8")
    target = location["target"]

    if location["root"] == "module":
        with open(target, "rb") as handle:
            before = handle.read()
        overlay.record(app_id, location["path"], payload, before, request.user.username or "?")

    try:
        app_roots.write_atomic(target, payload, mode_from=target)
        if any(spec.get("secret") for spec in config["keys"]):
            os.chmod(target, 0o600)
    except OSError as error:
        return error_response("write_failed", str(error), status=500)

    # The module says what has to happen after a change; without it the values
    # are on disk but the running container still has the old ones.
    task = None
    if config.get("on_change"):
        action = app_manifest.action_of(manifest, config["on_change"])
        if action is not None:
            task, failed = start_action(request, app_id, manifest, action, {})
            if failed:
                return failed

    return Response(
        {
            "path": location["path"],
            "root": location["root"],
            "entries": _config_entries(app_id, config, lines),
            "task": task,
        }
    )
