"""Die Borg-Sicherung von Libre Workspace - lesen, einhängen, durchsuchen, zurückholen.

Libre Workspace sichert jede Nacht mit ``do_backup.sh`` in ein Borg-Repository
(``BORG_REPOSITORY`` in ``/etc/libre-workspace/libre-workspace.conf``). Hier steht,
was die Seite „Sicherungen“ in der WebSuite braucht. Libre Workspace bleibt
unverändert; seine Funktionen (Verlauf, „erneut sichern“) werden aufgerufen.

- **Zugangsdaten** liest die Erweiterung wie ``do_backup.sh``: die Datei wird von
  der Shell eingelesen (``source``), damit ein ``$`` in der Passphrase genauso
  ankommt. Sie verlassen den Server nie; nach außen geht nur der Name des Ziels.
- **Einhängen:** das ganze Repository mit ``borg mount`` unter ``MOUNT_DIR`` - jedes
  Archiv ist darin ein Ordner. Ein eingehängtes Repository ist gesperrt; darum
  hängt ``cleanup_idle()`` nach ``IDLE_SECONDS`` ohne Zugriff wieder aus (Timer der
  Erweiterung), und vor jeder nächtlichen Sicherung hängt der Abschnitt der
  WebSuite in ``stop_additional_services.sh`` aus.
- **Pfade** gelten nur innerhalb eines Archivs; ``..``, absolute Pfade und
  Verweise nach außen werden abgelehnt.
- **Zurückholen** legt neben das Original (``<name>-wiederhergestellt-<datum>``),
  wenn dort schon etwas liegt, und liest Nextcloud danach neu ein.
"""

from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import time
import uuid
from datetime import datetime
from pathlib import Path

CONF = Path(os.environ.get("MODULSTACK_LW_CONF", "/etc/libre-workspace/libre-workspace.conf"))
PORTAL_DATA = Path(os.environ.get("MODULSTACK_LW_PORTAL_DATA", "/var/lib/libre-workspace/portal"))
STATE_DIR = Path(os.environ.get("MODULSTACK_BACKUP_STATE", "/run/libre-workspace-modulstack/backup"))
MOUNT_DIR = STATE_DIR / "repo"
BORG = os.environ.get("MODULSTACK_BORG", "borg")
IDLE_SECONDS = 10 * 60
MOUNT_WAIT = 60
SEARCH_LIMIT = 300
SEARCH_SECONDS = 90
#: Wohin zurückgeholt werden darf - nichts unter /etc, /usr, /root, /boot.
RESTORE_ROOTS = ("data", "home", "var/www", "var/lib", "srv", "opt")
#: Die Wurzel, unter der zurückgeholt wird - nur in Tests nicht ``/``.
ROOT = Path(os.environ.get("MODULSTACK_RESTORE_ROOT", "/"))
ARCHIVE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:+-]{0,199}$")
#: Meldungen von Borg, die keine gescheiterte Sicherung bedeuten - Libre Workspace zaehlt jede Zeile
#: im Protokoll als Fehler. Eine Datei, die sich waehrend der Sicherung aendert (etwa die Platte einer
#: laufenden VM), ein zweiter Lauf am selben Tag.
WARNINGS = (
    re.compile(r"file changed while we backed it up"),
    re.compile(r"Archive .* already exists"),
    re.compile(r"Permission denied: 'Nextcloud'"),
)
KEYS = ("BORG_REPOSITORY", "BORG_ENCRYPTION", "BORG_PASSPHRASE", "REMOTEPATH", "BORG_BACKUP_TIME")


class BackupError(Exception):
    """Mit ``code`` für die Oberfläche (übersetzt dort) und einem Text für den Notfall."""

    def __init__(self, code: str, detail: str, status: int = 400):
        super().__init__(detail)
        self.code = code
        self.detail = detail
        self.status = status


# --- Einstellungen ---------------------------------------------------------------


