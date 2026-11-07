"""Keeping upstream's module config cache honest across gunicorn workers.

unix.get_config_of_addon() caches every parsed <id>.conf in the module-level
dict unix.addon_config_cache. With Redis configured the portal runs one gunicorn
worker per CPU, and clearing that dict (custom_app._refresh, or upstream after
an install in its own manage.py process) only reaches one of them -- the others
keep showing an app's old name, or no rebuild button for a module that gained
one.

Instead of a process cache with an invalidation nobody else hears, every
WebSuite reader calls fresh() first. It compares the modification times of the
module directories and their .conf files with what this worker saw last and
drops the cache when anything changed. A directory's mtime moves when files are
added or removed (a new module, a new icon, a rebuild script); the .conf's own
mtime moves when it is edited. Costs one stat per module, no parsing.
"""

import os
import threading

from . import app_roots

_lock = threading.Lock()
_last_signature = None


def signature() -> tuple:
    """What the module tree looks like right now, as cheap stat values."""
    root = app_roots.MODULES_DIR
    try:
        names = sorted(os.listdir(root))
        entries = [("", os.stat(root).st_mtime_ns)]
    except OSError:
        return ()
    for name in names:
        folder = os.path.join(root, name)
        try:
            entries.append((name, os.stat(folder).st_mtime_ns))
            for file in os.listdir(folder):
                if file.endswith(".conf"):
                    entries.append((f"{name}/{file}", os.stat(os.path.join(folder, file)).st_mtime_ns))
        except OSError:
            continue
    return tuple(entries)


def fresh() -> None:
    """Drop upstream's config cache in this worker if any module changed on disk."""
    global _last_signature
    current = signature()
    with _lock:
        if current == _last_signature:
            return
        _last_signature = current
    _clear()


def forget() -> None:
    """Force the next fresh() to clear, e.g. right after writing a module."""
    global _last_signature
    with _lock:
        _last_signature = None
    _clear()


def _clear() -> None:
    try:
        import unix.unix_scripts.unix as unix

        unix.addon_config_cache.clear()
    except Exception:  # noqa: BLE001 - without upstream there is nothing to clear
        pass
