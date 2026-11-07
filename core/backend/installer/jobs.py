"""
Auftraege des Installers - als Dateien, nicht als Tabelle.

Ein Auftrag (installieren, deinstallieren) laeuft in einem eigenen Prozess und
ueberlebt den Neustart des Servers, den er selbst ausloest. Eine Zeile in der
Datenbank waere waehrenddessen nicht immer erreichbar (Migrationen), eine Datei
in `DATA_DIR/jobs/` schon. Die Oberflaeche fragt sie ab.

    DATA_DIR/jobs/<id>.json   Zustand und Schritte
    DATA_DIR/jobs/<id>.zip    das hochgeladene Paket (nur beim Installieren)
    DATA_DIR/jobs/<id>.log    was die Befehle ausgegeben haben
    DATA_DIR/jobs/.lock       solange ein Auftrag laeuft - es gibt nur einen

Ohne Django, damit der Ablauf ohne Server pruefbar bleibt.
"""

from __future__ import annotations

import json
import os
import secrets
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from core.backend.i18n import tr

#: Ein Schritt bleibt so, bis er beginnt.
PENDING, RUNNING, DONE, FAILED, SKIPPED = "pending", "running", "done", "failed", "skipped"

#: Zustand des ganzen Auftrags. `restarting`: alles erledigt, der Server startet
#: neu - fertig ist es, wenn der neue Prozess das Modul geladen (oder nicht mehr
#: geladen) hat.
QUEUED, RESTARTING = "queued", "restarting"

#: Ein Lock, der aelter ist, gehoert einem abgestuerzten Auftrag.
STALE_LOCK_SECONDS = 30 * 60


class JobError(RuntimeError):
    """Ein Satz fuer die Oberflaeche."""


@dataclass
class Step:
    key: str
    label: str
    state: str = PENDING
    detail: str = ""


@dataclass
class Job:
    id: str
    kind: str  # install | uninstall
    module: str = ""
    status: str = QUEUED
    steps: list[Step] = field(default_factory=list)
    error: str = ""
    options: dict = field(default_factory=dict)
    created: float = field(default_factory=time.time)

    def step(self, key: str) -> Step:
        return next(s for s in self.steps if s.key == key)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Job":
        steps = [Step(**s) for s in data.pop("steps", [])]
        return cls(steps=steps, **data)


def jobs_dir(data_dir: Path) -> Path:
    path = Path(data_dir) / "jobs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def new_id() -> str:
    return time.strftime("%Y%m%d-%H%M%S-") + secrets.token_hex(3)


def save(data_dir: Path, job: Job) -> None:
    path = jobs_dir(data_dir) / f"{job.id}.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(job.to_dict(), ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def load(data_dir: Path, job_id: str) -> Job:
    if not job_id.replace("-", "").isalnum():
        raise JobError(tr("Unbekannter Auftrag."))
    path = jobs_dir(data_dir) / f"{job_id}.json"
    try:
        return Job.from_dict(json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        raise JobError(tr("Unbekannter Auftrag.")) from None


def latest(data_dir: Path) -> Job | None:
    """Der juengste Auftrag - damit eine neu geladene Seite einen laufenden wiederfindet."""
    files = sorted(jobs_dir(data_dir).glob("*.json"))
    return load(data_dir, files[-1].stem) if files else None


# --- Nur einer zur Zeit ------------------------------------------------------


def lock_path(data_dir: Path) -> Path:
    return jobs_dir(data_dir) / ".lock"


def acquire(data_dir: Path, job_id: str) -> None:
    """
    Den Lock nehmen - oder `JobError`, wenn schon ein Auftrag laeuft.

    `O_EXCL`, damit zwei gleichzeitige Klicks nicht beide durchkommen. Ein Lock
    eines abgestuerzten Auftrags verfaellt nach einer halben Stunde.
    """
    path = lock_path(data_dir)
    try:
        if time.time() - path.stat().st_mtime > STALE_LOCK_SECONDS:
            path.unlink()
    except FileNotFoundError:
        pass
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise JobError(tr("Es läuft schon eine Installation oder Deinstallation.")) from None
    with os.fdopen(fd, "w") as handle:
        handle.write(job_id)


def release(data_dir: Path) -> None:
    try:
        lock_path(data_dir).unlink()
    except FileNotFoundError:
        pass


def busy(data_dir: Path) -> bool:
    path = lock_path(data_dir)
    return path.exists() and time.time() - path.stat().st_mtime <= STALE_LOCK_SECONDS
