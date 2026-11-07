"""Modules and addons with their installation status.

Two systems feed this list and the portal treats them alike:

  * modules  -- shipped in /usr/lib/libre-workspace/modules/ with the portal
  * addons   -- Debian packages libre-workspace-module-<id> from the LW repo

"Installed" means exactly one thing to the portal: /root/<id>/ exists
(unix.is_module_installed).

Import order matters here. unix.py performs an os.chdir() at import time, which
moves the process into unix/unix_scripts/ -- after that, '' on sys.path no
longer points at the project root and importing another app by name fails. So
addon_center is imported at module level, while unix is pulled in lazily.

Reading and writing an app's files lives in views_app_files, its settings file
in views_app_env, and a module's own settings pages in views_app_portal. What
stays here is the list, the detail every app window is built from, and the three
lifecycle actions.
"""

import glob
import os
import re

from django.core.cache import cache
from django.utils.translation import gettext as _
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

import idm.permissions

from . import addon_configs, app_manifest, app_roots, custom_app, hardware, overlay, queue_health
from . import tasks as task_utils
from .errors import VALIDATION_FAILED, error_response
from .serializers import AppActionSerializer, CustomAppSerializer

try:  # pragma: no cover - only missing on a portal without the addon centre
    import addon_center.utils as addon_center_utils
except Exception:  # noqa: BLE001
    addon_center_utils = None

CATALOG_CACHE_KEY = "websuite_addon_catalog"
# The catalogue costs ~18 s: apt show runs once per package and every homepage
# is fetched for a favicon. It barely ever changes, so it is cached for an hour
# and only ever computed on explicit request (see load_catalog below).
CATALOG_CACHE_SECONDS = 3600


def _read_conf(app_id: str) -> dict:
    """Metadata from <modules>/<id>/*.conf.

    Reads whichever .conf is present rather than insisting on <id>.conf --
    samba_dc ships its configuration as samba.conf, which is why upstream's
    get_all_addon_modules() misses the domain controller entirely.
    """
    if not app_roots.APP_ID.match(app_id or ""):
        return {}
    matches = glob.glob(os.path.join(app_roots.MODULES_DIR, app_id, "*.conf"))
    if not matches:
        return {}
    try:
        with open(matches[0], "r", encoding="utf-8") as handle:
            return dict(re.findall(r'^(\w+)="?([^"\n]*)"?', handle.read(), re.M))
    except OSError:
        return {}


def _to_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


# Their update script updates the whole system (unix.update_module ->
# update_system), which is not what an "update this app" button should do.
NO_APP_UPDATE = {"samba_dc", "xfce"}


def _actions(installed: bool, rebuildable: bool, updatable: bool = False) -> list[str]:
    if not installed:
        return ["install"]
    actions = ["uninstall"]
    if updatable:
        actions.append("update")
    if rebuildable:
        actions.append("rebuild")
    return actions


def _updatable(app_id: str, module_root: str | None) -> bool:
    return (
        app_id not in NO_APP_UPDATE
        and module_root is not None
        and os.path.isfile(os.path.join(module_root, f"update_{app_id}.sh"))
    )


def _catalog(load: bool) -> tuple[list | None, str | None]:
    """The apt catalogue.

    Returns None when it is neither cached nor requested, so the first paint of
    the panel never waits ~18 s for apt. The frontend asks for it separately.
    """
    cached = cache.get(CATALOG_CACHE_KEY)
    if cached is not None:
        return cached, None
    if not load:
        return None, None
    if addon_center_utils is None:
        return [], "Addon-Center nicht verfügbar."

    try:
        catalog = addon_center_utils.get_all_available_addons() or []
    except Exception as error:  # noqa: BLE001
        # A missing wget is enough to take the upstream helper down; the list of
        # local modules must survive that.
        return [], f"Katalog nicht abrufbar: {error}"

    cache.set(CATALOG_CACHE_KEY, catalog, CATALOG_CACHE_SECONDS)
    return catalog, None


