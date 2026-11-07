"""Daten aus dem System fuer die Seite „Gesundheit“ (Server 0.1.5) - dieselben Quellen wie Cockpit.

Nur lesen, nie schreiben:

* ``disks()`` - SMART je Platte (``smartctl -j``), RAID (``/proc/mdstat``), LVM (``lvs`` als JSON).
* ``updates()`` - ausstehende Pakete aus ``apt list --upgradable`` (liest den Paket-Cache,
  aktualisiert ihn nicht); Sicherheitsupdates erkennt man an der Quelle ``…-security``.
* ``units()`` - fehlgeschlagene systemd-Units und die Timer mit letztem und naechstem Lauf.
* ``cockpit()`` - laeuft Cockpit (nur auf 127.0.0.1:9090) und PCP?

Jedes Programm ohne Shell, mit Frist und begrenzter Ausgabe. Fehlt ein Programm, heisst der
Abschnitt ``available: False`` - kein Fehler. Geraetenamen aus ``smartctl --scan`` werden
geprueft, bevor sie in einen Aufruf gehen; Texte gehen geschwaerzt hinaus (``redact.py``).
"""

import datetime
import json
import re
import shutil
import socket
import subprocess

from . import redact

TIMEOUT = 20
#: Mehr liest keine Auswertung - eine riesige Ausgabe wird abgeschnitten, nicht gelesen.
MAX_OUTPUT = 2 * 1024 * 1024
MAX_PACKAGES = 500
MAX_UNITS = 200
MDSTAT = "/proc/mdstat"
COCKPIT_PORT = 9090
PCP_UNITS = ("pmcd", "pmlogger", "pmproxy")

#: ``/dev/sda``, ``/dev/nvme0``, ``/dev/bus/0`` - nichts mit Leerzeichen, ``..`` oder Optionen.
DEVICE = re.compile(r"^/dev/[A-Za-z0-9][A-Za-z0-9/_-]{0,62}$")
DEVICE_TYPE = re.compile(r"^[a-z0-9][a-z0-9,_+-]{0,30}$")
#: SMART-Werte, die auf eine sterbende Platte deuten (ATA), mit ihrer Kennung.
ATA_BAD = {5: "reallocated", 187: "uncorrectable_reported", 197: "pending", 198: "offline_uncorrectable"}


def _run(args, timeout=TIMEOUT):
    """(Code, stdout) - stdout hoechstens ``MAX_OUTPUT``; ``(None, "")`` wenn es fehlt oder haengt."""
    if not shutil.which(args[0]):
        return None, ""
    try:
        done = subprocess.run(args, capture_output=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError):
        return None, ""
    out = (done.stdout or b"")[:MAX_OUTPUT].decode("utf-8", errors="replace")
    return done.returncode, out


def _json(text):
    try:
        return json.loads(text)
    except ValueError:
        return None


def _clean(value, limit=200) -> str:
    return redact.text(str(value or ""))[:limit]


# --------------------------------------------------------------------------- #
# Platten
# --------------------------------------------------------------------------- #


def smart_devices() -> list[tuple[str, str]] | None:
    """(Geraet, Typ) aus ``smartctl --scan-open -j`` - ``None`` ohne smartmontools."""
    code, out = _run(["smartctl", "--scan-open", "-j"])
    if code is None:
        return None
    data = _json(out)
    entries = data.get("devices") if isinstance(data, dict) else None
    found = []
    for entry in entries if isinstance(entries, list) else []:
        if not isinstance(entry, dict):
            continue
        name, kind = str(entry.get("name") or ""), str(entry.get("type") or "auto")
        if DEVICE.match(name) and ".." not in name and DEVICE_TYPE.match(kind):
            found.append((name, kind))
    return found[:32]


