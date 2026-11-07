"""
`/api/crm/nextcloud` - der Ordner einer Organisation.

- `GET /organizations/{id}/folder`: Pfad, Verbindung, Stand (live per WebDAV), Adresse zum Oeffnen,
  dazu die Verbindungen der Art `nextcloud` zum Waehlen (nur Name).
- `PUT /organizations/{id}/folder`: Pfad (leer: entfernen) und Verbindung.
- `POST /organizations/{id}/folder/create`: in Nextcloud anlegen, wenn er fehlt.
- `GET /settings`, `PUT /settings`: der Wurzelordner (nur Administratoren).

**Wer darf das?** Den Stand lesen jedes Konto mit Zugang zum CRM - geprueft wird dabei nur der
gespeicherte Pfad der Organisation, nie einer aus der Anfrage. Setzen, Aendern und Anlegen nur
Administratoren: andere Module legen in diesem Ordner Dateien ab (Anhaenge aus dem Portal), und die
Verbindung sieht alle Dateien ihres Benutzers. Ist ein Wurzelordner gesetzt, liegt jeder Ordner
darunter. Die Tuer des Moduls (`module_gate`) laesst nur durch, wer das CRM sehen darf, und nur
solange `crm.nextcloud` an ist. Nur mit Sitzung (`session_only`), nie mit einem Schluessel.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr
from core.backend.platform.models import Connection
from modules.crm.public import Organization

from . import folders
from .models import FolderSettings, OrganizationFolder
from .webdav import NextcloudError

router = Router(auth=django_auth)


def _admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das dürfen nur Administratoren."))


def _clean(value) -> str:
    try:
        return folders.clean_path(str(value or ""))
    except folders.PathError as error:
        raise HttpError(400, str(error)) from error


def _under_root(path: str) -> None:
    if path and not folders.inside_root(path):
        raise HttpError(400, tr("Der Ordner muss unter {root} liegen.", root=folders.root()))


def _organization(organization_id: str) -> str:
    try:
        found = Organization.objects.filter(pk=organization_id).values_list("pk", flat=True).first()
    except (ValueError, ValidationError):
        found = None
    if found is None:
        raise HttpError(404, tr("Diese Organisation gibt es nicht."))
    return found


def _out(organization_id) -> dict:
    folder = OrganizationFolder.objects.filter(organization_id=organization_id).first()
    choices = [{"id": str(c.id), "label": c.label} for c in Connection.objects.filter(kind=folders.KIND).order_by("created_at")]
    return {**folders.status(folder), "connections": choices}


@router.get("/organizations/{organization_id}/folder")
def get_folder(request, organization_id: str):
    return _out(_organization(organization_id))


@router.put("/organizations/{organization_id}/folder")
def put_folder(request, organization_id: str, body: dict = Body(...)):
    _admin(request)
    found = _organization(organization_id)
    path = _clean(body.get("path"))
    _under_root(path)
    connection_id = str(body.get("connection_id") or "")
    if connection_id and folders.connection_for(None, connection_id) is None:
        raise HttpError(400, tr("Diese Verbindung gibt es nicht."))
    with transaction.atomic():
        if not path:
            OrganizationFolder.objects.filter(organization_id=found).delete()
        else:
            OrganizationFolder.objects.update_or_create(
                organization_id=found, defaults={"path": path, "connection_id": connection_id, "user": request.user})
    return _out(found)


@router.post("/organizations/{organization_id}/folder/create")
def create_folder(request, organization_id: str):
    _admin(request)
    found = _organization(organization_id)
    folder = OrganizationFolder.objects.filter(organization_id=found).first()
    if folder is None:
        raise HttpError(409, tr("Erst einen Pfad eintragen."))
    _under_root(folder.path)
    try:
        folders.create(folder)
    except NextcloudError as error:
        raise HttpError(502, str(error)) from error
    return _out(found)


@router.get("/settings")
def get_settings(request):
    _admin(request)
    return {"root": folders.root()}


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    _admin(request)
    settings = FolderSettings.load()
    settings.root = _clean(body.get("root"))
    settings.save()
    return {"root": settings.root}