def _collect_apps(load_catalog: bool):
    """The merged app list, shared by the listing and the action endpoint.

    Returns (ordered apps, catalog or None, catalog error or None).
    """
    import unix.unix_scripts.unix as unix

    addon_configs.fresh()
    apps_by_id: dict[str, dict] = {}

    # 1. Everything present on the machine, with real status.
    for module in unix.get_software_modules():
        app_id = module["id"]
        conf = _read_conf(app_id)
        installed = bool(module.get("installed"))
        rebuildable = bool(module.get("rebuild_function_available"))
        module_root = app_roots.app_root(app_id, "module")
        manifest, _manifest_error = app_manifest.load(app_id)

        apps_by_id[app_id] = {
            "id": app_id,
            "name": module.get("name") or conf.get("name") or app_id,
            "description": conf.get("description", ""),
            "source": "module" if conf.get("system_module") == "true" else "addon",
            "installed": installed,
            "system_module": conf.get("system_module") == "true",
            "automatic_updates": bool(module.get("automaticUpdates")),
            "author": conf.get("author", ""),
            # A module's conf "url" is its subdomain label ("cloud",
            # "matrix,element"), not a project page -- never link it.
            "homepage": "",
            "version": "",
            "icon_url": "",
            "ram_mb": _to_int(conf.get("ram_mb")),
            "disk_mb": _to_int(conf.get("root_disk_space_mb")),
            "actions": _actions(installed, rebuildable, installed and _updatable(app_id, module_root)),
            # get_software_modules() lists fixed ids (xfce, desktop ...) whose
            # directory may be missing on this machine; only a real directory
            # has files to show.
            "has_files": module_root is not None,
            # The instance directory is where docker-compose.yml and .env live.
            "has_instance": app_roots.app_root(app_id, "instance") is not None,
            # The module brings its own settings pages.
            "has_portal": bool(manifest and manifest.get("pages")),
            # Generated by the portal itself, so it may be deleted again.
            "custom_app": conf.get("custom_app") == "true",
        }

    # 2. Addons that are only offered by the repository, never installed here.
    catalog, catalog_error = _catalog(load_catalog)
    for addon in catalog or []:
        app_id = addon.get("id")
        if not app_id or app_id in apps_by_id:
            continue
        apps_by_id[app_id] = {
            "id": app_id,
            "name": addon.get("name") or app_id,
            "description": addon.get("description", ""),
            "source": "addon",
            "installed": False,
            "system_module": False,
            "automatic_updates": False,
            "author": addon.get("maintainer", ""),
            "homepage": addon.get("homepage", ""),
            "version": addon.get("version", ""),
            "icon_url": addon.get("icon_url", ""),
            "ram_mb": _to_int(addon.get("ram_mb")),
            "disk_mb": _to_int(addon.get("root_disk_space_mb")),
            "actions": ["install"],
            "has_files": False,
            "has_instance": False,
            "has_portal": False,
            "custom_app": False,
        }

    # A queued or running task blocks further actions on that app.
    busy = task_utils.busy_app_ids(apps_by_id.keys())
    # The last finished task tells whether an install really worked --
    # /root/<id> alone may exist after a failed setup.
    results = task_utils.last_results(apps_by_id.keys())
    for app in apps_by_id.values():
        app["busy"] = app["id"] in busy
        app["last_task"] = results.get(app["id"])

    # Installed first, then alphabetically -- the panel is called "installed apps".
    ordered = sorted(apps_by_id.values(), key=lambda a: (not a["installed"], a["name"].lower()))
    return ordered, catalog, catalog_error


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def apps(request):
    """The app list, and creating an app of one's own.

    A POST writes a module directory; from then on the app behaves like every
    other one, because _run_action() sends anything with a local directory to
    the setup script rather than to apt.
    """
    if request.method == "POST":
        return _create_custom(request)

    ordered, catalog, catalog_error = _collect_apps(
        request.query_params.get("load_catalog") == "1"
    )

    return Response(
        {
            "apps": ordered,
            "installed_count": sum(1 for a in ordered if a["installed"]),
            "can_manage": idm.permissions.is_system_admin(request.user),
            "catalog_loaded": catalog is not None,
            "catalog_error": catalog_error,
        }
    )


# --------------------------------------------------------------------------- #
# Everything one app window needs
# --------------------------------------------------------------------------- #

ROOT_LABELS = {"module": _("Script Dateien"), "instance": _("Ordner Dateien")}


def _find(app_id: str):
    """The app entry, consulting the catalogue only if it is not local."""
    ordered, _catalog_entries, _catalog_error = _collect_apps(load_catalog=False)
    app = next((a for a in ordered if a["id"] == app_id), None)
    if app is not None:
        return app
    ordered, _catalog_entries, _catalog_error = _collect_apps(load_catalog=True)
    return next((a for a in ordered if a["id"] == app_id), None)


