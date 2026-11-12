"""
Module verwalten: welche installiert sind, und sie ein- und ausschalten.

Lesen darf jedes angemeldete Konto - die Oberflaeche braucht die Liste, um
abgeschaltete Module auszublenden. Schalten nur ein Administrator (`is_staff`),
und nur mit Sitzung, nie mit einem API-Schluessel (`SESSION_ONLY` in
`access.py`).

Installieren und Deinstallieren laufen als Auftrag in einem eigenen Prozess
(`installer/runner.py`, `manage.py run_module_job`) und enden mit einem
Neustart; die Oberflaeche fragt den Auftrag ab. Schalten braucht keinen.
"""

import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from ninja import Body, File, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile
from core.backend.platform.uploads import upload_limit
from ninja.security import django_auth

from core.backend.installer import jobs, runner
from core.backend.platform import schedules
from core.backend.installer.manifest import MAX_ARCHIVE_BYTES

from core.backend.registry.access import AccessError, is_allowed, read_access, with_groups, write_access
from core.backend.registry.activation import CORE, core_extension_ids, installed_extensions
from core.backend.registry.state import (
    ModuleState,
    StateError,
    disabled_modules,
    effective_off,
    effective_modules,
    is_enabled,
    listed_extensions,
    read_state,
    with_enabled,
    write_state,
)
from core.backend.accounts.reauth import require_recent_login
from core.backend import i18n
from core.backend.i18n import tr

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Module verwalten darf nur ein Administrator."))


def current_state() -> ModuleState:
    """
    Die Datei - oder, solange es sie nicht gibt, der Stand beim Start.

    Die Datei nennt nicht immer alle Module: was das Produkt bringt und nie deinstalliert wurde,
    laeuft auch ohne Eintrag (`effective_modules`). Es gehoert in die Liste, sonst hiesse es beim
    Schalten „nicht installiert“, und ein Eintrag in `disabled` fiele beim Lesen wieder weg.
    """
    running = tuple(m.name for m in settings.PRODUCT.modules)
    state = read_state(settings.DATA_DIR)
    if state is None:
        return ModuleState(running, settings.PRODUCT.disabled)
    return ModuleState(effective_modules(running, state), state.disabled, state.removed, state.enabled)


def dependencies() -> dict[str, tuple[str, ...]]:
    """Wer was braucht - Module und, weil sie Erweiterungen des Core nennen koennen, auch Erweiterungen."""
    product = settings.PRODUCT
    return {**{m.name: m.depends_on for m in product.modules},
            **{e.id: e.depends_on for e in product.extensions if e.depends_on}}


def _extension(module: str, ext: dict, disabled) -> dict:
    """
    Eine Erweiterung mit Schalter. `missing`: weitere Module oder Erweiterungen des Core
    (`core.webhooks`) aus ihrem `depends_on`, die fehlen oder aus sind - dann ruht sie, und der
    Schalter sagt, was sie braucht.
    """
    active = {m.name for m in settings.PRODUCT.modules} | core_extension_ids()
    missing = [d for d in ext.get("depends_on", []) if d not in active or d in disabled]
    return {
        **ext,
        "missing": missing,
        "enabled": module not in disabled and ext["id"] not in disabled and not missing,
    }


def describe_all(user=None) -> list[dict]:
    # Aus ist auch eine Vorab-Funktion, die nicht eingeschaltet ist (`state.effective_off`).
    disabled = effective_off(settings.DATA_DIR)
    access = read_access_safe()
    deps = dependencies()
    return [
        {
            "name": spec.name,
            "label": spec.label or spec.name,
            "label_en": spec.label_en,
            "version": spec.version,
            "requires_core": spec.requires_core,
            "kind": spec.kind,
            "depends_on": list(spec.depends_on),
            "required_by": [other for other, uses in deps.items() if spec.name in uses and "." not in other],
            "permissions": list(spec.permissions),
            "enabled": spec.name not in disabled,
            # Freigabe je Gruppe (`registry/access.py`): leer = Vorgabe des Moduls (`access`),
            # `*` = alle, `@admin` = nur Administratoren.
            "groups": list(access.get(spec.name, ())),
            "access": spec.access,
            "allowed": user is None or is_allowed(user, spec.name),
            # Pflicht im Produkt (`required`) - laesst sich abschalten, nicht deinstallieren.
            "removable": spec.name not in settings.PRODUCT.required,
            "extensions": [_extension(spec.name, ext, disabled) for ext in listed_extensions(spec.name)],
            # Zeitplaene (`platform/schedules.py`) samt letztem Fehler - nur fuer Administratoren.
            "schedules": schedules.describe(spec.name) if user is None or user.is_staff else [],
        }
        for spec in settings.PRODUCT.modules
    ]


