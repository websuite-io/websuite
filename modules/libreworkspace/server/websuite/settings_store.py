"""JSON-backed settings owned by the websuite.

Deliberately separate from app_dashboard/settings.py: that one is a flat store
of scalar branding values which upstream code rewrites wholesale in places, and
our settings are nested (an object plus a list). Keeping them apart means an
upstream change cannot silently drop them.

Written atomically, because the portal runs several gunicorn workers and a
half-written settings file would break the footer for everyone.
"""

import json
import os
import tempfile

STORE_PATH = "/var/lib/libre-workspace/portal/websuite_settings.json"


def read_all() -> dict:
    try:
        with open(STORE_PATH, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def get(key: str, default=None):
    return read_all().get(key, default)


def set_value(key: str, value) -> None:
    """Merge one key into the store, leaving the rest untouched."""
    data = read_all()
    data[key] = value
    _write(data)


def _write(data: dict) -> None:
    directory = os.path.dirname(STORE_PATH)
    os.makedirs(directory, exist_ok=True)

    handle = tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=directory, delete=False, suffix=".tmp"
    )
    try:
        with handle:
            json.dump(data, handle, ensure_ascii=False, indent=1)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(handle.name, STORE_PATH)
    except BaseException:
        try:
            os.unlink(handle.name)
        except OSError:
            pass
        raise
