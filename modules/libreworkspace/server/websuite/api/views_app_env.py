"""The app's KEY=VALUE configuration as a form.

Where that file lives differs per app, so it is looked up rather than assumed:

  1. what the module declares in portal/manifest.json under "config"
  2. /root/<id>/.env -- the convention every docker module follows
  3. a template in the module directory, for an app that is not installed yet;
     editing it before the first install is the point of "erweiterte
     Installation", and the change is recorded in the overlay like any other
     module file.

Nextcloud installs natively and has none of these, which is why the app window
only shows this section when `available` comes back true.

/etc/libre-workspace/libre-workspace.env is deliberately unreachable from here:
ADMIN_PASSWORD lives in it, and it belongs to the whole system, not to one app.
"""

import os
import re

from django.utils.translation import gettext as _
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import app_manifest, app_roots, envfile, overlay
from . import tasks as task_utils
from .errors import VALIDATION_FAILED, error_response
from .serializers import AppEnvWriteSerializer
from .views_app_files import require_admin

# Where an uninstalled module keeps the values its setup script will copy.
TEMPLATE_CANDIDATES = (
    os.path.join("portal", "env.template"),
    "env.example",
    ".env.example",
    "env.template",
)

# Keys whose value is never sent to the browser, even without a manifest
# saying so -- the form shows "gesetzt" and only transmits a replacement.
SECRET_HINT = re.compile(r"(PASSWORD|PASSWD|SECRET|TOKEN|APIKEY|API_KEY|_KEY|PRIVKEY|SALT)$")


def locate(app_id: str) -> dict | None:
    """Which file holds this app's settings, and whether it exists yet.

    The declared file wins, but only once it is actually there. Before the first
    install it is not: the setup script creates /root/<id>/.env by copying the
    module's template. So the template is what gets offered then -- editing it
    is how "erweiterte Installation" pre-fills the real file, and the change is
    recorded in the overlay like any other module file.
    """
    manifest, _error = app_manifest.load(app_id)
    config = (manifest or {}).get("config")

    declared = None
    if config:
        root_path = app_roots.app_root(app_id, config["root"])
        target = app_roots.resolve(root_path, config["path"]) if root_path else None
        declared = {
            "root": config["root"],
            "path": config["path"],
            "target": target,
            "source": "manifest",
            "exists": bool(target and os.path.isfile(target)),
            "config": config,
        }
        if declared["exists"]:
            return declared

    instance = app_roots.app_root(app_id, "instance")
    if instance:
        target = app_roots.resolve(instance, ".env")
        if target and os.path.isfile(target):
            return {
                "root": "instance",
                "path": ".env",
                "target": target,
                "source": "instance",
                "exists": True,
                "config": config,
            }

    module = app_roots.app_root(app_id, "module")
    if module:
        for candidate in TEMPLATE_CANDIDATES:
            target = app_roots.resolve(module, candidate)
            if target and os.path.isfile(target):
                return {
                    "root": "module",
                    "path": candidate,
                    "target": target,
                    "source": "template",
                    "exists": True,
                    # The declared keys still describe the values, even though
                    # the file they will end up in does not exist yet.
                    "config": config,
                }

    return declared


def is_secret(key: str, declared: dict | None) -> bool:
    if declared is not None:
        return bool(declared.get("secret"))
    return bool(SECRET_HINT.search(key.upper()))


def _declared(config: dict | None) -> dict:
    return {entry["key"]: entry for entry in (config or {}).get("keys", [])}


def _write_refusal(location: dict) -> str | None:
    """Structured settings may be written even where free file editing is off.

    A KEY=VALUE change is a different thing from replacing a file's content:
    only the value part of existing lines moves, and the key names come from the
    file itself. What still applies is the symlink and file-type guard.
    """
    target = location["target"]
    if not target:
        return "not_a_file"
    if os.path.islink(target):
        return "symlink"
    if not os.path.isfile(target):
        return "not_a_file"
    name = os.path.basename(target)
    if name.lower().endswith(app_roots.DENIED_WRITE_SUFFIXES) or name in app_roots.DENIED_WRITE_NAMES:
        return "denied_type"
    return None


