"""
Bausteine im Kunden-Portal (`kundenportal.bausteine` 0.1) - „Fragen für Sie“.

**Team** (`/api/kundenportal-bausteine`, nur Sitzung): an einem Baustein „Im Portal freigeben“ - alle
Fragen oder nur bestimmte; erneut freigeben (wartet wieder auf den Kunden) oder die Freigabe beenden. Wer
den Baustein im Team aendern darf, darf ihn freigeben - dieselbe Pruefung wie `/api/db`
(`team_asset(…, write=True)` des Anbieters in `projekte.bausteine`).

**Kunden** (`/api/portal/bausteine`, Portal-Konten): jede Anfrage beginnt mit `portal_scope` - Organisation,
Unternehmen und Rechte des Zugangs. Sichtbar ist ein freigegebener Baustein seiner Organisation und seines
Unternehmens, wenn der Zugang alle Projekte sieht oder das Projekt, in dem der Baustein entstand (ohne
Projekt: nur wer alle sieht - wie Anliegen ohne Projekt). Alles andere ist 404, nie 403.

- Lesen und schreiben nur die **freigegebenen Fragen** (`portal.py` in `projekte.bausteine` filtert);
  Antworten des Teams in anderen Feldern bleiben verborgen und unveraendert.
- Schreiben nur mit Schreibrecht (`require_write`, nicht „nur lesen“, nicht die Kundenansicht) und nur,
  solange die Freigabe auf den Kunden wartet. „An das Team senden“ verlangt die freigegebenen Pflichtfragen
  und setzt nur den Stand der Freigabe - **fertig** setzt den Baustein nur das Team. Das Team bekommt eine
  Meldung in der Glocke (wer freigab).
- Dateien mit den Grenzen des Portals: Bytes je Tag (`limit_upload_bytes`, gezaehlt ueber
  `register_upload_bytes`), Downloads je Stunde (`limit_downloads`); Typ am Inhalt, nie als Seite
  (`serve_attachment`). Entfernen nur eigene.

Ist `projekte.bausteine` aus, gibt es keinen Anbieter - alles hier antwortet 404 („aus heisst aus“); ist
diese Erweiterung aus, sperrt der Core ihre Router.
"""

from __future__ import annotations

import json
from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from ninja import Body, File, Form, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja.security import django_auth

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.platform.event_log import record
from core.backend.platform.uploads import upload_limit
from modules.kundenportal.public import limit_downloads, limit_upload_bytes, portal_scope
from modules.projekte.public import AssetNotFound, asset_portal, serve_attachment

from .models import AssetRelease

MODULE = "kundenportal.bausteine"
#: Was das Team in der Kundenansicht braucht, um dieselben Fragen zu sehen.
SEES = {"preview_modules": ("projekte",)}
#: Wie bei den Bausteinen im Team: hoechstens 20 MB je Datei, 10 Dateien auf einmal.
MAX_PER_REQUEST = 10
MAX_REQUEST_BYTES = 20 * 1024 * 1024 * MAX_PER_REQUEST
UPLOADED = "kundenportal.bausteine.uploaded"

portal_router = Router(auth=django_auth)
team_router = Router(auth=django_auth)


def _provider():
    provider = asset_portal()
    if provider is None:
        raise HttpError(404, tr("Diese Fragen gibt es nicht."))
    return provider


def _file_url(asset_id: str):
    return lambda file_id: f"/api/portal/bausteine/{asset_id}/files/{file_id}"


# --- Team --------------------------------------------------------------------------------------------


def _team_asset(request, asset_id: str, *, write: bool = False) -> dict:
    try:
        return _provider().team_asset(request.user, asset_id, write=write)
    except AssetNotFound as error:
        raise HttpError(404, tr("Diesen Baustein gibt es nicht.")) from error


def release_out(release: AssetRelease | None) -> dict | None:
    if release is None:
        return None
    by = release.released_by
    return {"question_ids": release.question_ids, "state": release.state,
            "released_at": release.released_at.isoformat(),
            "released_by": (by.get_full_name() or by.get_username()) if by is not None else "",
            "sent_at": release.sent_at.isoformat() if release.sent_at else None}


def clean_question_ids(value, questions: list[dict]):
    """`None` (alle) oder eine nicht leere Liste von Fragen, die es an der Art gibt - sonst ein Fehler (400)."""
    if value is None:
        return None
    known = [q["id"] for q in questions]
    if not isinstance(value, list) or not all(isinstance(q, str) for q in value):
        raise HttpError(400, tr("Die Fragen sind eine Liste."))
    wanted = set(value)
    if not wanted:
        raise HttpError(400, tr("Wählen Sie mindestens eine Frage."))
    if not wanted <= set(known):
        raise HttpError(400, tr("Diese Frage gibt es nicht."))
    return [q for q in known if q in wanted]


