"""
Systemangaben fuer die Voll-Sicherung: was fuer ein Server die Sicherung gemacht hat.

Beim Einspielen stehen sie neben denen des neuen Servers (`compare`) - was dort **weniger** ist
oder **fehlt**, wird rot, und vor dem Einspielen muss man eine Warnung bestaetigen
(`docs/roadmap/v1-3-2/voll-sicherung.md`). Gelesen wird nur, was jeder Benutzer lesen darf
(`/proc`, `os`, `shutil`) - kein root, keine Befehle.
"""

from __future__ import annotations

import os
import platform
import shutil
import socket
from pathlib import Path

#: Arten eingebundener Laufwerke, die fuer den Vergleich zaehlen - Netz und Storage Box.
NETWORK_FS = {"cifs", "smb3", "nfs", "nfs4", "fuse.sshfs", "sshfs", "davfs", "fuse.rclone"}
#: Lokale Platten (ohne Pseudo-Dateisysteme wie proc, tmpfs, overlay).
LOCAL_FS = {"ext4", "ext3", "xfs", "btrfs", "zfs", "apfs", "f2fs"}


def _meminfo() -> int | None:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    try:
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (ValueError, OSError, AttributeError):
        return None


def _cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def _os_name() -> str:
    try:
        for line in Path("/etc/os-release").read_text().splitlines():
            if line.startswith("PRETTY_NAME="):
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return f"{platform.system()} {platform.release()}"


def _mounts() -> list[tuple[str, str, str]]:
    """(Geraet, Pfad, Art) aus `/proc/mounts` - leer, wenn es das nicht gibt (macOS)."""
    try:
        lines = Path("/proc/mounts").read_text().splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        parts = line.split()
        if len(parts) >= 3:
            # Leerzeichen stehen in /proc/mounts als \040.
            out.append((parts[0], parts[1].replace("\\040", " "), parts[2]))
    return out


def _usage(path: str) -> dict | None:
    try:
        usage = shutil.disk_usage(path)
    except OSError:
        return None
    return {"size": usage.total, "used": usage.used}


def collect(libreworkspace: str | None = None) -> dict:
    """Die Angaben dieses Servers - fuer `manifest.json` und fuer den Vergleich beim Einspielen."""
    disks, network, seen = [], [], set()
    for device, path, kind in _mounts():
        if kind in NETWORK_FS:
            entry = {"path": path, "kind": kind, "source": device.split("@")[-1]}
            if usage := _usage(path):
                entry.update(usage)
            network.append(entry)
        elif kind in LOCAL_FS and device not in seen:
            seen.add(device)
            if usage := _usage(path):
                disks.append({"path": path, "kind": kind, **usage})
    if not disks and (usage := _usage("/")):
        disks.append({"path": "/", "kind": "", **usage})
    return {
        "hostname": socket.gethostname(),
        "os": _os_name(),
        "cpu": {"model": _cpu_model(), "cores": os.cpu_count() or 0},
        "memory": _meminfo(),
        "disks": disks,
        "mounts": network,
        "libreworkspace": libreworkspace,
    }


def _total(disks: list[dict], key: str) -> int:
    return sum(int(d.get(key) or 0) for d in disks)


def compare(old: dict, new: dict) -> list[dict]:
    """
    Zeile fuer Zeile alt ↔ neu. `worse` heisst: hier ist weniger oder etwas fehlt - die Oberflaeche
    faerbt es rot und verlangt vor dem Einspielen eine Bestaetigung.
    """
    rows = []

    def row(key: str, before, after, worse: bool) -> None:
        rows.append({"key": key, "old": before, "new": after, "worse": bool(worse)})

    old_cpu, new_cpu = old.get("cpu") or {}, new.get("cpu") or {}
    row("cpu", old_cpu.get("cores"), new_cpu.get("cores"),
        (new_cpu.get("cores") or 0) < (old_cpu.get("cores") or 0))
    row("memory", old.get("memory"), new.get("memory"), (new.get("memory") or 0) < (old.get("memory") or 0))

    old_disks, new_disks = old.get("disks") or [], new.get("disks") or []
    row("disk", _total(old_disks, "size"), _total(new_disks, "size"),
        _total(new_disks, "size") < _total(old_disks, "size"))
    # Passen die Daten ueberhaupt? Belegt war so viel - so viel ist hier frei.
    free = _total(new_disks, "size") - _total(new_disks, "used")
    row("space", _total(old_disks, "used"), free, free < _total(old_disks, "used"))

    here = {m.get("path") for m in new.get("mounts") or []}
    for mount in old.get("mounts") or []:
        row("mount", mount, mount if mount.get("path") in here else None, mount.get("path") not in here)

    row("libreworkspace", old.get("libreworkspace"), new.get("libreworkspace"),
        bool(old.get("libreworkspace")) and not new.get("libreworkspace"))
    row("hostname", old.get("hostname"), new.get("hostname"), False)
    row("os", old.get("os"), new.get("os"), False)
    return rows
