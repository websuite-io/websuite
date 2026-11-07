"""System metrics for the portal footer bar.

Deliberately NOT AllowAny. Upstream's /api/status/ is AllowAny and returns the
server IP, OS version, installed modules and open health issues -- fine while
the broken ApiKeyAuthentication made it unreachable anonymously, but not once
that is fixed. This endpoint requires a session and returns only what the
footer renders.

CPU and disk figures are computed here rather than taken from
unix/unix_scripts/utils.py, because both upstream helpers are wrong for this
purpose:

  * get_cpu_usage() returns the one-minute load average divided by the core
    count. That lags by up to a minute and can exceed 100%; it is not the share
    of busy CPU time.
  * get_disks_stats() reads df in 1 KiB blocks and divides by 1_000_000, which
    is neither GiB nor GB -- about 5% off (74186752 KiB is reported as "74G"
    where df -h says 71G and the decimal figure is 76.0 GB).

RAM still comes from utils.get_ram_usage(); that one is correct.
"""

import math
import os
import time

from django.core.cache import cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

CACHE_KEY = "websuite_footer_status"
CACHE_SECONDS = 10

CPU_SAMPLE_KEY = "websuite_cpu_sample"
CPU_SAMPLE_TTL = 120
CPU_FALLBACK_INTERVAL = 0.1

GIB = 1024**3
MIN_DISK_BYTES = 2.5 * GIB

# Pseudo and virtual filesystems that do not represent storage.
IGNORED_FSTYPES = {
    "autofs", "binfmt_misc", "bpf", "cgroup", "cgroup2", "configfs", "debugfs",
    "devpts", "devtmpfs", "efivarfs", "fusectl", "hugetlbfs", "mqueue",
    "overlay", "proc", "pstore", "ramfs", "securityfs", "squashfs", "sysfs",
    "tmpfs", "tracefs",
}


def _to_float(value, default=0.0):
    """utils.get_ram_usage() returns a German decimal comma ('0,68')."""
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return default


# --------------------------------------------------------------------------- #
# CPU
# --------------------------------------------------------------------------- #

def _read_cpu_sample():
    """Cumulative jiffies from the aggregate 'cpu' line of /proc/stat.

    Returns (total, idle_all). guest and guest_nice are already counted inside
    user and nice, so only the first eight fields are summed.
    """
    with open("/proc/stat", "r") as handle:
        for line in handle:
            if line.startswith("cpu "):
                fields = [int(v) for v in line.split()[1:9]]
                idle_all = fields[3] + fields[4]  # idle + iowait
                return sum(fields), idle_all
    raise OSError("no 'cpu' line in /proc/stat")


def _percent_between(previous, current):
    """Busy share between two samples, or None if the pair is unusable."""
    delta_total = current[0] - previous[0]
    delta_idle = current[1] - previous[1]

    # Counter reset (container restart, wraparound) or no elapsed ticks.
    if delta_total <= 0 or delta_idle < 0:
        return None

    busy = delta_total - delta_idle
    return max(0, min(100, round(busy / delta_total * 100)))


def _cpu_percent():
    """Utilisation since the previous collection.

    The footer polls every 15 s and this payload is cached for 10 s, so the
    previous sample is roughly 10-15 s old -- a meaningful average, and the
    request never has to sleep. Only the very first call falls back to two
    samples 100 ms apart so the bar is not empty on first render.
    """
    try:
        current = _read_cpu_sample()
    except OSError:
        return None

    previous = cache.get(CPU_SAMPLE_KEY)
    cache.set(CPU_SAMPLE_KEY, current, CPU_SAMPLE_TTL)

    if previous is not None:
        percent = _percent_between(previous, current)
        if percent is not None:
            return percent

    try:
        time.sleep(CPU_FALLBACK_INTERVAL)
        later = _read_cpu_sample()
    except OSError:
        return None

    cache.set(CPU_SAMPLE_KEY, later, CPU_SAMPLE_TTL)
    return _percent_between(current, later)


# --------------------------------------------------------------------------- #
# Disks
# --------------------------------------------------------------------------- #

def _mounts():
    """Real storage mounts from /proc/mounts, deduplicated per device."""
    seen = {}
    try:
        with open("/proc/mounts", "r") as handle:
            lines = handle.readlines()
    except OSError:
        return []

    for line in lines:
        parts = line.split()
        if len(parts) < 3:
            continue
        device, mountpoint, fstype = parts[0], parts[1].replace("\\040", " "), parts[2]

        if fstype in IGNORED_FSTYPES or fstype.startswith("fuse"):
            continue
        if not device.startswith("/"):
            continue
        # Bind mounts repeat the device; keep the shortest mountpoint.
        if device in seen and len(seen[device]) <= len(mountpoint):
            continue
        seen[device] = mountpoint

    return sorted(seen.items(), key=lambda item: item[1])


def _disk_stats(device, mountpoint):
    try:
        vfs = os.statvfs(mountpoint)
    except OSError:
        return None

    total = vfs.f_blocks * vfs.f_frsize
    if total < MIN_DISK_BYTES:
        return None

    avail = vfs.f_bavail * vfs.f_frsize          # what unprivileged users get
    used = (vfs.f_blocks - vfs.f_bfree) * vfs.f_frsize
    denominator = used + avail                   # df computes its percentage this way

    return {
        "name": device.replace("/dev/", ""),
        "mountpoint": mountpoint,
        "used_bytes": used,
        "total_bytes": total,
        "used_gib": round(used / GIB, 1),
        "total_gib": round(total / GIB, 1),
        # df rounds this up rather than to nearest; match it so the number
        # agrees with what an admin sees on the shell.
        "used_percent": math.ceil(used / denominator * 100) if denominator else 0,
    }


def _disks():
    stats = (_disk_stats(device, mountpoint) for device, mountpoint in _mounts())
    return [entry for entry in stats if entry is not None]


# --------------------------------------------------------------------------- #

def _collect():
    payload = {"cpu_percent": _cpu_percent(), "ram": None, "disks": _disks()}

    try:
        from unix.unix_scripts import utils

        ram = utils.get_ram_usage()
        payload["ram"] = {
            "percent": ram.get("ram_percent"),
            "used_gib": round(_to_float(ram.get("ram_usage")), 1),
            "total_gib": round(_to_float(ram.get("total_ram")), 1),
        }
    except Exception:
        pass

    payload["primary_disk"] = next(
        (d for d in payload["disks"] if d["mountpoint"] == "/"),
        payload["disks"][0] if payload["disks"] else None,
    )
    return payload


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def status(request):
    payload = cache.get(CACHE_KEY)
    if payload is None:
        payload = _collect()
        cache.set(CACHE_KEY, payload, CACHE_SECONDS)
    # Ob Aufgaben überhaupt ausgeführt werden - für einen Hinweis in der Oberfläche.
    from . import queue_health

    return Response({**payload, "tasks": queue_health.state()})