def describe_core() -> dict:
    """Die Erweiterungen des Core (`core/extensions/`, `core.<name>`) - schaltbar wie die der Module."""
    # Aus ist auch eine Vorab-Funktion, die nicht eingeschaltet ist (`state.effective_off`).
    disabled = effective_off(settings.DATA_DIR)
    return {"name": CORE, "extensions": [_extension(CORE, ext, disabled) for ext in listed_extensions(CORE)]}


def describe_product() -> dict:
    """Die Erweiterungen des Produkts (`products/<p>/extensions/`) - Pflicht, immer an, ohne Schalter."""
    product = settings.PRODUCT
    return {"name": product.name, "extensions": [
        {"id": e.id, "name": e.name, "label": e.label, "version": e.version, "enabled": True, "required": True}
        for e in product.extensions if e.scope == "product"
    ]}


@router.get("")
def list_modules(request):
    return {"modules": describe_all(request.user), "core": describe_core(), "product": describe_product(), "can_manage": bool(request.user.is_staff)}


@router.get("/enabled")
def enabled_ids(request):
    """
    Nur die Kennungen, die an sind - fuer die Huelle eines Portal-Kontos, das `/api/modules` nicht
    sehen darf (Versionen, Gruppen, Zeitplaene gehen Kunden nichts an). Ein Portal-Konto bekommt
    nur sein Portal und dessen Erweiterungen (`kundenportal`, `kundenportal.projekte`), sonst
    alles, was an und fuer das Konto freigegeben ist.
    """
    from .portal import portal_account, serves_portal

    ids = [e["id"] for e in describe_core()["extensions"] + describe_product()["extensions"] if e["enabled"]]
    for module in describe_all(request.user):
        if module["enabled"] and module["allowed"] is not False:
            ids += [module["name"], *(e["id"] for e in module["extensions"] if e["enabled"])]
    account = portal_account(request.user)
    if account is not None:
        # Dazu Erweiterungen anderer Module, die zu diesem Portal gehoeren (`serves_portal`, Core 1.3.8).
        ids = [i for i in ids if serves_portal(i, account.module)]
    return {"enabled": ids}


def read_access_safe() -> dict:
    try:
        return read_access(settings.DATA_DIR)
    except AccessError:
        return {}


@router.put("/{name}/groups")
def set_groups(request, name: str, body: dict = Body(...)):
    """Fuer welche Gruppen ein Modul freigegeben ist; leere Liste = fuer alle."""
    require_admin(request)
    if name not in {m.name for m in settings.PRODUCT.modules}:
        raise HttpError(404, tr("Das Modul {name} gibt es nicht.", name=repr(name)))
    groups = body.get("groups")
    if not isinstance(groups, list) or not all(isinstance(g, str) for g in groups):
        raise HttpError(400, tr("'groups' muss eine Liste von Gruppennamen sein."))
    write_access(settings.DATA_DIR, with_groups(read_access_safe(), name, groups))
    return {"modules": describe_all(request.user), "core": describe_core(), "product": describe_product(), "can_manage": True}


def switch(request, name: str, enabled: bool):
    require_admin(request)
    if name == CORE:
        raise HttpError(409, tr("Den Core schaltet man nicht ab - nur seine Erweiterungen."))
    try:
        state = with_enabled(current_state(), name, enabled, dependencies())
    except StateError as exc:
        raise HttpError(409, str(exc)) from exc
    write_state(settings.DATA_DIR, state)
    return {"modules": describe_all(request.user), "core": describe_core(), "product": describe_product(), "can_manage": True}


@router.get("/{name}/data")
def module_data(request, name: str):
    """Der Datenkatalog eines Moduls oder einer Erweiterung (`crm`, `crm.anrufe`) - nur Administratoren."""
    require_admin(request)
    from core.backend.platform.data_catalog import catalog

    return catalog(name)


@router.post("/{name}/enable")
def enable(request, name: str):
    return switch(request, name, True)


@router.post("/{name}/disable")
def disable(request, name: str):
    return switch(request, name, False)


def switch_extension(request, name: str, extension: str, enabled: bool):
    """Eine Erweiterung schalten - sie muss im Ordner ihres Moduls liegen."""
    require_admin(request)
    # Nur fuer die Demo (`demo_only`) gibt es ausserhalb der Demo nicht - auch nicht zum Schalten.
    found = next((e for e in listed_extensions(name) if e["name"] == extension), None)
    if found is None:
        raise HttpError(404, tr("Die Erweiterung {name}.{extension} ist nicht installiert.", name=name, extension=extension))
    if enabled:
        missing = _extension(name, found, disabled_modules(settings.DATA_DIR))["missing"]
        if missing:
            raise HttpError(409, tr("{name}.{extension} braucht {missing} - erst das installieren oder einschalten.", name=name, extension=extension, missing=', '.join(missing)))
    return switch(request, f"{name}.{extension}", enabled)


