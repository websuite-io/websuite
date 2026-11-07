"""What a module may declare about its own settings pages.

Deliberately a separate portal/manifest.json rather than new keys in <id>.conf:
that file is parsed flat (one key="value" per line, no commas, no nesting) and
is read by upstream's get_config_of_addon(), which caches it process-wide. A
list of actions with typed parameters does not fit into it, and extending it
would mean touching code outside portal/websuite/.

The file's mere existence is the feature switch -- a module without it behaves
exactly as before.

Nothing here trusts the file: it is written by whoever packaged the module, and
its values end up naming scripts that run as root. Every id, path and parameter
name is checked against a narrow pattern, and parameter values never reach a
shell string -- they are handed over as LW_ARG_* environment variables.
"""

import json
import os
import re

from . import app_roots

MANIFEST_REL = os.path.join("portal", "manifest.json")

SUPPORTED_VERSIONS = (1,)

# 64 KiB is far more than a declaration needs and small enough that a broken or
# hostile file cannot occupy the worker.
MAX_MANIFEST_BYTES = 64 * 1024
MAX_PAGES = 20
MAX_ACTIONS = 50
MAX_PARAMS = 30
MAX_CONFIG_KEYS = 100

ACTION_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
PAGE_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
PARAM_NAME = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
CONFIG_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
REL_FILE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_./-]{0,127}$")
SIGNAL = re.compile(r"^on_[a-z0-9_]+\.sh$")

# "user" is accepted by the format but not yet by the portal: /api/v2/tasks/ is
# administrators-only, so a non-admin could start an action and never see its
# result. Widening this is a one-line change plus a permission check.
ROLES = {"admin"}
DECLARABLE_ROLES = {"admin", "user"}

PARAM_TYPES = {"string", "int", "bool", "enum"}
CONFIG_TYPES = {"string", "int", "bool", "enum"}

# No control characters: a newline in a value would end the "export KEY='...'"
# line that add_task() writes and start a new shell command.
SAFE_STRING = re.compile(r"^[^\x00-\x1f\x7f]*$")
MAX_STRING = 4096

_cache: dict = {}


class ManifestError(ValueError):
    """The module's manifest is unusable; the message is shown to the admin."""


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #


def _relative_path(value, prefix: str, field: str) -> str:
    if not isinstance(value, str) or not REL_FILE.match(value):
        raise ManifestError(f"{field}: kein gültiger relativer Pfad")
    parts = value.split("/")
    if ".." in parts or "" in parts:
        raise ManifestError(f"{field}: '..' und leere Segmente sind nicht erlaubt")
    if not value.startswith(prefix):
        raise ManifestError(f"{field}: muss unterhalb von '{prefix}' liegen")
    return value


def _role(value, field: str) -> str:
    role = value if value is not None else "admin"
    if role not in DECLARABLE_ROLES:
        raise ManifestError(f"{field}: unbekannte Rolle '{role}'")
    if role not in ROLES:
        raise ManifestError(
            f"{field}: required_role '{role}' wird noch nicht unterstützt, "
            "zurzeit nur 'admin'"
        )
    return role


def _page(raw) -> dict:
    if not isinstance(raw, dict):
        raise ManifestError("pages: jeder Eintrag muss ein Objekt sein")
    page_id = raw.get("id")
    if not isinstance(page_id, str) or not PAGE_ID.match(page_id):
        raise ManifestError(f"pages: ungültige id '{page_id}'")

    height = raw.get("height")
    if height is not None and (not isinstance(height, int) or not 100 <= height <= 4000):
        raise ManifestError(f"pages/{page_id}: height muss zwischen 100 und 4000 liegen")

    return {
        "id": page_id,
        "title": str(raw.get("title") or page_id)[:120],
        "file": _relative_path(raw.get("file"), "pages/", f"pages/{page_id}/file"),
        "required_role": _role(raw.get("required_role"), f"pages/{page_id}/required_role"),
        "height": height,
    }


