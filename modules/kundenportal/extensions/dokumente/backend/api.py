"""
Dokumente im Portal (Kunden-Portal 1.0).

**Kunden** (`/api/portal/documents`, Portal-Konten): jede Anfrage beginnt mit `portal_scope` -
Organisation, Unternehmen und Rechte des Zugangs. Sichtbar ist ein Dokument seiner Organisation und
seines Unternehmens, wenn es kein Projekt nennt oder der Zugang das Projekt sieht, und - bei
`admins_only` - nur für Portal-Admins. Alles andere ist 404, nie 403. Hochladen nur, wenn das
Unternehmen es erlaubt (`DocumentSettings.customer_upload`) und der Zugang schreiben darf; löschen nur
eigene Uploads. Die Kundenansicht des Teams sieht nur (wer das CRM sieht).

**Team** (`/api/kundenportal-dokumente`, nur Sitzung): sehen, wer die Organisation im CRM sieht;
hochladen und löschen, wer im CRM schreiben darf - nur Organisationen des Unternehmens, in dem das
Konto arbeitet (bei getrennter Kundenkartei), nur Dokumente der Unternehmen, die es sieht. Die
Einstellung „Kunden dürfen hochladen“ stellt ein Administrator.

**Dateien:** höchstens `MAX_BYTES`, Typ am Inhalt erkannt, nie als Seite: `nosniff`,
`Content-Security-Policy: sandbox`; Bilder und PDF inline, alles andere als Download.

**Ablage:** lokal unter `MEDIA_ROOT`. Hat die Organisation einen Nextcloud-Ordner (`crm.nextcloud`) und
das Unternehmen ihn eingeschaltet, kommen dessen Unterordner „Freigegeben“ und „Vom Kunden“ dazu, und
Uploads der Kunden gehen dorthin (`nextcloud.py`, über den WebDAV-Client des Core).
"""

from __future__ import annotations

import json
import os
from datetime import timedelta
from urllib.parse import quote

from django.conf import settings as django_settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.http import FileResponse, HttpResponse
from ninja import Body, File, Form, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja.security import django_auth

from core.backend.database.companies import creation_company, visible_ids
from core.backend.i18n import tr
from core.backend.outbound.webdav import PathError, clean_folder
from core.backend.platform.event_log import record
from core.backend.platform.portal import portal_account
from core.backend.platform.uploads import upload_limit
from core.backend.registry.access import is_allowed
from core.backend.registry.state import is_enabled
from modules.crm.public import organization_fits_company, organization_summary
from modules.kundenportal.public import limit_downloads, limit_upload_bytes, portal_scope, project_choices

from . import nextcloud
from .models import DocumentSettings, PortalDocument

MODULE = "kundenportal.dokumente"
MAX_BYTES = 25 * 1024 * 1024
#: Uploads je Portal-Zugang in einer Stunde.
CUSTOMER_UPLOADS_PER_HOUR = 20
INTERNAL_PREFIX = "/protected-media/"
SHOWN = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"%PDF-", "application/pdf"),
)
#: Was das Team in der Kundenansicht braucht, um dieselben Dokumente zu sehen.
SEES = {"preview_modules": ("crm",)}

portal_router = Router(auth=django_auth)
team_router = Router(auth=django_auth)


# --- Dateien -------------------------------------------------------------------------------------


def detect(head: bytes) -> str:
    for magic, kind in SHOWN:
        if head.startswith(magic):
            return kind
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return "application/octet-stream"


