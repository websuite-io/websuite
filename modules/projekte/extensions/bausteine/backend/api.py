"""
`/api/projekte/bausteine` - was `/api/db` nicht kann:

- `GET /organizations/{id}`: je Bausteinart der Baustein dieses Kunden und die Projekte, deren Meilensteine
  ihn haben (Karte an der Organisation).
- `GET /projects/{id}`: je Meilenstein des Projekts sein Baustein, mit Stand beim Kunden.
- `GET|POST /assets/{id}/files` (`question_id` im Formular), `GET /files/{id}` (Datei, nie als Seite),
  `DELETE /files/{id}` (nur wer hochlud oder ein Administrator).

Jede Zeile ueber `base_queryset` - derselbe Weg wie `/api/db` (Unternehmen, Papierkorb, Tuer der
Erweiterung). Eine fremde oder unbekannte Kennung ist 404.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from ninja import File, Form, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile
from ninja.security import django_auth

from core.backend.database.db_api import base_queryset, check_access
from core.backend.i18n import tr
from core.backend.platform.uploads import upload_limit
from core.backend.registry import TABLES

from . import files, milestones
from .models import AssetFile

router = Router(auth=django_auth)


def _row(request, table: str, pk: str, message: str, *, write: bool = False):
    spec = TABLES[table]
    check_access(spec, request.user, write=write)
    try:
        row = base_queryset(spec, request.user, write=write).filter(pk=pk).first()
    except (ValueError, ValidationError):
        row = None
    if row is None:
        raise HttpError(404, message)
    return row


@router.get("/organizations/{organization_id}")
def organization(request, organization_id: str):
    _row(request, "crm_organizations", organization_id, tr("Diese Organisation gibt es nicht."))
    return {"types": milestones.organization_overview(request.user, organization_id)}


@router.get("/projects/{project_id}")
def project(request, project_id: str):
    found = _row(request, "projekte_projects", project_id, tr("Dieses Projekt gibt es nicht."))
    return milestones.project_overview(request.user, found)


@router.get("/assets/{asset_id}/files")
def list_files(request, asset_id: str):
    asset = _row(request, "projekte_assets", asset_id, tr("Diesen Baustein gibt es nicht."))
    return [files.file_out(f) for f in AssetFile.objects.filter(asset=asset)]


@router.post("/assets/{asset_id}/files")
@upload_limit(files.MAX_REQUEST_BYTES)
def upload_files(request, asset_id: str, question_id: Form[str], uploads: list[UploadedFile] = File(...)):
    asset = _row(request, "projekte_assets", asset_id, tr("Diesen Baustein gibt es nicht."), write=True)
    if len(uploads) > files.MAX_PER_REQUEST:
        raise HttpError(400, tr("Höchstens {count} Dateien auf einmal.", count=files.MAX_PER_REQUEST))
    try:
        with transaction.atomic():
            stored = [files.store(asset, question_id, upload, request.user) for upload in uploads]
    except files.FileError as error:
        raise HttpError(400, str(error)) from error
    return [files.file_out(f) for f in stored]


@router.get("/files/{file_id}")
def download_file(request, file_id: str, download: bool = False):
    from modules.projekte.public import serve_attachment

    return serve_attachment(_row(request, "projekte_asset_files", file_id, tr("Diese Datei gibt es nicht.")),
                            download=download)


@router.delete("/files/{file_id}")
def delete_file(request, file_id: str):
    record = _row(request, "projekte_asset_files", file_id, tr("Diese Datei gibt es nicht."))
    # Schreibrecht am Baustein - dieselbe Pruefung wie `/api/db/projekte_assets`.
    _row(request, "projekte_assets", str(record.asset_id), tr("Diese Datei gibt es nicht."), write=True)
    if record.user_id != request.user.pk and not request.user.is_staff:
        raise HttpError(403, tr("Nur wer sie hochgeladen hat, darf sie entfernen."))
    record.delete()
    return {"deleted": 1}