def _domain(app_id: str) -> dict:
    """The subdomains this module answers on.

    Read-only for now: a change would have to touch <id>.conf (which upstream
    caches process-wide), /etc/hosts, the Samba DNS zone, the Caddyfile and the
    application itself -- which is what rebuild_<id>.sh does.
    """
    import unix.unix_scripts.unix as unix

    labels = [part.strip() for part in (_read_conf(app_id).get("url") or "").split(",") if part.strip()]
    base = (unix.get_env_sh_variables() or {}).get("DOMAIN", "")
    return {
        "labels": labels,
        "full": [f"{label}.{base}" for label in labels] if base else [],
        "editable": False,
    }


def _roots(app_id: str) -> list:
    out = []
    for root in app_roots.ROOTS:
        path = app_roots.app_root(app_id, root)
        if path is None:
            continue
        out.append(
            {
                "id": root,
                "label": str(ROOT_LABELS[root]),
                "path": path,
                "exists": True,
                # /root/<id> is often a symlink into the live system, so free
                # file editing there is off unless deliberately enabled.
                "writable": root == "module" or app_roots.ALLOW_INSTANCE_WRITE,
                # Walking a Nextcloud installation would serialise 50 000 paths.
                "recursive": root == "module",
            }
        )
    return out


def _compose(app_id: str, manifest: dict | None) -> dict | None:
    ref = (manifest or {}).get("compose")
    if ref:
        root_path = app_roots.app_root(app_id, ref["root"])
        target = app_roots.resolve(root_path, ref["path"]) if root_path else None
        if target and os.path.isfile(target):
            return {"root": ref["root"], "path": ref["path"]}
        return None

    instance = app_roots.app_root(app_id, "instance")
    if not instance:
        return None
    target = app_roots.resolve(instance, "docker-compose.yml")
    if target and os.path.isfile(target):
        return {"root": "instance", "path": "docker-compose.yml"}
    return None


def _current_task(app_id: str):
    """The queued or running task of this app, so the window can follow it.

    The folder is the status, so it is read rather than assumed -- a task the
    service already picked up would otherwise be reported as still waiting.
    """
    for folder in task_utils.ACTIVE_DIRS:
        try:
            names = sorted(os.listdir(os.path.join(task_utils.TASKS_DIR, folder)))
        except OSError:
            continue
        for name in names:
            if not name.endswith(".sh") or task_utils.app_id_of(name, [app_id]) != app_id:
                continue
            return task_utils.to_summary({"filename": name, "status": folder, "name": name}, [app_id])
    return None


def _detail(app: dict) -> dict:
    """Everything the app window builds its sections from.

    The sidebar is driven by this rather than hard-coded: an app that is not
    installed has no instance directory and no compose file, and showing empty
    menu entries for them would be worse than not showing them.
    """
    app_id = app["id"]
    manifest, manifest_error = app_manifest.load(app_id)
    module_root = app_roots.app_root(app_id, "module")

    from . import views_app_env

    env_location = views_app_env.locate(app_id) if module_root or app["has_instance"] else None

    return (
        {
            **app,
            "domain": _domain(app_id) if module_root else {"labels": [], "full": [], "editable": False},
            "roots": _roots(app_id),
            "env": (
                {
                    "available": bool(env_location and env_location["exists"]),
                    "root": env_location["root"],
                    "path": env_location["path"],
                    "source": env_location["source"],
                }
                if env_location
                else None
            ),
            "compose": _compose(app_id, manifest),
            "db_admin": (manifest or {}).get("db_admin"),
            "portal": (
                {
                    "manifest_version": manifest["manifest_version"],
                    "pages": [
                        {"id": p["id"], "title": p["title"], "height": p["height"]}
                        for p in manifest["pages"]
                    ],
                    "actions": [
                        {"id": a["id"], "title": a["title"], "description": a["description"]}
                        for a in manifest["actions"]
                    ],
                    "has_config": bool(manifest.get("config")),
                }
                if manifest
                else None
            ),
            "manifest_error": manifest_error,
            "overlay": {
                "files": overlay.changed_files(app_id) if module_root else [],
                # Non-empty after a package update replaced a file we had edited.
                "drift": overlay.drift(app_id, module_root) if module_root else [],
            },
            "task": _current_task(app_id),
        }
    )


@api_view(["GET", "DELETE"])
@permission_classes([IsAuthenticated])
def app_detail(request, app_id):
    if not idm.permissions.is_system_admin(request.user):
        return error_response(
            "permission_denied", _("Only administrators may manage apps."), status=403
        )

    app = _find(app_id)
    if app is None:
        return error_response("not_found", _("This app does not exist."), status=404)

    if request.method == "DELETE":
        return _delete_custom(request, app)

    return Response(_detail(app))


