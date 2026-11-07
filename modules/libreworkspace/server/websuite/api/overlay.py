"""Changes an administrator made to a module's shipped files.

Editing setup_<id>.sh before installing is the point of "erweiterte
Installation", and unix.setup_module() runs the script straight out of the
module directory -- so the change has to land there. But /usr/lib is not a
config location: the next `apt install libre-workspace-module-<id>` overwrites
it without asking.

So every write goes to two places. The overlay below is the record ("this is
what the administrator wants, this is what shipped"), the module directory is
the working copy the installer reads. After a package update the two differ,
which is exactly what drift() reports and what the app window shows -- the
administrator decides whether to re-apply, because silently restoring an old
file could undo the module author's security fix.
"""

import json
import os
import time

from . import app_roots

OVERLAY_DIR = "/var/lib/libre-workspace/portal/websuite/app_overlays"

META = "meta.json"


def _dir(app_id: str, kind: str = "") -> str | None:
    if not app_roots.APP_ID.match(app_id or ""):
        return None
    return os.path.join(OVERLAY_DIR, app_id, kind) if kind else os.path.join(OVERLAY_DIR, app_id)


def _inside(app_id: str, kind: str, relative: str) -> str | None:
    """Path below <overlay>/<app>/<kind>, or None if the relative part escapes."""
    base = _dir(app_id, kind)
    if base is None:
        return None
    os.makedirs(base, exist_ok=True)
    base = os.path.realpath(base)
    target = os.path.realpath(os.path.join(base, (relative or "").lstrip("/")))
    if target != base and not target.startswith(base + os.sep):
        return None
    return target


def _meta_path(app_id: str) -> str | None:
    base = _dir(app_id)
    return os.path.join(base, META) if base else None


def read_meta(app_id: str) -> dict:
    path = _meta_path(app_id)
    if not path:
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_meta(app_id: str, meta: dict) -> None:
    path = _meta_path(app_id)
    if not path:
        return
    app_roots.write_atomic(path, json.dumps(meta, indent=2, sort_keys=True).encode("utf-8"))


def changed_files(app_id: str) -> list:
    """Relative paths the administrator has edited, in file order."""
    return sorted(read_meta(app_id).keys())


def record(app_id: str, relative: str, new_data: bytes, original: bytes | None, user: str) -> bool:
    """Store an edit. Keeps the shipped version the first time a file is touched."""
    files = _inside(app_id, "files", relative)
    if files is None:
        return False

    meta = read_meta(app_id)
    if relative not in meta and original is not None:
        orig = _inside(app_id, "orig", relative)
        if orig is not None:
            app_roots.write_atomic(orig, original)

    app_roots.write_atomic(files, new_data)
    entry = meta.get(relative, {})
    if "sha_orig" not in entry:
        entry["sha_orig"] = app_roots.sha256_of_bytes(original) if original is not None else None
    entry["sha_new"] = app_roots.sha256_of_bytes(new_data)
    entry["user"] = user
    entry["at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    meta[relative] = entry
    _write_meta(app_id, meta)
    return True


def stored(app_id: str, relative: str) -> bytes | None:
    path = _inside(app_id, "files", relative)
    if path is None or not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError:
        return None


def original(app_id: str, relative: str) -> bytes | None:
    path = _inside(app_id, "orig", relative)
    if path is None or not os.path.isfile(path):
        return None
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError:
        return None


def drift(app_id: str, module_root: str) -> list:
    """Files whose module copy no longer matches the overlay -- an update landed."""
    out = []
    for relative in changed_files(app_id):
        wanted = stored(app_id, relative)
        if wanted is None:
            continue
        target = app_roots.resolve(module_root, relative)
        if target is None or not os.path.isfile(target):
            out.append(relative)
            continue
        if app_roots.sha256_of(target) != app_roots.sha256_of_bytes(wanted):
            out.append(relative)
    return out


def apply(app_id: str, module_root: str) -> list:
    """Mirror every stored edit back into the module directory."""
    applied = []
    for relative in changed_files(app_id):
        data = stored(app_id, relative)
        if data is None:
            continue
        target = app_roots.resolve(module_root, relative)
        if target is None or os.path.islink(target):
            continue
        try:
            app_roots.write_atomic(target, data, mode_from=target if os.path.exists(target) else None)
        except OSError:
            continue
        applied.append(relative)
    return applied


def forget(app_id: str, relative: str, module_root: str | None = None) -> bool:
    """Drop an edit and put the shipped version back."""
    meta = read_meta(app_id)
    if relative not in meta:
        return False

    shipped = original(app_id, relative)
    if module_root and shipped is not None:
        target = app_roots.resolve(module_root, relative)
        if target is not None and not os.path.islink(target):
            try:
                app_roots.write_atomic(target, shipped, mode_from=target if os.path.exists(target) else None)
            except OSError:
                pass

    for kind in ("files", "orig"):
        path = _inside(app_id, kind, relative)
        if path and os.path.isfile(path):
            try:
                os.unlink(path)
            except OSError:
                pass

    del meta[relative]
    _write_meta(app_id, meta)
    return True