@router.post("/{name}/extensions/{extension}/enable")
def enable_extension(request, name: str, extension: str):
    return switch_extension(request, name, extension, True)


@router.post("/{name}/extensions/{extension}/disable")
def disable_extension(request, name: str, extension: str):
    return switch_extension(request, name, extension, False)


@router.post("/{name}/schedules/{schedule}/run")
def run_schedule(request, name: str, schedule: str):
    """„Jetzt ausfuehren“ - in einem eigenen Prozess; die Liste zeigt danach `running`."""
    require_admin(request)
    entry = schedules.find(schedule)
    if entry is None or entry.module.split(".", 1)[0] != name:
        raise HttpError(404, tr("Das Modul {name} hat keine Aufgabe {schedule}.", name=repr(name), schedule=repr(schedule)))
    if not is_enabled(entry.module):
        raise HttpError(409, tr("{module} ist abgeschaltet - die Aufgabe läuft erst wieder, wenn es an ist.", module=entry.module))
    if schedules.last_run(schedule).get("state") == "running":
        raise HttpError(409, tr("Die Aufgabe läuft schon."))
    schedules.launch(schedule, request.user.get_username())
    return {"modules": describe_all(request.user), "core": describe_core(), "product": describe_product(), "can_manage": True}


# --- Installieren und Deinstallieren -----------------------------------------


def start_job(job_id: str) -> None:
    """
    Den Auftrag in einem eigenen, losgeloesten Prozess starten.

    Losgeloest (`start_new_session`), damit er den Neustart des Servers
    ueberlebt, den er am Ende selbst anfordert. In Tests wird diese Funktion
    ersetzt und laeuft gleich hier.
    """
    root = Path(settings.REPO_ROOT)
    log = (jobs.jobs_dir(settings.DATA_DIR) / f"{job_id}.log").open("a", encoding="utf-8")
    subprocess.Popen(
        [sys.executable, str(root / "core" / "backend" / "manage.py"), "run_module_job", job_id],
        cwd=root,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        env={
            **os.environ,
            "MODULSTACK_DATA_DIR": str(settings.DATA_DIR),
            "MODULSTACK_PRODUCT": settings.PRODUCT.name,
            # Die Schritte und Fehler des Auftrags in der Sprache dessen, der ihn startet.
            "MODULSTACK_LANGUAGE": i18n.current(),
        },
    )


def describe_job(job: jobs.Job) -> dict:
    from core.backend.installer.django_context import running_versions

    return runner.settle(job, running_versions()).to_dict()


def begin(job: jobs.Job) -> None:
    try:
        jobs.acquire(settings.DATA_DIR, job.id)
    except jobs.JobError as exc:
        raise HttpError(409, str(exc)) from exc


