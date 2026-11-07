"""Wie es dem Server geht - RAM, Swap, Platten, Last, Laufzeit, Neustart noetig.

Fuer die Seite „Gesundheit“ der App Server (Server 0.1.3). Alles aus ``/proc`` und
``os.statvfs``, ohne Hilfsprogramme, damit es billig genug fuer einen Blick je
Minute ist. Was nicht lesbar ist, kommt als ``None`` - eine fehlende Zahl ist
kein Fehler.

Platten: nur echte Dateisysteme (Geraet unter ``/dev``, kein tmpfs, overlay,
squashfs …), je Geraet einmal - Bind-Mounts wiederholen das Geraet, es zaehlt der
kuerzeste Einhaengepunkt. Prozent wie ``df``: belegt / (belegt + frei fuer Benutzer).
"""

import math
import os

MEMINFO = "/proc/meminfo"
LOADAVG = "/proc/loadavg"
UPTIME = "/proc/uptime"
MOUNTS = "/proc/mounts"
REBOOT_REQUIRED = "/var/run/reboot-required"
REBOOT_PACKAGES = "/var/run/reboot-required.pkgs"
UPDATES_AVAILABLE = "/var/lib/update-notifier/updates-available"

#: Dateisysteme, die keinen Speicher darstellen.
IGNORED_FSTYPES = {
    "autofs", "binfmt_misc", "bpf", "cgroup", "cgroup2", "configfs", "debugfs",
    "devpts", "devtmpfs", "efivarfs", "fusectl", "hugetlbfs", "mqueue", "nsfs",
    "overlay", "proc", "pstore", "ramfs", "securityfs", "squashfs", "sysfs",
    "tmpfs", "tracefs",
}


def _read(path: str) -> str | None:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return handle.read()
    except OSError:
        return None


def _percent(used, total):
    return round(used / total * 100, 1) if total else 0.0


def memory() -> tuple[dict | None, dict | None]:
    """(RAM, Swap) in MiB. Frei ist MemAvailable - was der Kern ohne Auslagern hergeben kann."""
    text = _read(MEMINFO)
    if text is None:
        return None, None
    values = {}
    for line in text.splitlines():
        key, _sep, rest = line.partition(":")
        parts = rest.split()
        if parts and parts[0].isdigit():
            values[key.strip()] = int(parts[0]) // 1024
    total = values.get("MemTotal")
    ram = None
    if total:
        available = values.get("MemAvailable", values.get("MemFree", 0))
        used = max(total - available, 0)
        ram = {"total_mb": total, "available_mb": available, "used_mb": used, "percent": _percent(used, total)}
    swap = None
    if "SwapTotal" in values:
        swap_total = values["SwapTotal"]
        swap_used = max(swap_total - values.get("SwapFree", 0), 0)
        swap = {"total_mb": swap_total, "used_mb": swap_used, "percent": _percent(swap_used, swap_total)}
    return ram, swap


def load() -> dict | None:
    text = _read(LOADAVG)
    try:
        one, five, fifteen = (float(v) for v in (text or "").split()[:3])
    except ValueError:
        return None
    return {"one": one, "five": five, "fifteen": fifteen, "cores": os.cpu_count() or 1}


def uptime_seconds() -> int | None:
    try:
        return int(float((_read(UPTIME) or "").split()[0]))
    except (ValueError, IndexError):
        return None


def mounts() -> list[tuple[str, str, str]]:
    """(Geraet, Einhaengepunkt, Art) der echten Dateisysteme, je Geraet einmal."""
    seen: dict[str, tuple[str, str]] = {}
    for line in (_read(MOUNTS) or "").splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        device, mountpoint, fstype = parts[0], parts[1].replace("\\040", " "), parts[2]
        if fstype in IGNORED_FSTYPES or fstype.startswith("fuse") or not device.startswith("/dev/"):
            continue
        if device in seen and len(seen[device][0]) <= len(mountpoint):
            continue
        seen[device] = (mountpoint, fstype)
    return sorted(((d, m, f) for d, (m, f) in seen.items()), key=lambda item: item[1])


def disk(mountpoint: str) -> dict | None:
    try:
        vfs = os.statvfs(mountpoint)
    except OSError:
        return None
    total = vfs.f_blocks * vfs.f_frsize
    if not total:
        return None
    free = vfs.f_bavail * vfs.f_frsize
    used = (vfs.f_blocks - vfs.f_bfree) * vfs.f_frsize
    denominator = used + free
    return {
        "total_bytes": total,
        "used_bytes": used,
        "free_bytes": free,
        "percent": math.ceil(used / denominator * 100) if denominator else 0,
    }


def disks() -> list[dict]:
    out = []
    for device, mountpoint, fstype in mounts():
        stats = disk(mountpoint)
        if stats:
            out.append({"device": device.replace("/dev/", ""), "mountpoint": mountpoint, "fstype": fstype, **stats})
    return out


def reboot() -> dict:
    required = os.path.exists(REBOOT_REQUIRED)
    packages = [p.strip() for p in (_read(REBOOT_PACKAGES) or "").splitlines() if p.strip()] if required else []
    return {"required": required, "packages": sorted(set(packages))[:50]}


def updates() -> int | None:
    """Ausstehende Updates, wenn update-notifier sie aufschreibt - sonst unbekannt."""
    text = _read(UPDATES_AVAILABLE)
    if not text:
        return None
    for word, following in zip(text.split(), text.split()[1:]):
        if word.isdigit() and following.lower().startswith(("update", "aktualisierung")):
            return int(word)
    return None


def values() -> dict:
    ram, swap = memory()
    return {
        "ram": ram,
        "swap": swap,
        "disks": disks(),
        "load": load(),
        "uptime_seconds": uptime_seconds(),
        "reboot": reboot(),
        "updates": updates(),
    }