def smart_one(device: str, kind: str) -> dict:
    """Eine Platte. smartctl meldet Befunde als Bits im Rueckgabewert - gelesen wird trotzdem stdout."""
    _code, out = _run(["smartctl", "-j", "-H", "-i", "-A", "-d", kind, device])
    data = _json(out)
    if not isinstance(data, dict):
        return {"device": device, "state": "unknown", "detail": "keine lesbare Antwort"}
    status = data.get("smart_status") or {}
    passed = status.get("passed") if isinstance(status, dict) else None
    temperature = (data.get("temperature") or {}).get("current") if isinstance(data.get("temperature"), dict) else None
    problems = {}
    table = ((data.get("ata_smart_attributes") or {}).get("table") or []) if isinstance(data.get("ata_smart_attributes"), dict) else []
    for row in table if isinstance(table, list) else []:
        if not isinstance(row, dict):
            continue
        name = ATA_BAD.get(row.get("id"))
        raw = (row.get("raw") or {}).get("value") if isinstance(row.get("raw"), dict) else None
        if name and isinstance(raw, int) and raw > 0:
            problems[name] = raw
    nvme = data.get("nvme_smart_health_information_log")
    wear = None
    if isinstance(nvme, dict):
        for key in ("critical_warning", "media_errors"):
            if isinstance(nvme.get(key), int) and nvme[key] > 0:
                problems[key] = nvme[key]
        wear = nvme.get("percentage_used") if isinstance(nvme.get("percentage_used"), int) else None
    hours = (data.get("power_on_time") or {}).get("hours") if isinstance(data.get("power_on_time"), dict) else None
    if passed is False:
        state = "failed"
    elif problems or (wear is not None and wear >= 90):
        state = "warning"
    elif passed is True:
        state = "ok"
    else:
        state = "unknown"
    return {
        "device": device.removeprefix("/dev/"),
        "model": _clean(data.get("model_name") or data.get("model_family"), 80),
        "state": state,
        "temperature": temperature if isinstance(temperature, (int, float)) else None,
        "power_on_hours": hours if isinstance(hours, int) else None,
        "wear_percent": wear,
        "problems": problems,
        "capacity_bytes": (data.get("user_capacity") or {}).get("bytes") if isinstance(data.get("user_capacity"), dict) else None,
    }


def smart() -> dict:
    devices = smart_devices()
    if devices is None:
        return {"available": False, "disks": []}
    return {"available": True, "disks": [smart_one(name, kind) for name, kind in devices]}


def raid(text: str | None = None) -> dict:
    """Software-RAID aus ``/proc/mdstat``: je Feld Stufe, Platten, ``[UU]`` / ``[U_]``, Abgleich."""
    if text is None:
        try:
            with open(MDSTAT, encoding="utf-8", errors="replace") as handle:
                text = handle.read(MAX_OUTPUT)
        except OSError:
            return {"available": False, "arrays": []}
    arrays = []
    current = None
    for line in text.splitlines():
        head = re.match(r"^(md[0-9a-z_]+)\s*:\s*(\S+)\s+(?:\((?:auto-)?read-only\)\s+)?(\S+)?\s*(.*)$", line)
        if head:
            name, state, level, members = head.groups()
            current = {"name": name, "state": state, "level": level if level and level.startswith("raid") else "",
                       "devices": [re.sub(r"\[\d+\].*$", "", m) for m in members.split()][:32],
                       "health": "ok" if state == "active" else "warning", "status": "", "sync": ""}
            arrays.append(current)
            continue
        if current is None:
            continue
        bitmap = re.search(r"\[([U_]+)\]", line)
        if bitmap:
            current["status"] = bitmap.group(1)
            if "_" in bitmap.group(1):
                current["health"] = "failed"
        sync = re.search(r"(recovery|resync|reshape|check)\s*=\s*([\d.]+%)", line)
        if sync:
            current["sync"] = f"{sync.group(1)} {sync.group(2)}"
            if current["health"] == "ok":
                current["health"] = "warning"
    return {"available": True, "arrays": arrays[:32]}


def lvm() -> dict:
    """Logische Volumes - Zustand aus ``lv_attr`` (Stelle 5 aktiv, Stelle 9 Gesundheit)."""
    code, out = _run(["lvs", "--reportformat", "json", "--units", "b", "--nosuffix",
                      "-o", "lv_name,vg_name,lv_attr,lv_size,data_percent"])
    if code is None:
        return {"available": False, "volumes": []}
    data = _json(out)
    rows = []
    try:
        rows = data["report"][0]["lv"]
    except (TypeError, KeyError, IndexError):
        rows = []
    volumes = []
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        attr = str(row.get("lv_attr") or "")
        active = len(attr) > 4 and attr[4] == "a"
        healthy = len(attr) < 9 or attr[8] in ("-", " ")
        try:
            size = int(float(row.get("lv_size") or 0))
        except ValueError:
            size = None
        try:
            used = float(row["data_percent"]) if row.get("data_percent") not in (None, "") else None
        except (TypeError, ValueError):
            used = None
        volumes.append({
            "name": _clean(row.get("lv_name"), 80), "group": _clean(row.get("vg_name"), 80), "attr": attr[:10],
            "size_bytes": size, "data_percent": used,
            "health": "ok" if active and healthy else ("failed" if not healthy else "warning"),
        })
    return {"available": True, "volumes": volumes[:64]}