def settings() -> dict[str, str]:
    """Die Werte aus der Einstellungsdatei, eingelesen von der Shell wie in do_backup.sh."""
    if not CONF.is_file():
        return {}
    script = 'set -a; . "$1" >/dev/null 2>&1; set +a; for k in ' + " ".join(KEYS) + '; do printf "%s=%s\\0" "$k" "${!k}"; done'
    out = subprocess.run(["bash", "-c", script, "_", str(CONF)], capture_output=True, timeout=10).stdout
    values = {}
    for part in out.split(b"\0"):
        if b"=" in part:
            key, value = part.split(b"=", 1)
            values[key.decode()] = value.decode("utf-8", "replace")
    return values


def target_label(repository: str) -> str:
    """Wohin gesichert wird - ohne Benutzer und Pfad: ``u123456.your-storagebox.de``."""
    match = re.match(r"^ssh://(?:[^@/]+@)?([^:/]+)", repository or "")
    if match:
        return match.group(1)
    return "lokal" if repository else ""


def borg_env(values: dict[str, str]) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("BORG_")}
    env["BORG_REPO"] = values.get("BORG_REPOSITORY", "")
    env["BORG_RSH"] = "ssh -o StrictHostKeyChecking=accept-new -o BatchMode=yes"
    env["BORG_RELOCATED_REPO_ACCESS_IS_OK"] = "yes"
    if values.get("BORG_ENCRYPTION", "").lower() == "true":
        env["BORG_PASSPHRASE"] = values.get("BORG_PASSPHRASE", "")
    else:
        env["BORG_UNKNOWN_UNENCRYPTED_REPO_ACCESS_IS_OK"] = "yes"
    return env


def _borg_args(values: dict[str, str], *args: str) -> list[str]:
    remote = values.get("REMOTEPATH", "")
    return [BORG, *args[:1], *(["--remote-path", remote] if remote else []), *args[1:]]


def _failure(stderr: str) -> BackupError:
    text = (stderr or "").strip()
    if "lock" in text.lower() and ("timeout" in text.lower() or "failed to create/acquire" in text.lower()):
        return BackupError("locked", "Das Repository ist gesperrt - läuft gerade eine Sicherung?", 409)
    if "passphrase" in text.lower():
        return BackupError("passphrase", "Die Passphrase passt nicht zum Repository.", 502)
    if "Connection" in text or "ssh:" in text or "Remote:" in text:
        return BackupError("unreachable", "Das Ziel der Sicherung antwortet nicht.", 502)
    return BackupError("borg_failed", text.splitlines()[-1][:300] if text else "Borg ist gescheitert.", 502)


def run_borg(values: dict[str, str], *args: str, timeout: int = 120) -> str:
    if not values.get("BORG_REPOSITORY"):
        raise BackupError("not_configured", "In Libre Workspace ist keine Sicherung eingerichtet.", 409)
    try:
        result = subprocess.run(
            _borg_args(values, *args), env=borg_env(values), capture_output=True, text=True, timeout=timeout
        )
    except subprocess.TimeoutExpired as exc:
        raise BackupError("timeout", "Borg hat zu lange gebraucht.", 504) from exc
    except FileNotFoundError as exc:
        raise BackupError("no_borg", "Borg ist auf diesem Server nicht installiert.", 500) from exc
    if result.returncode not in (0, 1):  # 1: Warnung (etwa „Datei geändert“) - Ergebnis brauchbar
        raise _failure(result.stderr)
    return result.stdout


# --- Übersicht -------------------------------------------------------------------


def overview() -> dict:
    """Läufe, Zustand und Ziel - ohne Borg zu fragen, also schnell."""
    import unix.unix_scripts.utils as lw_utils

    values = settings()
    runs = []
    if (PORTAL_DATA / "history").is_dir():
        for run in lw_utils.get_last_n_backups(14):
            lines = [line.rstrip("\n") for line in run.get("content", []) if line.strip()]
            runs.append({"date": run["date"], "status": run_status(lines), "errors": lines[:20]})
    return {
        "configured": bool(values.get("BORG_REPOSITORY")),
        "enabled": not (PORTAL_DATA / "backup_disabled").exists(),
        "running": bool(lw_utils.is_backup_running()),
        "target": target_label(values.get("BORG_REPOSITORY", "")),
        "encrypted": values.get("BORG_ENCRYPTION", "").lower() == "true",
        "time": values.get("BORG_BACKUP_TIME", ""),
        "runs": runs,
        "mounted": is_mounted(),
    }