def read_upload(upload) -> bytes:
    data = upload.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HttpError(400, tr("Die Datei ist zu groß (höchstens {mb} MB).", mb=MAX_BYTES // (1024 * 1024)))
    if not data:
        raise HttpError(400, tr("Die Datei ist leer."))
    return data


def store(*, organization_id: str, company, upload, title: str, user, project_id: str = "",
          admins_only: bool = False, from_customer: bool = False) -> PortalDocument:
    data = read_upload(upload)
    name = os.path.basename(getattr(upload, "name", "") or "datei")[:255] or "datei"
    document = PortalDocument(
        organization_id=organization_id, company=company, title=(title or "").strip()[:200] or name[:200],
        name=name, size=len(data), content_type=detect(data[:16]), project_id=project_id[:64],
        admins_only=admins_only, from_customer=from_customer, uploaded_by=user,
    )
    document.file.save(name, ContentFile(data), save=False)
    document.save()
    return document


def serve(document: PortalDocument, *, download: bool = False):
    """Die Datei - nie als Seite: Bilder und PDF inline (außer `download`), alles andere als Download."""
    inline = not download and document.content_type != "application/octet-stream"
    if getattr(django_settings, "USE_X_ACCEL_REDIRECT", False):
        response = HttpResponse(status=200)
        response["X-Accel-Redirect"] = INTERNAL_PREFIX + document.file.name
    else:
        try:
            response = FileResponse(document.file.open("rb"))
        except (FileNotFoundError, OSError) as error:
            raise HttpError(404, tr("Diese Datei gibt es nicht mehr.")) from error
    response["Content-Type"] = document.content_type
    response["Content-Disposition"] = f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(document.name)}"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox"
    response["Cache-Control"] = "private, max-age=3600"
    return response


def delete(document: PortalDocument) -> None:
    """Zeile und Datei - die Datei erst nach dem Speichern, sonst fehlte sie bei einem Rückrollen."""
    name, storage = document.file.name, document.file.storage
    with transaction.atomic():
        document.delete()
        if name:
            transaction.on_commit(lambda: storage.delete(name))


def document_out(document: PortalDocument, *, team: bool = False) -> dict:
    out = {"id": str(document.id), "title": document.title, "name": document.name, "size": document.size,
           "content_type": document.content_type, "created_at": document.created_at.isoformat(),
           "from_customer": document.from_customer, "project_id": document.project_id,
           "admins_only": document.admins_only}
    if team:
        out["company_id"] = str(document.company_id)
        out["uploaded_by"] = (document.uploaded_by.get_full_name() or document.uploaded_by.get_username()) if document.uploaded_by else ""
    return out


# --- Was ein Zugang sieht --------------------------------------------------------------------------


def visible_documents(scope):
    query = PortalDocument.objects.filter(organization_id=scope.organization_id)
    if scope.company_id:
        query = query.filter(company_id=scope.company_id)
    found = []
    for document in query.select_related("uploaded_by"):
        if document.admins_only and not (scope.rights.admin or scope.preview):
            continue
        if document.project_id and not scope.allows_project(document.project_id):
            continue
        found.append(document)
    return found


def find_visible(scope, document_id: str) -> PortalDocument:
    try:
        wanted = str(document_id)
        for document in visible_documents(scope):
            if str(document.id) == wanted:
                return document
    except (ValueError, ValidationError):
        pass
    raise HttpError(404, tr("Dieses Dokument gibt es nicht."))


#: Die Art des Ereignisses, das jeden Upload festhaelt - auch nach Nextcloud, auch geloeschte.
UPLOADED = "kundenportal.document.uploaded"


def customer_upload_bytes(user, since) -> int:
    """
    Wie viele Bytes dieses Konto seit `since` als Dokument hochgeladen hat - aus dem Ereignisspeicher, weil
    ein geloeschtes Dokument keine Zeile mehr hat und ein Upload nach Nextcloud nie eine hatte.
    """
    from core.backend.platform.models import EventRecord

    sizes = (EventRecord.objects.filter(kind=UPLOADED, actor=user, at__gte=since)
             .values_list("properties", flat=True)[:5000])
    return sum(int(p.get("size") or 0) for p in sizes
               if isinstance(p, dict) and p.get("from_customer") and str(p.get("size") or "0").isdigit())


def uploads_allowed(scope) -> bool:
    if not scope.company_id:
        return False
    return DocumentSettings.objects.filter(company_id=scope.company_id, customer_upload=True).exists()


def export_part(scope, budget) -> dict:
    """
    Eigene Daten mitnehmen: die Liste der Dokumente, die der Zugang sieht, und seine eigenen Uploads -
    die als Öffner (in Stücken ins ZIP) und nur, solange die Grenze des ZIP reicht (`budget`).
    """
    documents = visible_documents(scope)
    if not documents:
        return {}
    files = {"dokumente.json": json.dumps([document_out(d) for d in documents], ensure_ascii=False, indent=2).encode()}
    user = scope.account.user if scope.account is not None else None
    for document in documents:
        if user is not None and document.from_customer and document.uploaded_by_id == user.pk:
            path = f"eigene/{str(document.id)[:8]}-{document.name}"
            if not budget.take(document.size):
                budget.skip(f"dokumente/{path}")
                continue
            files[path] = lambda document=document: document.file.open("rb")
    return files


# --- Kunden ----------------------------------------------------------------------------------------


@portal_router.get("")
def list_documents(request):
    scope = portal_scope(request, **SEES)
    mine = request.user.pk if not scope.preview else None
    local = [{**document_out(d), "mine": d.from_customer and d.uploaded_by_id == mine, "source": "local"}
             for d in visible_documents(scope)]
    shared, complete = nextcloud.documents(scope)
    return {"documents": sorted(local + shared, key=lambda d: d["created_at"], reverse=True),
            "upload": not scope.read_only and uploads_allowed(scope), "complete": complete}


@portal_router.get("/{document_id}/file")
def download_document(request, document_id: str, download: bool = False):
    scope = portal_scope(request, **SEES)
    limit_downloads(request)
    if document_id.startswith(nextcloud.PREFIX):
        return nextcloud.serve(scope, document_id, download=download, detect=detect, holder=str(request.user.pk))
    return serve(find_visible(scope, document_id), download=download)


@portal_router.post("")
@upload_limit(MAX_BYTES)
def upload_document(request, file: UploadedFile = File(...), title: str = Form("")):
    """Ein Kunde lädt hoch - nur, wenn das Unternehmen es erlaubt, nur schreibend, gebremst."""
    from core.backend.accounts import throttle

    scope = portal_scope(request, **SEES)
    scope.require_write()
    if not uploads_allowed(scope):
        raise HttpError(403, tr("Hochladen ist hier nicht freigeschaltet."))
    if throttle.too_often(f"kundenportal-dokumente:{request.user.pk}", CUSTOMER_UPLOADS_PER_HOUR, timedelta(hours=1)):
        raise HttpError(429, tr("Zu viele Dateien in kurzer Zeit. Bitte später noch einmal."))
    # Dieselbe Grenze in Bytes je Tag wie fuer Anhaenge an Anliegen - zusammengezaehlt (`customer_upload_bytes`).
    limit_upload_bytes(request, [file])
    placed = nextcloud.upload(scope, file, max_bytes=MAX_BYTES, detect=detect)
    if placed is not None:
        record(UPLOADED, source="kundenportal", subject_type="crm.organization",
               subject_id=scope.organization_id, actor=request.user,
               properties={"document": placed["id"], "from_customer": True, "size": placed["size"],
                           "storage": "nextcloud"},
               company=str(scope.company_id))
        return placed
    document = store(organization_id=scope.organization_id, company=scope.account.company, upload=file, title=title,
                     user=request.user, from_customer=True)
    record(UPLOADED, source="kundenportal", subject_type="crm.organization",
           subject_id=scope.organization_id, actor=request.user,
           properties={"document": str(document.id), "from_customer": True, "size": document.size},
           company=str(document.company_id))
    return document_out(document)


@portal_router.delete("/{document_id}")
def delete_own_document(request, document_id: str):
    """Eigene Uploads wieder löschen - nichts, was das Team freigegeben hat."""
    scope = portal_scope(request, **SEES)
    scope.require_write()
    document = find_visible(scope, document_id)
    if not document.from_customer or document.uploaded_by_id != request.user.pk:
        raise HttpError(403, tr("Löschen können Sie nur Dateien, die Sie selbst hochgeladen haben."))
    delete(document)
    return {"ok": True}


# --- Team ------------------------------------------------------------------------------------------


def may_see(user) -> bool:
    return portal_account(user) is None and is_enabled("crm") and is_allowed(user, "crm")


def may_edit(user) -> bool:
    """Schreibrecht im CRM - wer die Organisation bearbeiten darf, gibt ihr auch Dateien frei."""
    from core.backend.database.db_api import access_level
    from core.backend.registry import TABLES

    if not may_see(user):
        return False
    table = TABLES.get("crm_organizations")
    return table is not None and access_level(table, user) == "write"


def require_see(request) -> None:
    if not may_see(request.user):
        raise HttpError(403, tr("Die Dokumente einer Organisation sieht nur, wer das CRM sieht."))


def require_edit(request) -> None:
    if not may_edit(request.user):
        raise HttpError(403, tr("Dokumente gibt nur frei, wer im CRM schreiben darf."))


def team_organization(request, organization_id: str, company) -> dict:
    found = organization_summary(organization_id)
    if found is None or not organization_fits_company(found["id"], company.pk):
        raise HttpError(404, tr("Diese Organisation gibt es nicht."))
    return found


def team_document(request, document_id: str) -> PortalDocument:
    try:
        document = PortalDocument.objects.filter(pk=document_id, company_id__in=visible_ids(request.user)).first()
    except (ValueError, ValidationError):
        document = None
    if document is None:
        raise HttpError(404, tr("Dieses Dokument gibt es nicht."))
    return document


@team_router.get("/organizations/{organization_id}")
def team_list(request, organization_id: str, company_id: str = ""):
    require_see(request)
    company = creation_company(request.user, company_id or None)
    organization = team_organization(request, organization_id, company)
    documents = (PortalDocument.objects.filter(organization_id=organization["id"], company_id__in=visible_ids(request.user))
                 .select_related("uploaded_by"))
    return {"documents": [document_out(d, team=True) for d in documents], "company_id": str(company.pk),
            "may_edit": may_edit(request.user), "customer_upload": DocumentSettings.load(company).customer_upload}


@team_router.post("/organizations/{organization_id}")
@upload_limit(MAX_BYTES)
def team_upload(request, organization_id: str, file: UploadedFile = File(...), title: str = Form(""),
                project_id: str = Form(""), admins_only: bool = Form(False), company_id: str = Form("")):
    require_edit(request)
    company = creation_company(request.user, company_id or None)
    organization = team_organization(request, organization_id, company)
    # Ein Projekt nur aus denen, die man Zugängen dieser Organisation geben kann - sonst sähe es niemand.
    if project_id and project_id not in {str(p["id"]) for p in project_choices(organization["id"], company.pk)}:
        raise HttpError(400, tr("Dieses Projekt gibt es nicht."))
    document = store(organization_id=organization["id"], company=company, upload=file, title=title,
                     user=request.user, project_id=project_id, admins_only=admins_only)
    record(UPLOADED, source="kundenportal", subject_type="crm.organization",
           subject_id=organization["id"], actor=request.user,
           properties={"document": str(document.id), "from_customer": False, "size": document.size},
           company=str(company.pk))
    return document_out(document, team=True)


@team_router.delete("/documents/{document_id}")
def team_delete(request, document_id: str):
    require_edit(request)
    document = team_document(request, document_id)
    delete(document)
    record("kundenportal.document.deleted", source="kundenportal", subject_type="crm.organization",
           subject_id=document.organization_id, actor=request.user, properties={"document": document_id},
           company=str(document.company_id))
    return {"ok": True}


@team_router.get("/documents/{document_id}/file")
def team_download(request, document_id: str, download: bool = False):
    require_see(request)
    return serve(team_document(request, document_id), download=download)


def settings_out(settings: DocumentSettings, company) -> dict:
    return {"customer_upload": settings.customer_upload, "nextcloud": settings.nextcloud,
            "nextcloud_folder": settings.nextcloud_folder, "nextcloud_upload_folder": settings.nextcloud_upload_folder,
            "company_id": str(company.pk)}


@team_router.get("/settings")
def get_settings(request, company_id: str = ""):
    require_see(request)
    company = creation_company(request.user, company_id or None)
    return settings_out(DocumentSettings.load(company), company)


@team_router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    """
    Kunden-Uploads freischalten, den Nextcloud-Ordner zeigen - Dateien von aussen auf den Server und aus
    der Ablage zu Kunden: nur frisch angemeldet. Was fehlt, bleibt.
    """
    from core.backend.accounts.reauth import require_recent_login

    if not request.user.is_staff:
        raise HttpError(403, tr("Das stellt nur ein Administrator ein."))
    require_recent_login(request)
    changes = {}
    for name in ("customer_upload", "nextcloud"):
        if name in body:
            if not isinstance(body[name], bool):
                raise HttpError(400, tr("„{name}“ muss wahr oder falsch sein.", name=name))
            changes[name] = body[name]
    for name in ("nextcloud_folder", "nextcloud_upload_folder"):
        if name in body:
            try:
                folder = clean_folder(str(body[name] or ""))
            except PathError as error:
                raise HttpError(400, str(error)) from error
            if not folder:
                raise HttpError(400, tr("Bitte einen Unterordner angeben – den ganzen Kundenordner zeigt das Portal nicht."))
            changes[name] = folder
    if not changes:
        raise HttpError(400, tr("„{name}“ muss wahr oder falsch sein.", name="customer_upload"))
    company = creation_company(request.user, body.get("company_id") or None)
    settings = DocumentSettings.load(company)
    for name, value in changes.items():
        setattr(settings, name, value)
    settings.save(update_fields=list(changes))
    return settings_out(settings, company)