def _payload(app_id: str, location: dict, lines) -> dict:
    declared = _declared(location.get("config"))
    entries = []

    for entry in envfile.entries_of(lines):
        spec = declared.get(entry["key"])
        secret = is_secret(entry["key"], spec)
        item = {
            "key": entry["key"],
            "label": (spec or {}).get("label") or entry["key"],
            "type": (spec or {}).get("type", "string"),
            "comment": entry["comment"] or (spec or {}).get("help") or None,
            "secret": secret,
            # A secret's value never leaves the server; the form offers to
            # replace it instead of showing it.
            "value": None if secret else entry["value"],
            "has_value": bool(entry["value"]),
        }
        if item["type"] == "enum":
            item["values"] = (spec or {}).get("values", [])
        entries.append(item)

    known = {entry["key"] for entry in entries}
    # Declared but not yet written: shown as empty fields so the admin can fill
    # them in before the first install.
    for key, spec in declared.items():
        if key in known:
            continue
        entries.append(
            {
                "key": key,
                "label": spec.get("label") or key,
                "type": spec.get("type", "string"),
                "comment": spec.get("help") or None,
                "secret": bool(spec.get("secret")),
                "value": None if spec.get("secret") else (spec.get("default") or ""),
                "has_value": False,
                "missing": True,
                **({"values": spec.get("values", [])} if spec.get("type") == "enum" else {}),
            }
        )

    return {
        "root": location["root"],
        "path": location["path"],
        "source": location["source"],
        "exists": location["exists"],
        "writable": _write_refusal(location) is None,
        "allow_new": bool((location.get("config") or {}).get("allow_new", True)),
        "entries": entries,
    }


def _read(location: dict):
    try:
        with open(location["target"], "r", encoding="utf-8", errors="replace") as handle:
            return envfile.parse_env(handle.read())
    except OSError:
        return None


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def app_env(request, app_id):
    denied = require_admin(request)
    if denied:
        return denied

    if app_roots.app_root(app_id, "module") is None and app_roots.app_root(app_id, "instance") is None:
        return error_response("not_found", _("This app does not exist."), status=404)

    location = locate(app_id)
    if location is None or not location["exists"]:
        return error_response(
            "not_found", _("Diese App hat keine Konfigurationsdatei."), status=404
        )

    lines = _read(location)
    if lines is None:
        return error_response("not_found", _("Die Konfigurationsdatei ist nicht lesbar."), status=404)

    if request.method == "GET":
        return Response(_payload(app_id, location, lines))

    serializer = AppEnvWriteSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(VALIDATION_FAILED, fields=serializer.errors)

    refusal = _write_refusal(location)
    if refusal:
        return error_response("not_writable", refusal, status=403)

    if app_id in task_utils.busy_app_ids([app_id]):
        return error_response(
            "action_running", _("Für diese App läuft gerade eine Aufgabe."), status=409
        )

    declared = _declared(location.get("config"))
    current = envfile.values_of(lines)
    values, errors = {}, {}

    for entry in serializer.validated_data["entries"]:
        key, value = entry["key"], entry["value"]
        spec = declared.get(key)
        # An empty box for a secret means "leave it alone" -- the current value
        # was never sent to the browser, so it cannot be echoed back.
        if not value and is_secret(key, spec) and current.get(key):
            continue
        if spec:
            normalised, message = app_manifest.check_value(spec, value)
            if message:
                errors[key] = [message]
                continue
            value = normalised
        values[key] = value

    if errors:
        return error_response(VALIDATION_FAILED, fields=errors)

    allow_new = serializer.validated_data["allow_new"] and bool(
        (location.get("config") or {}).get("allow_new", True)
    )
    lines, unknown = envfile.apply_values(lines, values, allow_new=allow_new)
    if unknown:
        return error_response(
            "env_key_unknown",
            _("Diese Einträge stehen nicht in der Datei: %(keys)s")
            % {"keys": ", ".join(sorted(unknown))},
            fields={"entries": sorted(unknown)},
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
        # A file that holds a secret must not stay world-readable.
        if any(is_secret(key, declared.get(key)) for key in envfile.keys_of(lines)):
            os.chmod(target, 0o600)
    except OSError as error:
        return error_response("write_failed", str(error), status=500)

    return Response(_payload(app_id, location, lines))