# --------------------------------------------------------------------------- #
# Apps of one's own
# --------------------------------------------------------------------------- #


def _create_custom(request):
    """Write a module directory from a compose file or a Git repository.

    Nothing is installed here: the response carries the new app so the caller
    can open its window, where the generated scripts can still be adjusted
    before "Installieren" is pressed.
    """
    if not idm.permissions.is_system_admin(request.user):
        return error_response(
            "permission_denied", _("Only administrators may manage apps."), status=403
        )

    serializer = CustomAppSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(VALIDATION_FAILED, fields=serializer.errors)

    spec = dict(serializer.validated_data)
    errors = custom_app.validate(spec)
    if errors:
        return error_response(VALIDATION_FAILED, fields=errors)

    message = custom_app.build(spec, request.user.username or "")
    if message:
        return error_response("create_failed", str(message), status=409)

    app = _find(spec["id"])
    if app is None:
        # The directory is there but the module list does not show it -- a
        # missing or misnamed .conf would do that, and silence would be worse.
        return error_response(
            "create_failed",
            _("Die App wurde angelegt, erscheint aber nicht in der Liste."),
            status=500,
        )
    return Response(_detail(app), status=201)


def _delete_custom(request, app: dict):
    """Remove a generated app's definition, not its installation."""
    app_id = app["id"]

    if not custom_app.is_custom(app_id):
        return error_response(
            "not_allowed",
            _("Nur selbst angelegte Apps können gelöscht werden."),
            status=403,
        )
    if app["installed"]:
        # Deleting the scripts first would strand the containers and the Caddy
        # block with nothing left to clean them up.
        return error_response(
            "still_installed",
            _("Die App ist installiert. Bitte zuerst deinstallieren."),
            status=409,
        )
    if app["busy"]:
        return error_response(
            "action_running", _("An action for this app is already running."), status=409
        )

    import unix.unix_scripts.unix as unix

    before = task_utils.snapshot()
    message = unix.uninstall_addon(app_id)
    if message:
        return error_response("delete_failed", str(message), status=409)

    custom_app.forget_token(app_id)
    unix.trigger_cron_service()

    queued = task_utils.new_since(before)
    task = None
    if queued:
        task = task_utils.to_summary({"filename": queued[0], "status": "Queued", "name": queued[0]}, [app_id])
    return Response({"app_id": app_id, "deleted": True, "task": task}, status=202)


# --------------------------------------------------------------------------- #
# Installing, uninstalling and rebuilding
# --------------------------------------------------------------------------- #

# Mirrors addon_center.views: with this switch on, addons that hand out a shell
# stay off limits for everyone but the built-in superadmin. Without it the new
# portal would quietly be a way around the old one's guard.
DISABLE_DANGEROUS_ADMIN_FUNCTIONS = (
    os.environ.get("DISABLE_DANGEROUS_ADMIN_FUNCTIONS", "False") == "True"
)
DANGEROUS_ADDON_IDS = ["portainer"]


def _run_action(app: dict, action: str):
    """Hand the action to the upstream implementation.

    Both paths only queue a script; nothing is installed inside this request.
    They return None on success or a message describing what went wrong.

    Which path applies follows the app's origin: system modules ship their own
    setup scripts, repository addons are apt packages. Rebuilding exists only
    as a module script, so it always goes through unix.
    """
    import unix.unix_scripts.unix as unix

    # The scripts are about to run out of the module directory, so whatever the
    # administrator changed in "erweiterte Installation" has to be in place --
    # an apt update in between may have replaced the files.
    if action in ("install", "rebuild"):
        module_root = app_roots.app_root(app["id"], "module")
        if module_root:
            overlay.apply(app["id"], module_root)

    if action == "rebuild":
        if app.get("custom_app"):
            # Apps created before v0.6 still rebuild by removing everything.
            custom_app.upgrade_rebuild(app["id"])
        return unix.rebuild_module(app["id"])

    if action == "update":
        from . import queue

        module_root = app_roots.app_root(app["id"], "module")
        if not module_root:
            return _("This app has no update script.")
        env = dict(unix.get_env_sh_variables())
        return None if queue.queue_update(app["id"], module_root, env) else _("The update could not be queued.")

    if app["source"] == "addon" and not app["has_files"]:
        # Not on this machine yet, so there is nothing but the apt package.
        if addon_center_utils is None:
            return _("The addon centre is not available on this server.")
        if action == "install":
            return addon_center_utils.install_addon(app["id"])
        return addon_center_utils.uninstall_addon(app["id"])

    if action == "install":
        return unix.setup_module(app["id"])

    message = unix.remove_module(app["id"])
    if message is None and app["source"] == "addon":
        # remove_module only runs remove_<id>.sh; the apt package would stay.
        # The queue is serial, so this runs after the remove script.
        from . import queue

        queue.queue_addon_removal(app["id"], dict(unix.get_env_sh_variables()))
    return message