def _param(raw, action_id: str) -> dict:
    if not isinstance(raw, dict):
        raise ManifestError(f"actions/{action_id}/params: jeder Eintrag muss ein Objekt sein")

    name = raw.get("name")
    if not isinstance(name, str) or not PARAM_NAME.match(name):
        raise ManifestError(f"actions/{action_id}: ungültiger Parametername '{name}'")

    kind = raw.get("type") or "string"
    if kind not in PARAM_TYPES:
        raise ManifestError(f"actions/{action_id}/{name}: unbekannter Typ '{kind}'")

    param = {
        "name": name,
        "type": kind,
        "label": str(raw.get("label") or name)[:120],
        "required": bool(raw.get("required", True)),
        "default": raw.get("default"),
        "secret": bool(raw.get("secret", False)),
    }

    if kind == "enum":
        values = raw.get("values")
        if not isinstance(values, list) or not values or len(values) > 50:
            raise ManifestError(f"actions/{action_id}/{name}: enum braucht 1-50 Werte")
        if not all(isinstance(v, str) and SAFE_STRING.match(v) for v in values):
            raise ManifestError(f"actions/{action_id}/{name}: enum-Werte müssen einzeilige Texte sein")
        param["values"] = values
    elif kind == "int":
        for bound in ("min", "max"):
            value = raw.get(bound)
            if value is not None and not isinstance(value, int):
                raise ManifestError(f"actions/{action_id}/{name}: {bound} muss eine Zahl sein")
            param[bound] = value
    elif kind == "string":
        length = raw.get("max_length", 512)
        if not isinstance(length, int) or not 1 <= length <= MAX_STRING:
            raise ManifestError(f"actions/{action_id}/{name}: max_length muss 1-{MAX_STRING} sein")
        param["max_length"] = length
        pattern = raw.get("pattern")
        if pattern is not None:
            if not isinstance(pattern, str) or len(pattern) > 200:
                raise ManifestError(f"actions/{action_id}/{name}: pattern ist zu lang")
            try:
                re.compile(pattern)
            except re.error as error:
                raise ManifestError(f"actions/{action_id}/{name}: pattern ungültig ({error})")
        param["pattern"] = pattern

    return param


def _action(raw) -> dict:
    if not isinstance(raw, dict):
        raise ManifestError("actions: jeder Eintrag muss ein Objekt sein")

    action_id = raw.get("id")
    if not isinstance(action_id, str) or not ACTION_ID.match(action_id):
        raise ManifestError(f"actions: ungültige id '{action_id}'")

    signal = raw.get("signal")
    if signal is not None and (not isinstance(signal, str) or not SIGNAL.match(signal)):
        raise ManifestError(f"actions/{action_id}: signal muss on_<name>.sh heißen")

    params = raw.get("params") or []
    if not isinstance(params, list) or len(params) > MAX_PARAMS:
        raise ManifestError(f"actions/{action_id}: höchstens {MAX_PARAMS} Parameter")

    parsed = [_param(p, action_id) for p in params]
    names = [p["name"] for p in parsed]
    if len(names) != len(set(names)):
        raise ManifestError(f"actions/{action_id}: doppelter Parametername")

    return {
        "id": action_id,
        "title": str(raw.get("title") or action_id)[:120],
        "description": str(raw.get("description") or "")[:500],
        "script": _relative_path(raw.get("script"), "actions/", f"actions/{action_id}/script"),
        "required_role": _role(raw.get("required_role"), f"actions/{action_id}/required_role"),
        "signal": signal,
        "confirm": bool(raw.get("confirm", False)),
        "params": parsed,
    }


def _config_key(raw) -> dict:
    if not isinstance(raw, dict):
        raise ManifestError("config/keys: jeder Eintrag muss ein Objekt sein")
    key = raw.get("key")
    if not isinstance(key, str) or not CONFIG_KEY.match(key):
        raise ManifestError(f"config/keys: ungültiger Key '{key}'")

    kind = raw.get("type") or "string"
    if kind not in CONFIG_TYPES:
        raise ManifestError(f"config/{key}: unbekannter Typ '{kind}'")

    entry = {
        "key": key,
        "label": str(raw.get("label") or key)[:120],
        "type": kind,
        "secret": bool(raw.get("secret", False)),
        "default": raw.get("default"),
        "help": str(raw.get("help") or "")[:500],
    }
    if kind == "enum":
        values = raw.get("values")
        if not isinstance(values, list) or not values or len(values) > 50:
            raise ManifestError(f"config/{key}: enum braucht 1-50 Werte")
        entry["values"] = [str(v) for v in values]
    elif kind == "int":
        for bound in ("min", "max"):
            value = raw.get(bound)
            if value is not None and not isinstance(value, int):
                raise ManifestError(f"config/{key}: {bound} muss eine Zahl sein")
            entry[bound] = value
    elif kind == "string":
        length = raw.get("max_length", 512)
        if not isinstance(length, int) or not 1 <= length <= MAX_STRING:
            raise ManifestError(f"config/{key}: max_length muss 1-{MAX_STRING} sein")
        entry["max_length"] = length
    return entry


