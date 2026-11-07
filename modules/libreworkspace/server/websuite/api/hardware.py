"""Does this server have room for an app?

The old portal asks unix.are_hardware_requirements_met_for_module before an
install. That function only knows modules on disk -- a catalogue add-on is
"not found", and samba_dc (samba.conf instead of samba_dc.conf) falls back to
defaults. The app list already carries ram_mb and disk_mb from the WebSuite's
own reading of the conf, so the comparison is done here, against the same
values the store shows.

Free RAM is MemAvailable, as upstream's `free -m` "available" column: memory
the kernel can hand out without swapping, caches included.
"""

import re
import shutil

MEMINFO = "/proc/meminfo"


def free_ram_mb() -> int | None:
    try:
        with open(MEMINFO, "r", encoding="utf-8") as handle:
            match = re.search(r"^MemAvailable:\s+(\d+)\s+kB", handle.read(), re.M)
    except OSError:
        return None
    return int(match.group(1)) // 1024 if match else None


def free_disk_mb(path: str = "/") -> int | None:
    try:
        return shutil.disk_usage(path).free // (1024 * 1024)
    except OSError:
        return None


def shortfalls(app: dict) -> list:
    """What the server lacks for this app; empty if everything fits.

    An app without figures, or a value that cannot be measured, is not held
    back -- a missing number is no reason to refuse an install.
    """
    missing = []
    checks = (
        ("ram", app.get("ram_mb"), free_ram_mb),
        ("disk", app.get("disk_mb"), free_disk_mb),
    )
    for kind, required, measure in checks:
        if not required:
            continue
        free = measure()
        if free is not None and free < required:
            missing.append({"kind": kind, "required_mb": required, "free_mb": free})
    return missing