def _hardware_refusal(request, app, force):
    """A 409 if the server lacks RAM or disk space for the app, unless overridden.

    The old portal warns the same way and lets an administrator go ahead; with
    DISABLE_DANGEROUS_ADMIN_FUNCTIONS only !superadmin may.
    """
    missing = hardware.shortfalls(app)
    if not missing:
        return None
    if force and not (
        DISABLE_DANGEROUS_ADMIN_FUNCTIONS and request.user.username != "!superadmin"
    ):
        return None
    response = error_response(
        "hardware_insufficient",
        _("This server does not meet the hardware requirements of this app."),
        status=409,
    )
    response.data["error"]["shortfalls"] = missing
    response.data["error"]["can_force"] = not (
        DISABLE_DANGEROUS_ADMIN_FUNCTIONS and request.user.username != "!superadmin"
    )
    return response


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def app_action(request, app_id):
    """Queue an install, uninstall or rebuild for one app.

    Answers 202: the work happens in the task queue, which the service picks up
    as root. The response carries the task so the caller can follow it.
    """
    if not idm.permissions.is_system_admin(request.user):
        return error_response(
            "permission_denied", _("Only administrators may manage apps."), status=403
        )

    serializer = AppActionSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(VALIDATION_FAILED, fields=serializer.errors)
    action = serializer.validated_data["action"]

    # The catalogue is only consulted when the app is not a local module, so the
    # common case does not pay apt's ~18 s.
    app = _find(app_id)
    if app is None:
        return error_response("not_found", _("This app does not exist."), status=404)

    if action not in app["actions"]:
        return error_response(
            "action_not_available",
            _("This action is not available for this app."),
            status=409,
        )

    if (
        DISABLE_DANGEROUS_ADMIN_FUNCTIONS
        and request.user.username != "!superadmin"
        and app_id in DANGEROUS_ADDON_IDS
    ):
        return error_response(
            "app_disabled",
            _("This addon has been disabled by the system administrator."),
            status=403,
        )

    # Without a running task service the task would wait forever.
    refused = queue_health.refuse_unless_running()
    if refused:
        return refused

    if action == "install":
        refused = _hardware_refusal(request, app, serializer.validated_data["force"])
        if refused:
            return refused

    import unix.unix_scripts.unix as unix

    # Busy check and queueing in one critical section, across workers.
    with task_utils.action_lock():
        if app_id in task_utils.busy_app_ids([app_id]):
            return error_response(
                "action_running", _("An action for this app is already running."), status=409
            )

        before = task_utils.snapshot()
        message = _run_action(app, action)
        if message:
            # Upstream signals failure by returning text, not by raising.
            return error_response("action_failed", str(message), status=409)

        # Without this the service would only notice at its next full minute.
        unix.trigger_cron_service()

        queued = task_utils.new_since(before)
    task = None
    if queued:
        task = task_utils.to_summary(
            {
                "filename": queued[0],
                "display_name": app["name"],
                "status": "Queued",
                "created_at_str": None,
                "name": queued[0],
            },
            [app_id],
        )

    return Response({"app_id": app_id, "action": action, "task": task}, status=202)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def app_auto_updates(request, app_id):
    """Switch the nightly update of one app on or off (<ID>_AUTOMATIC_UPDATES).

    The same key the old portal writes (unix/views.py) and update_everything.sh
    reads.
    """
    if not idm.permissions.is_system_admin(request.user):
        return error_response(
            "permission_denied", _("Only administrators may manage apps."), status=403
        )
    enabled = request.data.get("enabled")
    if not isinstance(enabled, bool):
        return error_response(VALIDATION_FAILED, fields={"enabled": ["required"]})
    app = _find(app_id)
    if app is None or not app["installed"]:
        return error_response("not_found", _("This app does not exist."), status=404)

    import unix.unix_scripts.unix as unix

    unix.set_value(f"{app_id.upper().replace('-', '_')}_AUTOMATIC_UPDATES", "True" if enabled else "False")
    return Response({"app_id": app_id, "automatic_updates": enabled})
