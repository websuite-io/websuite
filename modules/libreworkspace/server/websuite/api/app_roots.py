"""The two file roots an app has, with containment for both.

  module    /usr/lib/libre-workspace/modules/<id> -- the scripts shipped with
            the module. Must stay below MODULES_DIR, which is itself a symlink
            in the development setup, so both sides are resolved before the
            prefix is compared.
  instance  /root/<id> -- what setup_<id>.sh creates: docker-compose.yml, .env,
            data. Deliberately NOT contained against /root: nextcloud links it
            to /var/www/nextcloud and samba_dc to /etc/samba, so a prefix check
            would reject every real instance. The symlink target itself becomes
            the root, guarded by DENIED_INSTANCE_ROOTS against an empty or
            broken link resolving to something like / or /etc.

Listing differs per root for the same reason: the module directory is a handful
of scripts and is walked recursively, while /root/nextcloud is a whole Nextcloud
installation and is only ever listed one level at a time.
"""

import hashlib
import os
import re

MODULES_DIR = "/usr/lib/libre-workspace/modules"
INSTANCE_DIR = "/root"

ROOTS = ("module", "instance")

# A resolved instance root that is one of these is a broken or empty symlink,
# not an app directory -- serving it would hand out the whole system.
DENIED_INSTANCE_ROOTS = {"/", "/etc", "/root", "/usr", "/var", "/home", "/boot", "/srv", "/opt"}

APP_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")

MAX_INLINE_BYTES = 256 * 1024
MAX_WRITE_BYTES = 1024 * 1024
# One directory of an instance root can hold a Nextcloud data folder; the
# listing stops rather than serialising it.
MAX_ENTRIES = 2000

SKIP_DIRS = {".git", "__pycache__", "node_modules"}

# Files whose content is executed by something other than the module itself.
# Editing them through the portal would turn a file browser into a way to add a
# systemd unit or an SSH key, so they stay read-only in every root.
DENIED_WRITE_SUFFIXES = (".service", ".timer", ".socket", ".mount", ".path", ".rules")
DENIED_WRITE_NAMES = {"authorized_keys", "crontab", "shadow", "passwd", "sudoers", "group"}
DENIED_WRITE_DIRS = {".ssh", "sudoers.d", "cron.d", "cron.daily", "cron.hourly", "systemd"}

# /root/<id> is often a symlink into the live system (/etc/samba ...), so
# writing there is off by default and has to be turned on deliberately.
ALLOW_INSTANCE_WRITE = os.environ.get("WEBSUITE_ALLOW_INSTANCE_WRITE", "False") == "True"


def app_root(app_id: str, root: str = "module") -> str | None:
    """Absolute, symlink-resolved directory of an app, or None if it escapes."""
    if not APP_ID.match(app_id or "") or root not in ROOTS:
        return None

    if root == "module":
        base = os.path.realpath(MODULES_DIR)
        target = os.path.realpath(os.path.join(base, app_id))
        if target != base and not target.startswith(base + os.sep):
            return None
        return target if os.path.isdir(target) else None

    target = os.path.realpath(os.path.join(INSTANCE_DIR, app_id))
    if target in DENIED_INSTANCE_ROOTS:
        return None
    return target if os.path.isdir(target) else None


def resolve(root_path: str, relative: str) -> str | None:
    """Resolve a path inside root_path, refusing anything that leaves it."""
    if relative is None:
        return None
    # An absolute relative= would make join() discard the root entirely.
    relative = relative.lstrip("/")
    target = os.path.realpath(os.path.join(root_path, relative))
    if target != root_path and not target.startswith(root_path + os.sep):
        return None
    return target


def walk(root_path: str) -> list[dict]:
    """Every file below root_path, recursively. For the module root only."""
    entries = []
    for current, dirs, names in os.walk(root_path):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(names):
            full = os.path.join(current, name)
            if os.path.islink(full) and resolve(root_path, os.path.relpath(full, root_path)) is None:
                continue  # a symlink pointing out of the app
            try:
                size = os.path.getsize(full)
            except OSError:
                continue
            entries.append(
                {
                    "path": os.path.relpath(full, root_path),
                    "size": size,
                    "executable": os.access(full, os.X_OK),
                }
            )
    return entries


def list_dir(root_path: str, relative: str = "") -> tuple[list[dict], bool] | None:
    """One level of root_path. Returns (entries, truncated) or None if it escapes."""
    target = resolve(root_path, relative or "")
    if target is None or not os.path.isdir(target):
        return None

    try:
        names = sorted(os.listdir(target))
    except OSError:
        return None

    truncated = len(names) > MAX_ENTRIES
    entries = []
    for name in names[:MAX_ENTRIES]:
        full = os.path.join(target, name)
        if os.path.islink(full) and resolve(root_path, os.path.relpath(full, root_path)) is None:
            continue
        is_dir = os.path.isdir(full)
        if is_dir and name in SKIP_DIRS:
            continue
        entry = {
            "name": name,
            "path": os.path.relpath(full, root_path),
            "kind": "dir" if is_dir else "file",
        }
        if not is_dir:
            try:
                entry["size"] = os.path.getsize(full)
            except OSError:
                continue
            entry["executable"] = os.access(full, os.X_OK)
        entries.append(entry)

    # Directories first, then files, each alphabetically -- same order as the
    # tree the frontend builds for the module root.
    entries.sort(key=lambda e: (e["kind"] != "dir", e["name"].lower()))
    return entries, truncated


def write_refusal(root: str, root_path: str, target: str) -> str | None:
    """Why this path may not be written, or None if it may.

    Returns a short reason code, not a message: the view turns it into the
    localised text so the rules stay in one place.
    """
    if root == "instance" and not ALLOW_INSTANCE_WRITE:
        return "instance_read_only"
    if os.path.islink(target):
        # Writing through a symlink would land outside the app despite the
        # containment check having passed on the link itself.
        return "symlink"
    if not os.path.isfile(target):
        return "not_a_file"

    relative = os.path.relpath(target, root_path)
    name = os.path.basename(target)
    parts = set(relative.split(os.sep)[:-1])

    if name.lower().endswith(DENIED_WRITE_SUFFIXES):
        return "denied_type"
    if name in DENIED_WRITE_NAMES or name.startswith("sudoers"):
        return "denied_type"
    if parts & DENIED_WRITE_DIRS:
        return "denied_type"
    return None


def is_writable(root: str, root_path: str, target: str) -> bool:
    return write_refusal(root, root_path, target) is None


def sha256_of_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_of(path: str) -> str | None:
    try:
        with open(path, "rb") as handle:
            return sha256_of_bytes(handle.read())
    except OSError:
        return None


def write_atomic(target: str, data: bytes, mode_from: str | None = None) -> None:
    """Replace a file's content in one step.

    The temporary file is created next to the target so os.replace() stays
    within one filesystem and is therefore atomic: a reader either sees the old
    file or the new one, never a half-written setup script. When mode_from is
    given its permission bits are copied over, so an executable script stays
    executable.
    """
    import shutil
    import tempfile

    directory = os.path.dirname(target) or "."
    os.makedirs(directory, exist_ok=True)

    handle, tmp = tempfile.mkstemp(dir=directory, prefix=".lw-", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        if mode_from and os.path.exists(mode_from):
            shutil.copymode(mode_from, tmp)
        os.replace(tmp, target)
    except BaseException:
        # Never leave a .lw-*.tmp behind; the file browser would list it.
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