def run_status(lines: list[str]) -> str:
    """`success` ohne Meldungen, `warning` nur mit harmlosen (``WARNINGS``), sonst `error`."""
    if not lines:
        return "success"
    if all(any(p.search(line) for p in WARNINGS) for line in lines):
        return "warning"
    return "error"


def start_backup() -> None:
    """Wie „erneut sichern“ im Portal - über die Warteschlange von Libre Workspace."""
    import unix.unix_scripts.unix as lw_unix
    import unix.unix_scripts.utils as lw_utils

    if lw_utils.is_backup_running():
        raise BackupError("running", "Es läuft schon eine Sicherung.", 409)
    if not settings().get("BORG_REPOSITORY"):
        raise BackupError("not_configured", "In Libre Workspace ist keine Sicherung eingerichtet.", 409)
    unmount()  # sonst wäre das Repository gesperrt
    lw_unix.retry_backup()


_archive_cache: tuple[float, list[dict]] | None = None


def archives(fresh: bool = False) -> list[dict]:
    """Die Archive, neueste zuerst: ``{name, time}``. Eine Minute zwischengespeichert."""
    global _archive_cache
    if not fresh and _archive_cache and time.time() - _archive_cache[0] < 60:
        return _archive_cache[1]
    data = json.loads(run_borg(settings(), "list", "--json") or "{}")
    items = [{"name": a["name"], "time": a.get("start") or a.get("time", "")} for a in data.get("archives", [])]
    # Neueste zuerst - nach dem Datum im Namen (`2026-10-19-data`), dann nach der Zeit.
    items.sort(key=lambda a: (a["name"][:10], a["time"], a["name"]), reverse=True)
    _archive_cache = (time.time(), items)
    return items


def check_archive(name: str) -> str:
    if not ARCHIVE.match(name or ""):
        raise BackupError("bad_archive", "Unbekanntes Archiv.", 404)
    return name


# --- Einhängen -------------------------------------------------------------------


def is_mounted() -> bool:
    return os.path.ismount(MOUNT_DIR)


def _touch() -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    (STATE_DIR / "last-access").write_text(str(time.time()))


def mount() -> None:
    """Das Repository einhängen (einmal für alle Archive) - wartet höchstens ``MOUNT_WAIT``."""
    _touch()
    if is_mounted():
        return
    values = settings()
    MOUNT_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    run_borg(values, "mount", "-o", "ro", values.get("BORG_REPOSITORY", ""), str(MOUNT_DIR), timeout=MOUNT_WAIT)
    for _ in range(MOUNT_WAIT * 2):
        if is_mounted():
            return
        time.sleep(0.5)
    raise BackupError("mount_failed", "Die Sicherung ließ sich nicht einhängen.", 502)


def unmount() -> bool:
    if not is_mounted():
        return False
    result = subprocess.run([BORG, "umount", str(MOUNT_DIR)], capture_output=True, text=True, timeout=60)
    if result.returncode != 0 and is_mounted():
        subprocess.run(["umount", "-l", str(MOUNT_DIR)], capture_output=True, timeout=30)
    return True


def cleanup_idle(now: float | None = None) -> bool:
    """Aushängen nach ``IDLE_SECONDS`` ohne Zugriff - für den Timer der Erweiterung."""
    if not is_mounted():
        return False
    try:
        last = float((STATE_DIR / "last-access").read_text())
    except (OSError, ValueError):
        last = 0.0
    if (now or time.time()) - last < IDLE_SECONDS:
        return False
    return unmount()


# --- Pfade -----------------------------------------------------------------------


def clean_path(path: str) -> str:
    """Ein Pfad im Archiv, ohne führenden ``/``: ``data/nextcloud/anna/files``."""
    parts = [p for p in (path or "").replace("\\", "/").split("/") if p not in ("", ".")]
    if any(p == ".." for p in parts) or any("\0" in p for p in parts):
        raise BackupError("bad_path", "Ungültiger Pfad.", 400)
    return "/".join(parts)