def enqueue_package(kind: str, chunks, *, module: str = "", options: dict | None = None) -> dict:
    """
    Ein Paket als Auftrag einreihen - hochgeladen oder vom Store geladen.

    `kind` ist `install` oder `update`; `chunks` liefert die Bytes des Pakets.
    Der Store ruft das, nachdem er die Pruefsumme verglichen hat - der Rest
    (Pruefen, Entpacken, Bauen, Neustart) ist derselbe wie beim Hochladen.
    Wirft `HttpError(409)`, wenn schon ein Auftrag laeuft.
    """
    if kind not in ("install", "update"):
        raise ValueError(kind)
    job = runner.new_job(kind, module, options)
    begin(job)
    try:
        target = jobs.jobs_dir(settings.DATA_DIR) / f"{job.id}.zip"
        size = 0
        with target.open("wb") as out:
            for chunk in chunks:
                size += len(chunk)
                if size > MAX_ARCHIVE_BYTES:
                    raise HttpError(413, tr("Das Paket ist größer als {mb} MB.", mb=MAX_ARCHIVE_BYTES // (1024 * 1024)))
                out.write(chunk)
        jobs.save(settings.DATA_DIR, job)
        start_job(job.id)
    except Exception:
        jobs.release(settings.DATA_DIR)
        raise
    return describe_job(job)


@router.post("/install")
@upload_limit(MAX_ARCHIVE_BYTES)
def install(request, file: UploadedFile = File(...)):
    """Ein Modul oder eine Erweiterung hochladen - was es ist, sagt das Paket."""
    require_admin(request)
    require_recent_login(request)
    if file.size and file.size > MAX_ARCHIVE_BYTES:
        raise HttpError(413, tr("Das Paket ist größer als {mb} MB.", mb=MAX_ARCHIVE_BYTES // (1024 * 1024)))
    return enqueue_package("install", file.chunks(), options={"origin": {"kind": "upload"}})


def enqueue_builtin(name: str) -> dict:
    """
    Ein eingebautes Modul wieder einrichten (Core 1.3.9) - ohne Paket, der Code liegt im Baum. Prueft
    vorab, was die Oberflaeche sofort sagen kann; der Auftrag prueft es noch einmal.
    """
    if name not in settings.PRODUCT.shipped:
        raise HttpError(404, tr("{name} gehört nicht zur WebSuite.", name=repr(name)))
    if name in {m.name for m in settings.PRODUCT.modules}:
        raise HttpError(409, tr("{name} ist schon eingerichtet.", name=repr(name)))
    job = runner.new_job("install", name, {"builtin": True})
    begin(job)
    try:
        jobs.save(settings.DATA_DIR, job)
        start_job(job.id)
    except Exception:
        jobs.release(settings.DATA_DIR)
        raise
    return describe_job(job)


@router.post("/update")
@upload_limit(MAX_ARCHIVE_BYTES)
def update(request, file: UploadedFile = File(...)):
    """Eine neue Fassung eines installierten Moduls oder einer Erweiterung hochladen."""
    require_admin(request)
    require_recent_login(request)
    if file.size and file.size > MAX_ARCHIVE_BYTES:
        raise HttpError(413, tr("Das Paket ist größer als {mb} MB.", mb=MAX_ARCHIVE_BYTES // (1024 * 1024)))
    return enqueue_package("update", file.chunks(), options={"origin": {"kind": "upload"}})


@router.post("/{name}/extensions/{extension}/uninstall")
def uninstall_extension(request, name: str, extension: str, body: dict = Body(...)):
    """Wie beim Modul: wer die Tabellen loeschen will, tippt die Kennung (`<modul>.<name>`)."""
    require_admin(request)
    if name == CORE:
        raise HttpError(409, tr("Erweiterungen des Core kommen mit dem Core - ausschalten geht, deinstallieren nicht."))
    require_recent_login(request)
    ext_id = f"{name}.{extension}"
    if not any(e["name"] == extension for e in installed_extensions(name)):
        raise HttpError(404, tr("Die Erweiterung {ext_id} ist nicht installiert.", ext_id=ext_id))
    drop = bool(body.get("drop_tables"))
    if drop and body.get("confirm") != ext_id:
        raise HttpError(400, tr("Zum Löschen der Tabellen {ext_id} eintippen.", ext_id=repr(ext_id)))
    job = runner.new_job("uninstall", ext_id, {"drop_tables": drop})
    begin(job)
    try:
        jobs.save(settings.DATA_DIR, job)
        start_job(job.id)
    except Exception:
        jobs.release(settings.DATA_DIR)
        raise
    return describe_job(job)


@router.post("/{name}/uninstall")
def uninstall(request, name: str, body: dict = Body(...)):
    """
    `{"drop_tables": true, "confirm": "<name>"}` - wer die Tabellen loeschen
    will, tippt den Namen des Moduls. Geprueft hier, nicht nur im Dialog.
    """
    require_admin(request)
    require_recent_login(request)
    if name not in {m.name for m in settings.PRODUCT.modules}:
        raise HttpError(404, tr("Das Modul {name} ist nicht installiert.", name=repr(name)))
    if name in settings.PRODUCT.required:
        raise HttpError(409, tr("{name} gehört fest zu diesem Produkt und lässt sich nicht deinstallieren.", name=repr(name)))
    drop = bool(body.get("drop_tables"))
    if drop and body.get("confirm") != name:
        raise HttpError(400, tr("Zum Löschen der Tabellen den Namen {name} eintippen.", name=repr(name)))
    job = runner.new_job("uninstall", name, {"drop_tables": drop})
    begin(job)
    try:
        jobs.save(settings.DATA_DIR, job)
        start_job(job.id)
    except Exception:
        jobs.release(settings.DATA_DIR)
        raise
    return describe_job(job)


@router.get("/jobs/latest")
def latest_job(request):
    # Auftraege samt Fehlertexten gehoeren zur Verwaltung des Servers (Rechte normaler Benutzer).
    require_admin(request)
    job = jobs.latest(settings.DATA_DIR)
    return {"job": describe_job(job) if job else None}


@router.get("/jobs/{job_id}")
def job_status(request, job_id: str):
    require_admin(request)
    try:
        return describe_job(jobs.load(settings.DATA_DIR, job_id))
    except jobs.JobError as exc:
        raise HttpError(404, str(exc)) from exc
