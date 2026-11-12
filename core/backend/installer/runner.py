"""
Installieren und Deinstallieren - Schritt fuer Schritt, mit Rueckweg.

Der laufende Server wird erst ganz am Ende angefasst. Alles davor geschieht
neben ihm: das Frontend wird nach `build/app-next` gebaut, die Migration und ein
Probestart (`manage.py check`) laufen in eigenen Prozessen, die das neue Produkt
laden. Scheitert irgendetwas davon, wird zurueckgerollt, und der Server hat
nichts davon gemerkt. Erst wenn alles steht, wird das neue Frontend
eingeschoben und der Neustart angefordert.

    Installieren:   pruefen → entpacken → bauen → eintragen → migrieren → probestart → neustart
    Aktualisieren:  pruefen → austauschen → bauen → migrieren → probestart → neustart
    Deinstallieren: pruefen → abschalten → [tabellen] → austragen → bauen → probestart → neustart

Ein Paket ist ein Modul (`module.json`) oder eine Erweiterung (`extension.json`,
Ziel `modules/<modul>/extensions/<name>/`). Eine Erweiterung ist installiert,
weil ihr Ordner da ist - sie braucht keinen Eintrag in `modules.json`.

Die Befehle (`npm run build`, `manage.py …`, der Neustart) kommen ueber den
`Context` herein, damit sich der Ablauf ohne sie pruefen laesst.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from core.backend.installer import jobs
from core.backend.installer.jobs import DONE, FAILED, RESTARTING, RUNNING, SKIPPED, Job, Step
from core.backend.installer.manifest import (
    ManifestError,
    Package,
    check_archive,
    check_bundled_extensions,
    check_extension_installable,
    check_installable,
    check_layout,
    read_package,
)
from core.backend.registry.state import ModuleState, read_state, write_state
from core.backend.i18n import tr

Runner = Callable[[list[str], dict], tuple[int, str]]


def run_command(cmd: list[str], env: dict) -> tuple[int, str]:
    """Einen Befehl ausfuehren; Rueckgabe Status und Ausgabe."""
    proc = subprocess.run(
        cmd, env={**os.environ, **env}, capture_output=True, text=True, timeout=15 * 60
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


@dataclass
class Context:
    data_dir: Path
    #: Die Wurzel des Repositorys - dort liegen `modules/` und `build/`.
    root: Path
    core_version: str
    #: Was gerade laeuft: Name -> Abhaengigkeiten.
    installed: dict[str, tuple[str, ...]]
    #: Wie `manage.py` aufgerufen wird, ohne Unterbefehl.
    manage: list[str]
    #: `None`: nicht bauen (Tests, oder ein Server ohne Node).
    build: list[str] | None
    restart: Callable[[], None]
    run: Runner = run_command
    #: Loescht die Einstellungen eines Moduls (beim Deinstallieren mit Tabellen).
    forget_settings: Callable[[str], None] = lambda name: None
    npm_packages: frozenset[str] = frozenset()
    #: Was laeuft, mit Version: Module beim Namen, Erweiterungen als `<modul>.<name>`.
    versions: dict[str, str] = field(default_factory=dict)
    #: Was das Produkt ausliefert (`Product.shipped`) - kommt nur mit dem Release, nie als Paket.
    builtin: frozenset[str] = frozenset()
    log: list[str] = field(default_factory=list)

    @property
    def modules_dir(self) -> Path:
        return self.root / "modules"

    @property
    def build_dir(self) -> Path:
        return self.root / "build" / "app"

    @property
    def next_build_dir(self) -> Path:
        return self.root / "build" / "app-next"

    @property
    def trash_dir(self) -> Path:
        path = self.data_dir / "trash"
        path.mkdir(parents=True, exist_ok=True)
        return path


INSTALL_STEPS = [
    ("pruefen", "Paket prüfen"),
    ("entpacken", "Entpacken"),
    ("bauen", "Oberfläche bauen"),
    ("eintragen", "Eintragen"),
    ("migrieren", "Tabellen anlegen"),
    ("probestart", "Probestart"),
    ("neustart", "Neu starten"),
]

UPDATE_STEPS = [
    ("pruefen", "Paket prüfen"),
    ("austauschen", "Austauschen"),
    ("bauen", "Oberfläche bauen"),
    ("migrieren", "Tabellen nachführen"),
    ("probestart", "Probestart"),
    ("neustart", "Neu starten"),
]

UNINSTALL_STEPS = [
    ("pruefen", "Prüfen"),
    ("abschalten", "Abschalten"),
    ("tabellen", "Tabellen löschen"),
    ("austragen", "Austragen"),
    ("bauen", "Oberfläche bauen"),
    ("probestart", "Probestart"),
    ("neustart", "Neu starten"),
]


def new_job(kind: str, module: str = "", options: dict | None = None) -> Job:
    steps = {"install": INSTALL_STEPS, "update": UPDATE_STEPS}.get(kind, UNINSTALL_STEPS)
    return Job(
        id=jobs.new_id(),
        kind=kind,
        module=module,
        steps=[Step(key, label) for key, label in steps],
        options=options or {},
    )


class StepFailed(Exception):
    pass


class _Run:
    """Ein Auftrag in Ausfuehrung: Schritte melden, Ausgabe sammeln, zurueckrollen."""

    def __init__(self, ctx: Context, job: Job):
        self.ctx, self.job = ctx, job
        self.undo: list[tuple[str, Callable[[], None]]] = []

    def save(self) -> None:
        jobs.save(self.ctx.data_dir, self.job)

    def step(self, key: str):
        run = self

        class _Step:
            def __enter__(self):
                run.job.step(key).state = RUNNING
                run.job.status = RUNNING
                run.save()

            def __exit__(self, exc_type, exc, tb):
                step = run.job.step(key)
                if exc is None:
                    step.state = DONE
                else:
                    step.state = FAILED
                    step.detail = str(exc)[-2000:]
                run.save()
                return False

        return _Step()

    def skip(self, key: str, detail: str = "") -> None:
        step = self.job.step(key)
        step.state, step.detail = SKIPPED, detail
        self.save()

    def command(self, cmd: list[str], env: dict | None = None, what: str = "") -> str:
        code, output = self.ctx.run(cmd, env or {})
        log = jobs.jobs_dir(self.ctx.data_dir) / f"{self.job.id}.log"
        with log.open("a", encoding="utf-8") as handle:
            handle.write(f"$ {' '.join(cmd)}\n{output}\n")
        if code != 0:
            tail = "\n".join(output.strip().splitlines()[-25:])
            raise StepFailed(f"{what or cmd[-1]} ist gescheitert:\n{tail}")
        return output

    def rollback(self) -> None:
        for label, action in reversed(self.undo):
            try:
                action()
            except Exception as exc:  # noqa: BLE001 - weiterrollen, aber melden
                self.job.error += f"\nZurückrollen „{label}“ gescheitert: {exc}"
        self.undo.clear()

    def fail(self, exc: Exception) -> None:
        self.job.error = str(exc)
        self.rollback()
        self.job.status = FAILED
        for step in self.job.steps:
            if step.state in ("pending",):
                step.state = SKIPPED
        self.save()


# --- Gemeinsame Bausteine ---------------------------------------------------


def _current_state(ctx: Context) -> ModuleState:
    return read_state(ctx.data_dir) or ModuleState(tuple(ctx.installed))


def _build(run: _Run) -> None:
    ctx = run.ctx
    if ctx.build is None:
        run.skip("bauen", "Kein Bauen eingestellt (MODULSTACK_BUILD_CMD leer).")
        return
    with run.step("bauen"):
        shutil.rmtree(ctx.next_build_dir, ignore_errors=True)
        run.undo.append(("Neubau", lambda: shutil.rmtree(ctx.next_build_dir, ignore_errors=True)))
        run.command(ctx.build, {"MODULSTACK_BUILD_DIR": str(ctx.next_build_dir)}, "Das Bauen")


def _probe(run: _Run) -> None:
    """Der neue Stand muss starten - geprueft in einem eigenen Prozess."""
    with run.step("probestart"):
        run.command([*run.ctx.manage, "check"], {}, "Der Probestart")


def _switch_and_restart(run: _Run) -> None:
    """Das neue Frontend einschieben und den Neustart anfordern - der Punkt ohne Rueckweg."""
    ctx = run.ctx
    if ctx.build is not None and ctx.next_build_dir.exists():
        previous = ctx.root / "build" / "app-prev"
        shutil.rmtree(previous, ignore_errors=True)
        if ctx.build_dir.exists():
            os.replace(ctx.build_dir, previous)
        os.replace(ctx.next_build_dir, ctx.build_dir)
    run.undo.clear()
    # Der Schritt bleibt „laeuft", bis der neue Server das Modul hat - fertig
    # meldet ihn `settle()` im neuen Prozess.
    run.job.step("neustart").state = RUNNING
    run.job.status = RESTARTING
    run.save()
    jobs.release(ctx.data_dir)
    ctx.restart()


# --- Installieren -----------------------------------------------------------


def install(ctx: Context, job: Job, package: Path) -> Job:
    run = _Run(ctx, job)
    try:
        with run.step("pruefen"):
            with zipfile.ZipFile(package) as archive:
                check_archive(archive, archive_bytes=package.stat().st_size)
                pkg = read_package(archive)
                job.module = pkg.id
                check_not_builtin(ctx, pkg)
                check_layout(archive, pkg)
                if pkg.kind == "module":
                    check_bundled_extensions(archive, pkg.spec.name, core_version=ctx.core_version,
                                             npm_packages=ctx.npm_packages)
            if pkg.kind == "extension":
                check_extension_installable(
                    pkg.spec, core_version=ctx.core_version, module_versions=_module_versions(ctx),
                    taken=_installed_extensions(ctx), npm_packages=ctx.npm_packages,
                )
                run.job.step("pruefen").detail = pkg.title
            else:
                spec = pkg.spec
                taken = set(ctx.installed) | {
                    p.name for p in ctx.modules_dir.iterdir() if p.is_dir()
                } | {
                    # Das Django-Label einer Erweiterung (`dashboard_zitat`) ist
                    # ebenso belegt - ein Modul dieses Namens bekaeme dasselbe.
                    f"{p.parent.parent.name}_{p.name}"
                    for p in ctx.modules_dir.glob("*/extensions/*") if p.is_dir()
                }
                check_installable(
                    spec,
                    core_version=ctx.core_version,
                    taken=taken,
                    installed=set(ctx.installed),
                    npm_packages=ctx.npm_packages,
                )
                run.job.step("pruefen").detail = f"{spec.label or spec.name} {spec.version}"

        if pkg.kind == "extension":
            _install_extension(run, package, pkg)
            return job

        target = ctx.modules_dir / spec.name
        with run.step("entpacken"):
            partial = ctx.modules_dir / f".{spec.name}.partial"
            shutil.rmtree(partial, ignore_errors=True)
            with zipfile.ZipFile(package) as archive:
                # Der Zielordner entsteht aus dem gepruefte Namen, nie aus einem
                # Pfad im Archiv; die Eintraege hat `check_archive` geprueft.
                archive.extractall(partial)
            os.replace(partial, target)
            run.undo.append(("Entpacken", lambda: _to_trash(ctx, target, "abgebrochen")))

        _build(run)

        before = _current_state(ctx)
        with run.step("eintragen"):
            write_state(
                ctx.data_dir,
                ModuleState((*before.modules, spec.name), before.disabled, before.removed - {spec.name}, before.enabled),
            )
            run.undo.append(("Eintragen", lambda: write_state(ctx.data_dir, before)))

        with run.step("migrieren"):
            run.command([*ctx.manage, "migrate", "--no-input"], {}, "Die Migration")
            # Rueckweg: die neuen Tabellen wieder weg, solange der Code noch da ist.
            run.undo.append(
                ("Migration", lambda: run.command([*ctx.manage, "migrate", spec.name, "zero", "--no-input"]))
            )

        _probe(run)
        _switch_and_restart(run)
        _remember(ctx, package, pkg, _origin(job))
    except (ManifestError, StepFailed, OSError, zipfile.BadZipFile) as exc:
        run.fail(exc)
    finally:
        package.unlink(missing_ok=True)
        if job.status == FAILED:
            jobs.release(ctx.data_dir)
    return job


def install_builtin(ctx: Context, job: Job) -> Job:
    """
    Ein eingebautes Modul wieder aufnehmen (Core 1.3.9): der Code liegt im Baum, es gibt kein Paket.
    Eintragen, bauen, migrieren, Probestart, Neustart - mit demselben Rueckweg wie beim Installieren.
    """
    from core.backend.registry.activation import read_module

    run = _Run(ctx, job)
    name = job.module
    try:
        with run.step("pruefen"):
            if name not in ctx.builtin:
                raise StepFailed(tr("{name} gehört nicht zur WebSuite.", name=repr(name)))
            if name in ctx.installed:
                raise StepFailed(tr("{name} ist schon eingerichtet.", name=repr(name)))
            try:
                spec = read_module(name, ctx.root)
            except Exception as exc:  # noqa: BLE001 - ActivationError und Lesefehler, als Satz
                raise StepFailed(str(exc)) from exc
            from core.backend.registry.activation import core_extension_ids, satisfies

            if not satisfies(ctx.core_version, spec.requires_core):
                raise StepFailed(tr("Das Modul verlangt den Core {requires_core}, hier läuft {core_version}.",
                                    requires_core=spec.requires_core, core_version=ctx.core_version))
            missing = [d for d in spec.depends_on if d not in ctx.installed and d not in core_extension_ids()]
            if missing:
                raise StepFailed(tr("Das Modul braucht {value} - erst das einrichten.", value=", ".join(missing)))
            run.job.step("pruefen").detail = f"{spec.label or spec.name} {spec.version}"
        run.skip("entpacken", "Der Code liegt im Baum der WebSuite.")
        _build(run)
        before = _current_state(ctx)
        with run.step("eintragen"):
            write_state(
                ctx.data_dir,
                ModuleState((*[m for m in before.modules if m != name], name), before.disabled - {name},
                            before.removed - {name}, before.enabled),
            )
            run.undo.append(("Eintragen", lambda: write_state(ctx.data_dir, before)))
        with run.step("migrieren"):
            run.command([*ctx.manage, "migrate", "--no-input"], {}, "Die Migration")
        _probe(run)
        _switch_and_restart(run)
    except (StepFailed, OSError) as exc:
        run.fail(exc)
    finally:
        if job.status == FAILED:
            jobs.release(ctx.data_dir)
    return job


def _remember(ctx: Context, package: Path, pkg, origin: dict | None = None) -> None:
    """Das Paket fuer das naechste Core-Update aufheben (`kept.py`) - scheitert das, bleibt es installiert."""
    from core.backend.installer import kept

    try:
        kept.remember(ctx.data_dir, package, pkg.id, pkg.spec.version, origin)
    except OSError:
        pass


def _origin(job: Job) -> dict | None:
    """Woher das Paket kam (`origin` des Auftrags, gesetzt von Store oder Hochladen)."""
    origin = job.options.get("origin")
    return origin if isinstance(origin, dict) else None


def check_not_builtin(ctx: Context, pkg: Package) -> None:
    """
    Der Baum gewinnt (Core 1.3.9, ein Repository): ein Modul, das das Produkt ausliefert, kommt nur mit
    dem Release - nie als Paket, aus keiner Quelle. Seine Erweiterungen ebenso; eigene werden ein eigenes
    Modul mit `depends_on` (`docs/konzept/eigene-app.md`).
    """
    if pkg.kind == "module" and pkg.spec.name in ctx.builtin:
        raise ManifestError(tr("{name} gehört zur WebSuite und kommt mit ihrem Update - ein Paket dieses "
                               "Namens wird nicht eingespielt.", name=repr(pkg.spec.name)))
    if pkg.kind == "extension" and pkg.spec.module in ctx.builtin:
        raise ManifestError(tr("{id} erweitert {module}, ein Modul der WebSuite - seine Erweiterungen kommen mit "
                               "der WebSuite. Eigenes als eigenes Modul mit depends_on.",
                               id=repr(pkg.spec.id), module=repr(pkg.spec.module)))


def _forget(ctx: Context, package_id: str) -> None:
    """Deinstalliert - nach dem naechsten Core-Update soll es nicht wiederkommen."""
    from core.backend.installer import kept

    try:
        kept.forget(ctx.data_dir, package_id)
    except OSError:
        pass


def _module_versions(ctx: Context) -> dict[str, str]:
    return {k: v for k, v in ctx.versions.items() if "." not in k}


def _installed_extensions(ctx: Context) -> set[str]:
    """Was auf der Platte liegt - installiert ist eine Erweiterung, weil ihr Ordner da ist."""
    return {
        f"{p.parent.parent.name}.{p.name}"
        for p in ctx.modules_dir.glob("*/extensions/*") if (p / "extension.json").is_file()
    }


def _keep_own_extensions(old: Path, new: Path) -> None:
    """
    Erweiterungen kommen mit ihrem Modul: was das Paket mitbringt, ersetzt die alte Fassung.
    Was nur hier liegt - etwa von Hand hochgeladen -, bleibt stehen. Ihr Schalter steht in
    `modules.json` und bleibt ohnehin.
    """
    new.mkdir(exist_ok=True)
    for entry in old.iterdir():
        if entry.name == "__pycache__" or (new / entry.name).exists():
            continue
        if entry.is_dir():
            shutil.copytree(entry, new / entry.name, ignore=shutil.ignore_patterns("__pycache__"))
        else:
            shutil.copy2(entry, new / entry.name)


def _folder(ctx: Context, pkg: Package) -> Path:
    if pkg.kind == "module":
        return ctx.modules_dir / pkg.spec.name
    return ctx.modules_dir / pkg.spec.module / "extensions" / pkg.spec.name


def _extract(run: _Run, package: Path, target: Path) -> Path:
    """Neben dem Ziel entpacken - der Name kommt aus dem geprueften Manifest, nie aus dem Archiv."""
    partial = target.parent / f".{target.name}.partial"
    shutil.rmtree(partial, ignore_errors=True)
    with zipfile.ZipFile(package) as archive:
        archive.extractall(partial)
    return partial


def _install_extension(run: _Run, package: Path, pkg: Package) -> None:
    ctx = run.ctx
    target = _folder(ctx, pkg)
    with run.step("entpacken"):
        target.parent.mkdir(parents=True, exist_ok=True)
        # Ein Python-Paket braucht `extensions/__init__.py`, damit das Backend
        # der Erweiterung importierbar ist.
        (target.parent / "__init__.py").touch(exist_ok=True)
        partial = _extract(run, package, target)
        os.replace(partial, target)
        run.undo.append(("Entpacken", lambda: _to_trash(ctx, target, "abgebrochen")))

    _build(run)
    run.skip("eintragen", "Eine Erweiterung ist installiert, weil ihr Ordner da ist.")
    with run.step("migrieren"):
        run.command([*ctx.manage, "migrate", "--no-input"], {}, "Die Migration")
    _probe(run)
    _switch_and_restart(run)
    _remember(ctx, package, pkg, _origin(run.job))


# --- Aktualisieren ------------------------------------------------------------


def update(ctx: Context, job: Job, package: Path) -> Job:
    """
    Eine neue Fassung eines installierten Moduls oder einer Erweiterung.

    Der alte Ordner wandert in den Papierkorb und ist der Rueckweg, bis der
    neue Stand gestartet ist. Die Erweiterungen kommen mit dem Modulpaket; nur von
    Hand hochgeladene bleiben stehen (`_keep_own_extensions`). Daten und Einstellungen
    bleiben; neue Migrationen laufen vorwaerts.
    """
    run = _Run(ctx, job)
    try:
        with run.step("pruefen"):
            with zipfile.ZipFile(package) as archive:
                check_archive(archive, archive_bytes=package.stat().st_size)
                pkg = read_package(archive)
                if job.module and job.module != pkg.id:
                    raise ManifestError(tr("Das Paket ist {id}, aktualisiert werden sollte {module}.", id=repr(pkg.id), module=repr(job.module)))
                job.module = pkg.id
                check_not_builtin(ctx, pkg)
                check_layout(archive, pkg)
                if pkg.kind == "module":
                    check_bundled_extensions(archive, pkg.spec.name, core_version=ctx.core_version,
                                             npm_packages=ctx.npm_packages)
            if pkg.kind == "extension":
                check_extension_installable(
                    pkg.spec, core_version=ctx.core_version, module_versions=_module_versions(ctx),
                    taken=_installed_extensions(ctx), npm_packages=ctx.npm_packages, update=True,
                )
            else:
                _check_module_update(ctx, pkg.spec)
            old = ctx.versions.get(pkg.id, "?")
            if old == pkg.spec.version:
                raise ManifestError(tr("{id} {old} ist schon installiert.", id=pkg.id, old=old))
            job.options["version"] = pkg.spec.version
            job.options["previous"] = old
            run.job.step("pruefen").detail = f"{pkg.title} (vorher {old})"

        target = _folder(ctx, pkg)
        with run.step("austauschen"):
            partial = _extract(run, package, target)
            if pkg.kind == "module" and (target / "extensions").is_dir():
                _keep_own_extensions(target / "extensions", partial / "extensions")
            backup = _to_trash(ctx, target, f"vor-{pkg.spec.version}")
            os.replace(partial, target)

            def restore():
                shutil.rmtree(target, ignore_errors=True)
                shutil.move(backup, target)

            run.undo.append(("Austauschen", restore))
            run.job.step("austauschen").detail = f"Die alte Fassung liegt im Papierkorb: trash/{backup.name}"

        _build(run)
        with run.step("migrieren"):
            run.command([*ctx.manage, "migrate", "--no-input"], {}, "Die Migration")
        _probe(run)
        _switch_and_restart(run)
        _remember(ctx, package, pkg, _origin(job))
    except (ManifestError, StepFailed, OSError, zipfile.BadZipFile) as exc:
        run.fail(exc)
    finally:
        package.unlink(missing_ok=True)
        if job.status == FAILED:
            jobs.release(ctx.data_dir)
    return job


def _check_module_update(ctx: Context, spec) -> None:
    from core.backend.registry.activation import core_extension_ids, satisfies

    if spec.name not in ctx.installed:
        raise ManifestError(tr("Das Modul {name} ist nicht installiert - nichts zu aktualisieren.", name=repr(spec.name)))
    if not satisfies(ctx.core_version, spec.requires_core):
        raise ManifestError(tr("{name} verlangt den Core {requires_core}, dieser ist {core_version}.", name=repr(spec.name), requires_core=spec.requires_core, core_version=ctx.core_version))
    missing = [d for d in spec.depends_on if d not in ctx.installed and d not in core_extension_ids()]
    if missing:
        raise ManifestError(tr("{name} braucht {missing} - das ist nicht installiert.", name=repr(spec.name), missing=', '.join(missing)))
    npm = sorted(set(spec.npm_dependencies) - set(ctx.npm_packages))
    if npm:
        raise ManifestError(tr("Dem Core fehlen npm-Pakete: {npm}.", npm=', '.join(npm)))


def _to_trash(ctx: Context, folder: Path, why: str) -> Path:
    target = ctx.trash_dir / f"{folder.name}-{why}-{time.strftime('%Y%m%d-%H%M%S')}"
    # `move`, nicht `os.replace`: der Papierkorb liegt im Datenordner, der Code daneben - im
    # Container (Volume /data) und mit eigener Platte fuer die Daten zwei Dateisysteme (EXDEV).
    shutil.move(folder, target)
    return target


# --- Deinstallieren ---------------------------------------------------------


def uninstall(ctx: Context, job: Job) -> Job:
    if "." in job.module:
        return _uninstall_extension(ctx, job)
    run = _Run(ctx, job)
    name = job.module
    drop = bool(job.options.get("drop_tables"))
    try:
        with run.step("pruefen"):
            if name not in ctx.installed:
                raise StepFailed(f"Das Modul {name!r} ist nicht installiert.")
            users = [m for m, deps in ctx.installed.items() if name in deps]
            if users:
                raise StepFailed(
                    f"{', '.join(map(repr, users))} braucht {name!r} - erst das deinstallieren."
                )

        state = _current_state(ctx)
        with run.step("abschalten"):
            write_state(ctx.data_dir, ModuleState(state.modules, state.disabled | {name}, state.removed, state.enabled))
            # Kein Rueckweg: abgeschaltet ist ein guter Zustand, wenn danach etwas scheitert.

        if drop:
            with run.step("tabellen"):
                run.command([*ctx.manage, "migrate", name, "zero", "--no-input"], {}, "Das Löschen der Tabellen")
                # Gehen die Inhalte, gehen ihre Dateien mit (Medien im Core, Core 1.3.11).
                run.command([*ctx.manage, "medien_entfernen", name], {}, "Das Löschen der Medien")
                ctx.forget_settings(name)
        else:
            run.skip("tabellen", "Die Tabellen bleiben - bei einer neuen Installation sind die Daten wieder da.")

        folder = ctx.modules_dir / name
        with run.step("austragen"):
            disabled_state = read_state(ctx.data_dir)
            write_state(
                ctx.data_dir,
                ModuleState(
                    tuple(m for m in state.modules if m != name),
                    frozenset(state.disabled - {name}),
                    state.removed | {name},
                    frozenset(e for e in state.enabled if e.split(".", 1)[0] != name),
                ),
            )
            run.undo.append(("Austragen", lambda: write_state(ctx.data_dir, disabled_state)))
            if name in ctx.builtin:
                # Der Code gehoert zum Release - er bleibt im Baum, „Einrichten“ nimmt ihn wieder auf.
                run.job.step("austragen").detail = "Der Code gehört zur WebSuite und bleibt im Baum."
            else:
                trashed = _to_trash(ctx, folder, "deinstalliert")
                run.job.step("austragen").detail = (
                    f"Der Ordner liegt im Papierkorb des Datenordners: trash/{trashed.name}"
                )
                run.undo.append(("Ordner", lambda: shutil.move(trashed, folder)))

        _build(run)
        _probe(run)
        _switch_and_restart(run)
        _forget(ctx, job.module)
    except (StepFailed, OSError) as exc:
        run.fail(exc)
    finally:
        if job.status == FAILED:
            jobs.release(ctx.data_dir)
    return job


def _uninstall_extension(ctx: Context, job: Job) -> Job:
    """Eine Erweiterung entfernen: abschalten, [Tabellen], Ordner in den Papierkorb."""
    run = _Run(ctx, job)
    ext_id = job.module
    module, name = ext_id.split(".", 1)
    folder = ctx.modules_dir / module / "extensions" / name
    drop = bool(job.options.get("drop_tables"))
    try:
        with run.step("pruefen"):
            if not (folder / "extension.json").is_file():
                raise StepFailed(f"Die Erweiterung {ext_id!r} ist nicht installiert.")

        state = _current_state(ctx)
        with run.step("abschalten"):
            write_state(ctx.data_dir, ModuleState(state.modules, state.disabled | {ext_id}, state.removed))

        if drop and (folder / "backend" / "apps.py").is_file():
            with run.step("tabellen"):
                run.command([*ctx.manage, "migrate", f"{module}_{name}", "zero", "--no-input"], {},
                            "Das Löschen der Tabellen")
                run.command([*ctx.manage, "medien_entfernen", ext_id], {}, "Das Löschen der Medien")
                ctx.forget_settings(ext_id)
        else:
            run.skip("tabellen", "Die Tabellen bleiben." if drop is False else "Die Erweiterung hat keine Tabellen.")

        with run.step("austragen"):
            trashed = _to_trash(ctx, folder, "deinstalliert")
            run.undo.append(("Ordner", lambda: shutil.move(trashed, folder)))
            # Ein Eintrag „abgeschaltet“ fuer etwas, das es nicht mehr gibt, waere nur Rauschen.
            write_state(ctx.data_dir, ModuleState(state.modules, frozenset(state.disabled - {ext_id}), state.removed))
            run.job.step("austragen").detail = f"Der Ordner liegt im Papierkorb des Datenordners: trash/{trashed.name}"

        _build(run)
        _probe(run)
        _switch_and_restart(run)
        _forget(ctx, job.module)
    except (StepFailed, OSError) as exc:
        run.fail(exc)
    finally:
        if job.status == FAILED:
            jobs.release(ctx.data_dir)
    return job


# --- Nach dem Neustart --------------------------------------------------------


def settle(job: Job, running: set[str] | frozenset[str] | dict[str, str]) -> Job:
    """
    Ist ein Auftrag, der auf den Neustart wartet, angekommen?

    Gefragt vom neuen Prozess (`GET /api/modules/jobs/<id>`): laeuft das Modul
    jetzt (installieren), nicht mehr (deinstallieren) oder in der neuen Fassung
    (aktualisieren), ist der Auftrag fertig. `running`: Name -> Version, oder
    nur die Namen.
    """
    if job.status != RESTARTING:
        return job
    if job.kind == "update":
        versions = running if isinstance(running, dict) else {}
        arrived = versions.get(job.module) == job.options.get("version")
    else:
        arrived = (job.module in running) == (job.kind == "install")
    if arrived:
        job.status = DONE
        job.step("neustart").state = DONE
    return job


def package_json_dependencies(root: Path) -> frozenset[str]:
    try:
        data = json.loads((root / "package.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return frozenset()
    return frozenset({*data.get("dependencies", {}), *data.get("devDependencies", {})})