def inside(archive: str, path: str) -> Path:
    """Der Ort im eingehängten Archiv - ohne einem Verweis nach außen zu folgen."""
    root = MOUNT_DIR / check_archive(archive)
    target = root / clean_path(path) if path else root
    current = root
    for part in target.relative_to(root).parts:
        current = current / part
        if current.is_symlink():
            raise BackupError("symlink", "Verweise werden nicht verfolgt.", 400)
    if not target.exists():
        raise BackupError("not_found", "Gibt es in diesem Archiv nicht.", 404)
    return target


def _entry(path: Path, rel: str) -> dict:
    info = path.lstat()
    kind = "link" if path.is_symlink() else "dir" if path.is_dir() else "file"
    return {"name": path.name, "path": rel, "type": kind, "size": info.st_size if kind == "file" else None,
            "mtime": datetime.fromtimestamp(info.st_mtime).isoformat(timespec="seconds")}


def browse(archive: str, path: str = "") -> dict:
    mount()
    rel = clean_path(path)
    folder = inside(archive, rel)
    if not folder.is_dir():
        raise BackupError("not_a_folder", "Das ist kein Ordner.", 400)
    entries = []
    with os.scandir(folder) as it:
        for item in it:
            entries.append(_entry(Path(item.path), f"{rel}/{item.name}" if rel else item.name))
    entries.sort(key=lambda e: (e["type"] != "dir", e["name"].lower()))
    return {"archive": archive, "path": rel, "entries": entries}


def open_file(archive: str, path: str) -> Path:
    mount()
    target = inside(archive, path)
    if not (target.is_file() or target.is_dir()):
        raise BackupError("not_found", "Gibt es in diesem Archiv nicht.", 404)
    return target


# --- Suchen ----------------------------------------------------------------------