@team_router.get("/assets/{asset_id}")
def team_release(request, asset_id: str):
    asset = _team_asset(request, asset_id)
    return {"release": release_out(AssetRelease.objects.filter(asset_id=asset["id"]).first())}


@team_router.put("/assets/{asset_id}")
def release(request, asset_id: str, body: dict = Body(...)):
    """`{"question_ids": null | [...]}` - freigeben oder erneut freigeben; der Stand wartet wieder auf den Kunden."""
    asset = _team_asset(request, asset_id, write=True)
    question_ids = clean_question_ids(body.get("question_ids"), asset["questions"])
    with transaction.atomic():
        found, _ = AssetRelease.objects.select_for_update().get_or_create(
            asset_id=asset["id"], defaults={"released_at": timezone.now()})
        found.question_ids = question_ids
        found.state = AssetRelease.WAITING
        found.released_by = request.user
        found.released_at = timezone.now()
        found.sent_at = None
        found.sent_by = None
        found.save()
    record("kundenportal.bausteine.released", source="kundenportal", subject_type="crm.organization",
           subject_id=asset["organization_id"], actor=request.user, company=asset["company_id"],
           properties={"asset_id": asset["id"], "questions": len(question_ids) if question_ids is not None else None})
    return {"release": release_out(found), "mailed": mail_released(asset, request.user)}


#: Bremse fuer die Mail an die Kunden: je Baustein hoechstens eine Runde in `MAIL_WINDOW` (wer kurz hintereinander
#: die Auswahl aendert, schickt nicht jedes Mal), je Konto im Team hoechstens `MAIL_PER_USER` Runden.
MAIL_WINDOW = timedelta(hours=1)
MAIL_PER_USER = 30


def mail_released(asset: dict, user) -> int:
    """
    Die Kunden erfahren per Mail von neuen Fragen - an die Zugaenge der Organisation, die den Baustein sehen
    und die Mail nicht abgeschaltet haben (`mail_customers` des Portals, Art `kundenportal.bausteine`). Nur der
    Name der Art und der Link, keine Fragen und keine Antworten. Gibt zurueck, an wie viele Zugaenge sie ging.
    """
    from core.backend.accounts import throttle
    from modules.kundenportal.public import mail_customers

    if throttle.too_often(f"kundenportal-bausteine-mail:{asset['id']}", 1, MAIL_WINDOW):
        return 0
    if throttle.too_often(f"kundenportal-bausteine-mail-user:{user.pk}", MAIL_PER_USER, MAIL_WINDOW):
        return 0
    provider = _provider()
    name = asset["name"]

    def sees(scope) -> bool:
        return _sees(scope, provider, asset["id"])

    return mail_customers(asset["organization_id"], asset["company_id"], kind=MODULE,
                          path=f"/kundenportal/fragen/{asset['id']}", sees=sees,
                          subject=lambda: tr("Fragen für Sie: {name}", name=name),
                          text=lambda: tr("das Team bittet Sie um Antworten zu „{name}“. Sie finden die Fragen im "
                                          "Kunden-Portal unter „Fragen für Sie“.", name=name))


@team_router.delete("/assets/{asset_id}")
def end_release(request, asset_id: str):
    asset = _team_asset(request, asset_id, write=True)
    deleted, _ = AssetRelease.objects.filter(asset_id=asset["id"]).delete()
    return {"deleted": deleted}


#: Hoechstens so viele Bausteine je Abfrage des Stands - die Liste fragt alle, die sie zeigt, auf einmal.
MAX_STATES = 500


@team_router.get("/states")
def team_states(request, ids: str = ""):
    """
    Der Stand der Freigaben vieler Bausteine auf einmal (`ids` mit Komma getrennt) - fuer den Punkt in der Liste
    der Bausteine und an der Karte der Organisation im CRM. Nur Bausteine, die das Konto im Team sieht (dieselbe
    Pruefung wie `/api/db`); ohne Freigabe fehlt der Baustein in der Antwort.
    """
    wanted = list(dict.fromkeys(part.strip() for part in ids.split(",") if part.strip()))
    if len(wanted) > MAX_STATES:
        raise HttpError(400, tr("Höchstens {count} Bausteine auf einmal.", count=MAX_STATES))
    visible = _provider().team_visible(request.user, wanted)
    return {"states": {r.asset_id: {"state": r.state, "released_at": r.released_at.isoformat(),
                                    "sent_at": r.sent_at.isoformat() if r.sent_at else None}
                       for r in AssetRelease.objects.filter(asset_id__in=list(visible))}}