def _file_ref(raw, field: str) -> dict | None:
    """A {root, path} pointer into one of the app's two roots."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ManifestError(f"{field}: muss ein Objekt sein")
    root = raw.get("root") or "instance"
    if root not in app_roots.ROOTS:
        raise ManifestError(f"{field}/root: muss 'module' oder 'instance' sein")
    path = raw.get("path")
    if not isinstance(path, str) or not path or len(path) > 255:
        raise ManifestError(f"{field}/path: fehlt oder ist zu lang")
    parts = path.lstrip("/").split("/")
    if ".." in parts or "" in parts:
        raise ManifestError(f"{field}/path: '..' und leere Segmente sind nicht erlaubt")
    return {"root": root, "path": path.lstrip("/")}


def _config(raw) -> dict | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ManifestError("config: muss ein Objekt sein")

    ref = _file_ref(raw, "config")
    keys = raw.get("keys") or []
    if not isinstance(keys, list) or len(keys) > MAX_CONFIG_KEYS:
        raise ManifestError(f"config/keys: höchstens {MAX_CONFIG_KEYS} Einträge")

    parsed = [_config_key(k) for k in keys]
    names = [k["key"] for k in parsed]
    if len(names) != len(set(names)):
        raise ManifestError("config/keys: doppelter Key")

    on_change = raw.get("on_change")
    if on_change is not None and (not isinstance(on_change, str) or not ACTION_ID.match(on_change)):
        raise ManifestError("config/on_change: muss eine Aktions-id sein")

    fmt = raw.get("format") or "env"
    if fmt != "env":
        raise ManifestError(f"config/format: '{fmt}' wird nicht unterstützt, nur 'env'")

    return {
        "root": ref["root"],
        "path": ref["path"],
        "format": fmt,
        "on_change": on_change,
        "allow_new": bool(raw.get("allow_new", True)),
        "keys": parsed,
    }


def _db_admin(raw) -> dict | None:
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ManifestError("db_admin: muss ein Objekt sein")
    url = raw.get("url")
    if not isinstance(url, str) or not url.startswith(("http://", "https://", "/")):
        raise ManifestError("db_admin/url: muss mit http://, https:// oder / beginnen")
    return {"label": str(raw.get("label") or "Datenbank")[:120], "url": url[:1000]}


def validate(data) -> dict:
    """Turn the parsed JSON into the normalised manifest, or raise ManifestError."""
    if not isinstance(data, dict):
        raise ManifestError("Die Datei muss ein JSON-Objekt enthalten.")

    version = data.get("manifest_version")
    if version not in SUPPORTED_VERSIONS:
        raise ManifestError(
            f"manifest_version {version!r} wird nicht unterstützt "
            f"(bekannt: {', '.join(str(v) for v in SUPPORTED_VERSIONS)})"
        )

    pages = data.get("pages") or []
    if not isinstance(pages, list) or len(pages) > MAX_PAGES:
        raise ManifestError(f"pages: höchstens {MAX_PAGES} Seiten")
    parsed_pages = [_page(p) for p in pages]
    if len({p["id"] for p in parsed_pages}) != len(parsed_pages):
        raise ManifestError("pages: doppelte id")

    actions = data.get("actions") or []
    if not isinstance(actions, list) or len(actions) > MAX_ACTIONS:
        raise ManifestError(f"actions: höchstens {MAX_ACTIONS} Aktionen")
    parsed_actions = [_action(a) for a in actions]
    if len({a["id"] for a in parsed_actions}) != len(parsed_actions):
        raise ManifestError("actions: doppelte id")

    config = _config(data.get("config"))
    if config and config["on_change"]:
        if config["on_change"] not in {a["id"] for a in parsed_actions}:
            raise ManifestError(
                f"config/on_change: Aktion '{config['on_change']}' ist nicht deklariert"
            )

    return {
        "manifest_version": version,
        "pages": parsed_pages,
        "actions": parsed_actions,
        "config": config,
        "db_admin": _db_admin(data.get("db_admin")),
        "compose": _file_ref(data.get("compose"), "compose"),
    }


def load(app_id: str) -> tuple:
    """(manifest, error). Both None means the module ships no manifest.

    A broken manifest is never a 500: the module author has to be able to see
    what is wrong with their file, so the error travels to the app window.
    """
    root = app_roots.app_root(app_id, "module")
    if root is None:
        return None, None

    path = app_roots.resolve(root, MANIFEST_REL)
    if path is None or not os.path.isfile(path):
        return None, None

    try:
        stat = os.stat(path)
    except OSError as error:
        return None, f"manifest.json nicht lesbar: {error}"

    key = (path, stat.st_mtime_ns, stat.st_size)
    if key in _cache:
        return _cache[key]

    if stat.st_size > MAX_MANIFEST_BYTES:
        result = (None, f"manifest.json ist größer als {MAX_MANIFEST_BYTES // 1024} KiB")
    else:
        try:
            with open(path, "r", encoding="utf-8") as handle:
                result = (validate(json.load(handle)), None)
        except ManifestError as error:
            result = (None, str(error))
        except ValueError as error:
            result = (None, f"manifest.json ist kein gültiges JSON: {error}")
        except OSError as error:
            result = (None, f"manifest.json nicht lesbar: {error}")

    # Keyed by mtime and size, so an edited file is never served from here.
    _cache.clear()
    _cache[key] = result
    return result


def page_of(manifest: dict, page_id: str) -> dict | None:
    return next((p for p in (manifest or {}).get("pages", []) if p["id"] == page_id), None)


def action_of(manifest: dict, action_id: str) -> dict | None:
    return next((a for a in (manifest or {}).get("actions", []) if a["id"] == action_id), None)


# --------------------------------------------------------------------------- #
# Parameter validation
# --------------------------------------------------------------------------- #


def _check_string(param: dict, value) -> tuple:
    if not isinstance(value, str):
        return None, "Text erwartet."
    value = value.strip()
    if len(value) > param.get("max_length", 512):
        return None, f"Höchstens {param.get('max_length', 512)} Zeichen."
    if not SAFE_STRING.match(value):
        return None, "Steuerzeichen und Zeilenumbrüche sind nicht erlaubt."
    pattern = param.get("pattern")
    if pattern and not re.match(pattern, value):
        return None, "Der Wert passt nicht zum erlaubten Muster."
    return value, None


def _check_int(param: dict, value) -> tuple:
    if isinstance(value, bool):
        return None, "Zahl erwartet."
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None, "Zahl erwartet."
    low, high = param.get("min"), param.get("max")
    if low is not None and number < low:
        return None, f"Mindestens {low}."
    if high is not None and number > high:
        return None, f"Höchstens {high}."
    return str(number), None


def _check_bool(value) -> tuple:
    if isinstance(value, bool):
        return "1" if value else "0", None
    if isinstance(value, str) and value.lower() in ("true", "false", "1", "0"):
        return "1" if value.lower() in ("true", "1") else "0", None
    return None, "true oder false erwartet."


def check_value(param: dict, value) -> tuple:
    """(normalised string, error message). The shared type check."""
    kind = param.get("type", "string")
    if kind == "int":
        return _check_int(param, value)
    if kind == "bool":
        return _check_bool(value)
    if kind == "enum":
        if value not in param.get("values", []):
            return None, "Kein zulässiger Wert."
        return str(value), None
    return _check_string(param, value)


def validate_params(action: dict, raw) -> tuple:
    """(environment additions, field errors).

    Values are only ever returned as LW_ARG_* entries. The prefix is not
    cosmetic: without it a parameter called PATH or ADMIN_PASSWORD would
    overwrite the environment add_task() writes into the queue script.
    """
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        return {}, {"params": ["Ein Objekt wird erwartet."]}

    declared = {p["name"]: p for p in action.get("params", [])}
    errors: dict = {}

    unknown = sorted(set(raw) - set(declared))
    for name in unknown:
        errors[name] = ["Dieser Parameter ist nicht deklariert."]

    env: dict = {}
    for name, param in declared.items():
        if name in raw:
            value = raw[name]
        elif param.get("default") is not None:
            value = param["default"]
        elif param.get("required"):
            errors[name] = ["Pflichtfeld."]
            continue
        else:
            continue

        normalised, message = check_value(param, value)
        if message:
            errors[name] = [message]
            continue
        env[f"LW_ARG_{name.upper()}"] = normalised

    return env, errors