# --------------------------------------------------------------------------- #
# Updates
# --------------------------------------------------------------------------- #

_UPGRADABLE = re.compile(r"^([a-z0-9][a-z0-9+.:-]*)/(\S+)\s+(\S+)\s+(\S+)(?:\s+\[[^\]]*?:\s*([^\]]+)\])?")


def parse_upgradable(text: str) -> list[dict]:
    packages = []
    for line in text.splitlines():
        found = _UPGRADABLE.match(line.strip())
        if not found:
            continue
        name, suites, new, _arch, old = found.groups()
        packages.append({
            "name": name[:100], "version": new[:80], "from": (old or "").strip()[:80],
            "security": "-security" in suites or "/updates" in suites,
        })
    return packages


def updates() -> dict:
    code, out = _run(["apt", "list", "--upgradable"], timeout=60)
    if code is None or code != 0:
        return {"available": False, "packages": [], "count": None, "security": None, "truncated": False}
    packages = parse_upgradable(out)
    packages.sort(key=lambda p: (not p["security"], p["name"]))
    return {
        "available": True,
        "count": len(packages),
        "security": sum(1 for p in packages if p["security"]),
        "packages": packages[:MAX_PACKAGES],
        "truncated": len(packages) > MAX_PACKAGES,
    }


# --------------------------------------------------------------------------- #
# Dienste und Timer
# --------------------------------------------------------------------------- #


def _usec(value) -> str | None:
    """Mikrosekunden seit 1970 (systemd JSON) als ISO-Zeit."""
    if not isinstance(value, (int, float)) or value <= 0:
        return None
    try:
        moment = datetime.datetime.fromtimestamp(value / 1_000_000, datetime.timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def failed_units() -> dict:
    code, out = _run(["systemctl", "list-units", "--failed", "--all", "--output=json", "--no-pager", "--plain"])
    if code is None:
        return {"available": False, "units": []}
    data = _json(out)
    if not isinstance(data, list):
        return {"available": False, "units": []}
    units = [{
        "unit": _clean(row.get("unit"), 120), "description": _clean(row.get("description"), 160),
        "active": _clean(row.get("active"), 20), "sub": _clean(row.get("sub"), 20),
    } for row in data if isinstance(row, dict)]
    return {"available": True, "units": units[:MAX_UNITS]}


def timers() -> dict:
    code, out = _run(["systemctl", "list-timers", "--all", "--output=json", "--no-pager"])
    if code is None:
        return {"available": False, "timers": []}
    data = _json(out)
    if not isinstance(data, list):
        return {"available": False, "timers": []}
    rows = [{
        "unit": _clean(row.get("unit"), 120), "activates": _clean(row.get("activates"), 120),
        "next": _usec(row.get("next")), "last": _usec(row.get("last")),
    } for row in data if isinstance(row, dict)]
    rows.sort(key=lambda r: (r["next"] is None, r["next"] or ""))
    return {"available": True, "timers": rows[:MAX_UNITS]}


def units() -> dict:
    return {"failed": failed_units(), "timers": timers()}


# --------------------------------------------------------------------------- #
# Cockpit und PCP
# --------------------------------------------------------------------------- #


def unit_states(names) -> dict:
    """{unit: aktiv?} aus einem ``systemctl show``; Units, die es nicht gibt, fehlen."""
    code, out = _run(["systemctl", "show", "-p", "Id,LoadState,ActiveState", *names])
    states = {}
    for block in (out or "").split("\n\n") if code is not None else []:
        props = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
        unit = props.get("Id", "")
        if unit and props.get("LoadState") == "loaded":
            states[unit.removesuffix(".service")] = props.get("ActiveState") == "active"
    return states


def port_open(port: int, host: str = "127.0.0.1", timeout: float = 2.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def cockpit() -> dict:
    states = unit_states(["cockpit.socket", *PCP_UNITS])
    installed = "cockpit.socket" in states
    return {
        "installed": installed,
        "active": bool(states.get("cockpit.socket")),
        "listening": installed and port_open(COCKPIT_PORT),
        "pcp": {name: states.get(name) for name in PCP_UNITS},
    }


def system() -> dict:
    return {
        "checked_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "smart": smart(),
        "raid": raid(),
        "lvm": lvm(),
        "updates": updates(),
        "units": units(),
        "cockpit": cockpit(),
    }