# --- Kunden ------------------------------------------------------------------------------------------


def _sees(scope, provider, asset_id: str) -> bool:
    """Gehoert der Baustein zur Organisation und zum Unternehmen, und sieht der Zugang sein Projekt?"""
    try:
        project = provider.customer_project(scope.organization_id, scope.company_id, asset_id)
    except AssetNotFound:
        return False
    return scope.all_projects or (project is not None and scope.allows_project(project))


def visible_releases(scope) -> list[AssetRelease]:
    """Die Freigaben, die dieser Zugang sieht - leer ohne `projekte.bausteine`."""
    provider = asset_portal()
    if provider is None:
        return []
    projects = provider.customer_assets(scope.organization_id, scope.company_id)
    return [r for r in AssetRelease.objects.filter(asset_id__in=list(projects))
            if scope.all_projects or (projects[r.asset_id] is not None and scope.allows_project(projects[r.asset_id]))]


def _release(scope, asset_id: str, *, write: bool = False):
    provider = _provider()
    found = AssetRelease.objects.filter(asset_id=str(asset_id)).first()
    if found is None or not _sees(scope, provider, found.asset_id):
        raise HttpError(404, tr("Diese Fragen gibt es nicht."))
    if write:
        scope.require_write()
        if found.state != AssetRelease.WAITING:
            raise HttpError(409, tr("Diese Fragen sind schon beim Team. Ändern kann sie erst wieder, wer sie erneut freigibt."))
    return provider, found


def _view(scope, provider, release: AssetRelease, user) -> dict:
    view = provider.customer_view(scope.organization_id, scope.company_id, release.asset_id, release.question_ids,
                                  file_url=_file_url(release.asset_id), user=None if scope.preview else user)
    return {**view, "state": release.state, "released_at": release.released_at.isoformat(),
            "sent_at": release.sent_at.isoformat() if release.sent_at else None}


@portal_router.get("")
def list_questions(request):
    """Die freigegebenen Bausteine - wartende zuerst, je mit Fortschritt; ohne Fragen und Antworten."""
    scope = portal_scope(request, **SEES)
    provider = asset_portal()
    out = []
    for found in visible_releases(scope):
        try:
            view = _view(scope, provider, found, request.user)
        except AssetNotFound:
            continue
        out.append({key: view[key] for key in ("id", "name", "state", "progress", "released_at", "sent_at", "project_id")})
    out.sort(key=lambda r: (r["state"] != AssetRelease.WAITING, r["released_at"]), reverse=False)
    return {"items": out}


@portal_router.get("/{asset_id}")
def get_questions(request, asset_id: str):
    scope = portal_scope(request, **SEES)
    provider, found = _release(scope, asset_id)
    try:
        return _view(scope, provider, found, request.user)
    except AssetNotFound as error:
        raise HttpError(404, tr("Diese Fragen gibt es nicht.")) from error


@portal_router.put("/{asset_id}")
def save_answers(request, asset_id: str, body: dict = Body(...)):
    """`{"answers": {frage: antwort}}` - nur freigegebene Felder; andere Kennungen fallen weg."""
    scope = portal_scope(request, **SEES)
    provider, found = _release(scope, asset_id, write=True)
    try:
        provider.customer_save(scope.organization_id, scope.company_id, found.asset_id, found.question_ids,
                               body.get("answers"), request.user)
        return _view(scope, provider, found, request.user)
    except AssetNotFound as error:
        raise HttpError(404, tr("Diese Fragen gibt es nicht.")) from error
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error


@portal_router.post("/{asset_id}/send")
def send(request, asset_id: str):
    """An das Team senden - nur mit allen freigegebenen Pflichtfragen. Setzt nie den Baustein fertig."""
    scope = portal_scope(request, **SEES)
    provider, found = _release(scope, asset_id, write=True)
    try:
        missing = provider.customer_missing(scope.organization_id, scope.company_id, found.asset_id, found.question_ids)
    except AssetNotFound as error:
        raise HttpError(404, tr("Diese Fragen gibt es nicht.")) from error
    if missing:
        raise HttpError(400, tr("Noch offen: {questions}.", questions=", ".join(missing)))
    with transaction.atomic():
        updated = AssetRelease.objects.filter(pk=found.pk, state=AssetRelease.WAITING).update(
            state=AssetRelease.SENT, sent_at=timezone.now(), sent_by=request.user)
    if not updated:
        raise HttpError(409, tr("Diese Fragen sind schon beim Team. Ändern kann sie erst wieder, wer sie erneut freigibt."))
    found.refresh_from_db()
    view = _view(scope, provider, found, request.user)
    _notify_team(found, view["name"], scope)
    record("kundenportal.bausteine.sent", source="kundenportal", subject_type="crm.organization",
           subject_id=scope.organization_id, actor=request.user, company=scope.company_id,
           properties={"asset_id": found.asset_id})
    return view