def search(archive: str, query: str) -> dict:
    """Dateinamen in einem Archiv - mit ``borg list``, ohne Einhängen. Höchstens ``SEARCH_LIMIT``."""
    check_archive(archive)
    needle = (query or "").strip().lower()
    if len(needle) < 2:
        raise BackupError("query_short", "Mindestens zwei Zeichen.", 400)
    values = settings()
    _touch()
    args = _borg_args(values, "list", "--format", "{type}\t{size}\t{mtime:%Y-%m-%dT%H:%M:%S}\t{path}{NL}",
                      f"{values.get('BORG_REPOSITORY', '')}::{archive}")
    proc = subprocess.Popen(args, env=borg_env(values), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    hits, complete, started = [], True, time.time()
    try:
        for line in proc.stdout:
            kind, size, mtime, path = (line.rstrip("\n").split("\t", 3) + ["", "", "", ""])[:4]
            if needle in path.rsplit("/", 1)[-1].lower():
                hits.append({"path": path, "name": path.rsplit("/", 1)[-1],
                             "type": {"d": "dir", "l": "link"}.get(kind, "file"),
                             "size": int(size) if kind == "-" and size.isdigit() else None, "mtime": mtime})
                if len(hits) >= SEARCH_LIMIT:
                    complete = False
                    break
            if time.time() - started > SEARCH_SECONDS:
                complete = False
                break
    finally:
        if proc.poll() is None:
            proc.send_signal(signal.SIGTERM)
        try:
            _, err = proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
            err = ""
    if complete and proc.returncode not in (0, 1):
        raise _failure(err)
    return {"archive": archive, "query": query, "hits": hits, "complete": complete}


# --- Zurückholen -----------------------------------------------------------------


def restore_target(path: str, today: str | None = None) -> tuple[Path, bool]:
    """Wohin zurückgeholt wird: an den alten Ort - oder daneben, wenn dort schon etwas liegt."""
    rel = clean_path(path)
    if not any(rel == root or rel.startswith(root + "/") for root in RESTORE_ROOTS) or rel in RESTORE_ROOTS:
        raise BackupError("restore_forbidden", "Hierhin wird nicht zurückgeholt.", 403)
    original = ROOT / rel
    if not original.exists() and not original.is_symlink():
        return original, False
    stamp = today or datetime.now().strftime("%Y-%m-%d")
    stem, dot, ext = original.name.partition(".") if original.is_file() and not original.name.startswith(".") else (original.name, "", "")
    for n in range(1, 100):
        suffix = f"-wiederhergestellt-{stamp}" + (f"-{n}" if n > 1 else "")
        candidate = original.with_name(f"{stem}{suffix}{dot}{ext}")
        if not candidate.exists():
            return candidate, True
    raise BackupError("restore_exists", "Zu viele frühere Kopien an diesem Ort.", 409)


def nextcloud_scan_path(target: Path) -> str | None:
    """Liegt das Ziel im Datenordner von Nextcloud? Dann der Pfad für ``occ files:scan``."""
    occ = Path("/var/www/nextcloud/occ")
    if not occ.is_file():
        return None
    result = subprocess.run(["sudo", "-u", "www-data", "php", str(occ), "config:system:get", "datadirectory"],
                            capture_output=True, text=True, timeout=60)
    datadir = result.stdout.strip()
    if result.returncode != 0 or not datadir:
        return None
    try:
        rel = target.relative_to(datadir)
    except ValueError:
        return None
    parts = rel.parts
    if len(parts) >= 2 and parts[1] == "files":
        return "/".join(parts[:-1] if target.is_file() else parts) or None
    return None


def jobs_dir() -> Path:
    path = STATE_DIR / "jobs"
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return path


def start_restore(archive: str, path: str) -> dict:
    """Kopiert im Hintergrund (``cp -a``: Besitzer und Rechte bleiben) und meldet den Auftrag."""
    source = open_file(archive, path)
    target, beside = restore_target(path)
    job = uuid.uuid4().hex[:12]
    folder = jobs_dir()
    record = {"id": job, "archive": archive, "path": clean_path(path), "target": str(target), "beside": beside,
              "state": "running", "started": time.time()}
    (folder / f"{job}.json").write_text(json.dumps(record))
    script = (
        'set -o pipefail; mkdir -p "$(dirname "$2")" && cp -a -- "$1" "$2" 2>"$3.err"; rc=$?; '
        'if [ $rc -eq 0 ] && [ -n "$4" ]; then sudo -u www-data php /var/www/nextcloud/occ files:scan --path="$4" '
        '>/dev/null 2>>"$3.err" || true; fi; echo $rc >"$3.done"'
    )
    # Erst nach dem Kopieren weiss man, wohin Nextcloud schauen muss - darum vorher bestimmt.
    try:
        probe = nextcloud_scan_path(target)
        scan = probe or ""
    except Exception:  # Nextcloud ist kein Muss
        scan = ""
    subprocess.Popen(["bash", "-c", script, "_", str(source), str(target), str(folder / job), scan],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    _touch()
    return {**record, "nextcloud": bool(scan)}


def restore_status(job: str) -> dict:
    if not re.fullmatch(r"[0-9a-f]{12}", job or ""):
        raise BackupError("not_found", "Unbekannter Auftrag.", 404)
    folder = jobs_dir()
    try:
        record = json.loads((folder / f"{job}.json").read_text())
    except (OSError, ValueError) as exc:
        raise BackupError("not_found", "Unbekannter Auftrag.", 404) from exc
    done = folder / f"{job}.done"
    if done.exists():
        rc = done.read_text().strip()
        error = (folder / f"{job}.err").read_text(errors="replace").strip() if (folder / f"{job}.err").exists() else ""
        record["state"] = "done" if rc == "0" else "failed"
        record["error"] = "" if rc == "0" else (error.splitlines()[-1][:300] if error else f"cp endete mit {rc}")
    else:
        _touch()  # solange kopiert wird, bleibt das Archiv eingehängt
    return record


def remove_old_jobs(max_age: float = 86400) -> None:
    folder = STATE_DIR / "jobs"
    if not folder.is_dir():
        return
    for item in folder.iterdir():
        try:
            if time.time() - item.stat().st_mtime > max_age:
                item.unlink()
        except OSError:
            pass

