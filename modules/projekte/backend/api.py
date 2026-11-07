"""
`/api/projekte` (Projekt 0.8) - was `/api/db` nicht kann:

- `POST /tasks/{task_id}/comments` `{"body"}`: ein Kommentar an einer Aufgabe (nur das Team, nie das
  Portal); meldet dem Zustaendigen und dem Verantwortlichen (`notify.commented`).
- `DELETE /comments/{comment_id}`: nur der Schreibende oder ein Administrator.
- `POST /projects/{project_id}/template` `{"template_id"}`: die Meilensteine und Aufgaben einer Vorlage
  am Projekt anlegen.
- `POST /projects/{project_id}/save-template` `{"name"}`: aus dem Projekt eine Vorlage machen.
- `GET|POST /tasks/{task_id}/attachments`: Anhaenge einer Aufgabe lesen, Dateien hochladen (0.9).
- `GET /attachments/{id}` (Datei, `nosniff`, `sandbox`), `PATCH` `{"portal_visible"}`, `DELETE` (nur wer
  hochlud oder ein Administrator).
- `GET /projects/{project_id}/folder`: der Nextcloud-Ordner der Organisation des Projekts fuer die Seitenleiste
  „Verbindungen“ - aus `crm/public` (`organization_folder`, ohne Netz), nur wenn das Konto die Organisation
  sehen darf; ohne Ordner oder mit abgeschaltetem `crm.nextcloud` `null`.
- `GET|PUT /notifications`: welche Meldungen der Glocke das eigene Konto bekommt (0.9) - nur das Team.

Jede Zeile wird ueber `base_queryset` gesucht - derselbe Weg wie `/api/db` (Unternehmen, Papierkorb,
Tuer des Moduls). Eine fremde oder unbekannte Kennung ist 404. Eine Vorlage passt nur an ein Projekt
desselben Unternehmens.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from ninja import Body, File, Router
from ninja.files import UploadedFile
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.database.actor import acting_as
from core.backend.database.db_api import base_queryset, check_access
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.platform.uploads import upload_limit
from core.backend.registry import TABLES
from modules.crm.public import organization_folder

from . import attachments, notify, templates
from .models import TaskAttachment, TaskComment

router = Router(auth=django_auth)

MAX_COMMENT = 10_000


def _row(request, table: str, pk: str, message: str, *, write: bool = True):
    spec = TABLES[table]
    check_access(spec, request.user, write=write)
    try:
        row = base_queryset(spec, request.user, write=write).filter(pk=pk).first()
    except (ValueError, ValidationError):
        row = None
    if row is None:
        raise HttpError(404, message)
    return row


def comment_out(comment: TaskComment) -> dict:
    return {"id": str(comment.pk), "user_id": comment.user_id, "created_at": comment.created_at.isoformat(),
            "task_id": str(comment.task_id), "body": comment.body}


@router.post("/tasks/{task_id}/comments")
def add_comment(request, task_id: str, body: dict = Body(...)):
    task = _row(request, "projekte_tasks", task_id, tr("Diese Aufgabe gibt es nicht."))
    text = str(body.get("body") or "").strip()
    if not text:
        raise HttpError(400, tr("Der Kommentar ist leer."))
    if len(text) > MAX_COMMENT:
        raise HttpError(400, tr("Ein Kommentar hat höchstens {count} Zeichen.", count=MAX_COMMENT))
    comment = TaskComment.objects.create(task=task, user=request.user, body=text)
    notify.commented(comment)
    return comment_out(comment)


@router.delete("/comments/{comment_id}")
def delete_comment(request, comment_id: str):
    comment = _row(request, "projekte_task_comments", comment_id, tr("Diesen Kommentar gibt es nicht."), write=False)
    if comment.user_id != request.user.pk and not request.user.is_staff:
        raise HttpError(403, tr("Nur wer ihn geschrieben hat, löscht einen Kommentar."))
    comment.delete()
    return {"deleted": 1}


@router.post("/projects/{project_id}/template")
def apply_template(request, project_id: str, body: dict = Body(...)):
    project = _row(request, "projekte_projects", project_id, tr("Dieses Projekt gibt es nicht."))
    template = _row(request, "projekte_templates", str(body.get("template_id") or ""),
                    tr("Diese Vorlage gibt es nicht."), write=False)
    if str(template.company_id) != str(project.company_id):
        raise HttpError(404, tr("Diese Vorlage gibt es nicht."))
    try:
        with acting_as(request.user):
            return templates.apply_template(project, template, request.user)
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error


@router.post("/projects/{project_id}/save-template")
def save_template(request, project_id: str, body: dict = Body(...)):
    project = _row(request, "projekte_projects", project_id, tr("Dieses Projekt gibt es nicht."), write=False)
    check_access(TABLES["projekte_templates"], request.user, write=True)
    try:
        template = templates.from_project(project, str(body.get("name") or ""), request.user)
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error
    return {"id": str(template.pk), "name": template.name}


@router.get("/projects/{project_id}/folder")
def project_folder(request, project_id: str):
    project = _row(request, "projekte_projects", project_id, tr("Dieses Projekt gibt es nicht."), write=False)
    if not project.organization_id:
        return {"folder": None}
    try:
        # Derselbe Weg wie die Seite der Organisation: wer sie nicht sehen darf, sieht auch ihren Ordner nicht.
        _row(request, "crm_organizations", str(project.organization_id), tr("Diese Organisation gibt es nicht."),
             write=False)
    except HttpError:
        return {"folder": None}
    found = organization_folder(project.organization_id)
    return {"folder": {"path": found["path"], "url": found["url"]} if found else None}


# --- Anhaenge (Projekt 0.9) ------------------------------------------------------------------


@router.get("/tasks/{task_id}/attachments")
def list_attachments(request, task_id: str):
    task = _row(request, "projekte_tasks", task_id, tr("Diese Aufgabe gibt es nicht."), write=False)
    return [attachments.attachment_out(a) for a in TaskAttachment.objects.filter(task=task)]


@router.post("/tasks/{task_id}/attachments")
@upload_limit(attachments.MAX_REQUEST_BYTES)
def upload_attachments(request, task_id: str, files: list[UploadedFile] = File(...)):
    task = _row(request, "projekte_tasks", task_id, tr("Diese Aufgabe gibt es nicht."))
    if len(files) > attachments.MAX_PER_REQUEST:
        raise HttpError(400, tr("Höchstens {count} Dateien auf einmal.", count=attachments.MAX_PER_REQUEST))
    try:
        with transaction.atomic():
            stored = [attachments.store(task, upload, request.user) for upload in files]
    except attachments.AttachmentError as error:
        raise HttpError(400, str(error)) from error
    return [attachments.attachment_out(a) for a in stored]


def _attachment(request, attachment_id: str, *, write: bool) -> TaskAttachment:
    return _row(request, "projekte_task_attachments", attachment_id, tr("Diesen Anhang gibt es nicht."), write=write)


@router.get("/attachments/{attachment_id}")
def download_attachment(request, attachment_id: str, download: bool = False):
    return attachments.serve(_attachment(request, attachment_id, write=False), download=download)


@router.patch("/attachments/{attachment_id}")
def update_attachment(request, attachment_id: str, body: dict = Body(...)):
    """Nur der Schalter „im Portal zeigen“ - wer die Aufgabe aendern darf."""
    attachment = _attachment(request, attachment_id, write=False)
    # Schreibrecht an der Aufgabe (dieselbe Pruefung wie `/api/db/projekte_tasks`).
    _row(request, "projekte_tasks", str(attachment.task_id), tr("Diesen Anhang gibt es nicht."))
    if "portal_visible" in body:
        attachment.portal_visible = body.get("portal_visible") is True
        attachment.save(update_fields=["portal_visible"])
    return attachments.attachment_out(attachment)


@router.delete("/attachments/{attachment_id}")
def delete_attachment(request, attachment_id: str):
    attachment = _attachment(request, attachment_id, write=False)
    _row(request, "projekte_tasks", str(attachment.task_id), tr("Diesen Anhang gibt es nicht."))
    if attachment.user_id != request.user.pk and not request.user.is_staff:
        raise HttpError(403, tr("Nur wer ihn hochgeladen hat, darf ihn entfernen."))
    attachment.delete()
    return {"deleted": 1}


# --- Benachrichtigungen je Konto (Projekt 0.9) -----------------------------------------------


def _team_only(request) -> None:
    from core.backend.platform.portal import is_portal

    if is_portal(request.user):
        raise HttpError(403, tr("Nur für das Team."))


@router.get("/notifications")
def get_notify_settings(request):
    """Welche Meldungen das eigene Konto bekommt - nur das eigene."""
    _team_only(request)
    return notify.settings_of(request.user)


@router.put("/notifications")
def put_notify_settings(request, body: dict = Body(...)):
    _team_only(request)
    return notify.save_settings(request.user, body)