def _notify_team(found: AssetRelease, name: str, scope) -> None:
    """Die Glocke fuer den, der freigab - nur, solange er das Portal und die Bausteine sieht (`notify` prueft)."""
    from core.backend.platform.notifications import notify
    from modules.crm.public import organization_summary

    organization = (organization_summary(scope.organization_id) or {}).get("name", "")
    if found.released_by is not None:
        notify(found.released_by, module=MODULE, key="kundenportal.bausteine.notify.sent",
               params={"name": name, "organization": organization},
               href=f"/projekte/bausteine/{found.asset_id}", dedupe=f"sent-{found.pk}-{found.sent_at.isoformat()}")


@portal_router.post("/{asset_id}/files")
@upload_limit(MAX_REQUEST_BYTES)
def upload(request, asset_id: str, question_id: Form[str], uploads: list[UploadedFile] = File(...)):
    scope = portal_scope(request, **SEES)
    provider, found = _release(scope, asset_id, write=True)
    if len(uploads) > MAX_PER_REQUEST:
        raise HttpError(400, tr("Höchstens {count} Dateien auf einmal.", count=MAX_PER_REQUEST))
    limit_upload_bytes(request, uploads)
    try:
        stored = provider.customer_upload(scope.organization_id, scope.company_id, found.asset_id, found.question_ids,
                                          question_id, uploads, request.user, file_url=_file_url(found.asset_id))
    except AssetNotFound as error:
        raise HttpError(404, tr("Diese Fragen gibt es nicht.")) from error
    except (ValueError, DataRuleError) as error:
        raise HttpError(400, str(error)) from error
    for item in stored:
        record(UPLOADED, source="kundenportal", subject_type="crm.organization", subject_id=scope.organization_id,
               actor=request.user, company=scope.company_id,
               properties={"asset_id": found.asset_id, "size": int(item["size"])})
    return stored


@portal_router.get("/{asset_id}/files/{file_id}")
def download(request, asset_id: str, file_id: str, download: bool = False):
    scope = portal_scope(request, **SEES)
    provider, found = _release(scope, asset_id)
    try:
        record_ = provider.customer_file(scope.organization_id, scope.company_id, found.asset_id, found.question_ids,
                                         file_id)
    except AssetNotFound as error:
        raise HttpError(404, tr("Diese Datei gibt es nicht.")) from error
    limit_downloads(request)
    return serve_attachment(record_, download=download)


@portal_router.delete("/{asset_id}/files/{file_id}")
def delete_file(request, asset_id: str, file_id: str):
    scope = portal_scope(request, **SEES)
    provider, found = _release(scope, asset_id, write=True)
    try:
        provider.customer_delete_file(scope.organization_id, scope.company_id, found.asset_id, found.question_ids,
                                      file_id, request.user)
    except AssetNotFound as error:
        raise HttpError(404, tr("Diese Datei gibt es nicht.")) from error
    return {"deleted": 1}


# --- Fuers Portal: Grenze je Tag, eigene Daten ------------------------------------------------------


def customer_upload_bytes(user, since) -> int:
    """Wie viele Bytes dieses Konto seit `since` an Bausteine geladen hat - aus dem Ereignisspeicher."""
    from core.backend.platform.models import EventRecord

    sizes = EventRecord.objects.filter(kind=UPLOADED, actor=user, at__gte=since).values_list("properties", flat=True)[:5000]
    return sum(int(p.get("size") or 0) for p in sizes if isinstance(p, dict) and str(p.get("size") or "0").isdigit())


def export_part(scope, budget) -> dict:
    """Eigene Daten mitnehmen: die freigegebenen Fragen mit Antworten, wie der Zugang sie sieht (ohne Dateien)."""
    provider = asset_portal()
    if provider is None:
        return {}
    user = scope.account.user if scope.account is not None else None
    items = []
    for found in visible_releases(scope):
        try:
            view = _view(scope, provider, found, user)
        except AssetNotFound:
            continue
        items.append({key: view[key] for key in ("name", "state", "sections", "questions", "answers", "sent_at")}
                     | {"files": [f["name"] for f in view["files"]]})
    return {"fragen.json": json.dumps(items, ensure_ascii=False, indent=2).encode()} if items else {}

