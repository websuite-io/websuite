"""
Recordings in and out.

The browser build uploaded a blob, then wrote two rows, and rolled all three
back by hand when any of them failed. Here the same thing is one request
inside one transaction - the rollback was only ever a stand-in for that.

Files are never served from a public path. Every read goes through a view
that checks who is asking, and then hands the delivery to the proxy via
`X-Accel-Redirect` so Django itself never streams the bytes.
"""

import os
from pathlib import Path

from django.conf import settings
from django.core.files.base import ContentFile
from django.http import FileResponse, HttpResponse
from ninja import Body, File, Form, Router, UploadedFile
from ninja.errors import HttpError

from core.backend.platform.uploads import upload_limit

from .models import Recording, ScriptFile, ScriptSection
from core.backend.i18n import tr

router = Router()

# The proxy alias that actually serves MEDIA_ROOT. Django only names the file.
INTERNAL_PREFIX = "/protected-media/"

# Not a take: the Word original of an imported script version. The browser says
# which by the bucket name it uploads to, exactly as it did against Supabase.
SCRIPT_FILE_BUCKET = "script-files"
# A script is text. Anything near a megabyte is a document full of images, and
# the import in the browser refuses it before this does.
MAX_SCRIPT_FILE_BYTES = 5 * 1024 * 1024


def visible_sections(user):
    """Die Abschnitte, die das Konto sieht - eigene und die geteilter Skripte (Core 1.3.8)."""
    from core.backend.database.sharing import condition
    from core.backend.registry import TABLES

    return ScriptSection.objects.filter(condition(TABLES["script_sections"], user))


def take_or_404(user, path: str) -> Recording:
    recording = Recording.objects.filter(user=user, file=path).first()
    if recording is None:
        # Deliberately the same answer as "does not exist": whether someone
        # else's recording is there is not a question this should answer.
        raise HttpError(404, tr("Aufnahme nicht gefunden."))
    return recording


def upload_script_file(request, file: UploadedFile, path: str, content_type: str):
    """
    The .docx a version was imported from.

    Stored under the key the browser chose, so the version row it writes next
    points at something - and replacing it is an update rather than a second
    file, because re-importing the same version is a correction, not history.
    """
    if file.size > MAX_SCRIPT_FILE_BYTES:
        limit = MAX_SCRIPT_FILE_BYTES // (1024 * 1024)
        raise HttpError(413, tr("Die Datei ist größer als {limit} MB.", limit=limit))

    stored = ScriptFile.objects.filter(user=request.user, path=path).first()
    if stored is None:
        stored = ScriptFile(user=request.user, path=path)
    elif stored.file:
        stored.file.delete(save=False)

    stored.bucket = SCRIPT_FILE_BUCKET
    stored.file_size = file.size
    stored.mime_type = content_type or file.content_type or ""
    # The name on disk may not contain the slash the key does.
    stored.file.save(path.replace("/", "_"), ContentFile(file.read()), save=False)
    stored.save()

    return {"path": stored.path}


@router.post("/upload")
@upload_limit(lambda request: max(settings.MAX_RECORDING_BYTES, MAX_SCRIPT_FILE_BYTES))
def upload(
    request,
    file: UploadedFile = File(...),
    path: str = Form(...),
    section_id: str = Form(None),
    kind: str = Form(None),
    duration: float = Form(0),
    content_type: str = Form(""),
    bucket: str = Form(""),
):
    if bucket == SCRIPT_FILE_BUCKET:
        return upload_script_file(request, file, path, content_type)

    if file.size > settings.MAX_RECORDING_BYTES:
        limit = settings.MAX_RECORDING_BYTES // (1024 * 1024)
        raise HttpError(413, tr("Die Aufnahme ist größer als {limit} MB.", limit=limit))

    # The bucket name is how the browser said audio or video.
    resolved_kind = kind or (Recording.VIDEO if "video" in bucket else Recording.AUDIO)

    section = None
    if section_id:
        # Auch ein Abschnitt eines geteilten Skripts (1.0) - die Aufnahme gehoert trotzdem nur dem,
        # der sie macht, und nur er bekommt sie wieder (`take_or_404`).
        section = visible_sections(request.user).filter(id=section_id).first()
        if section is None:
            raise HttpError(404, tr("Abschnitt nicht gefunden."))

    recording = Recording(
        user=request.user,
        section=section,
        kind=resolved_kind,
        duration=duration,
        file_size=file.size,
        mime_type=content_type or file.content_type or "",
    )
    # Keep the path the client chose, so the row it writes next still matches.
    recording.file.save(path, ContentFile(file.read()), save=False)
    recording.save()

    return {"path": recording.file.name}


@router.post("/remove")
def remove(request, body: dict = Body(...)):
    paths = body.get("paths") or []
    removed = 0

    for path in paths:
        # A path is either a take or a script's Word original; the browser does
        # not distinguish, so both tables are asked.
        candidates = [
            Recording.objects.filter(user=request.user, file=path).first(),
            ScriptFile.objects.filter(user=request.user, path=path).first(),
        ]
        for row in candidates:
            if row is None:
                continue
            # Die Datei raeumt `signals.py` nach dem Commit weg - dieselbe Stelle,
            # die es tut, wenn ein Skript oder Abschnitt geloescht wird.
            row.delete()
            removed += 1

    return {"removed": removed}


@router.get("/file")
def serve(request, path: str):
    """
    Ownership first, bytes second - and the bytes by the proxy, not by us.

    In development there is no proxy, so Django falls back to streaming the
    file itself. That is the one difference between the two, and it is on the
    slow path only.
    """
    row = ScriptFile.objects.filter(user=request.user, path=path).first()
    if row is None:
        row = take_or_404(request.user, path)

    # Der Typ kommt vom Browser, der hochlud: nur Ton und Bild als solche, alles andere als Download.
    kind = row.mime_type if (row.mime_type or "").split("/", 1)[0] in ("audio", "video", "image") \
        and "svg" not in (row.mime_type or "") else "application/octet-stream"
    if getattr(settings, "USE_X_ACCEL_REDIRECT", False):
        response = HttpResponse(status=200)
        response["X-Accel-Redirect"] = INTERNAL_PREFIX + row.file.name
        response["Content-Type"] = kind
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = "sandbox"
        return response

    full = Path(settings.MEDIA_ROOT) / row.file.name
    if not full.exists():
        raise HttpError(404, tr("Datei fehlt auf der Platte."))
    response = FileResponse(open(full, "rb"), content_type=kind)
    # Der Typ kommt vom Browser, der hochlud - eine Datei fuehrt nie Skript aus.
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox"
    return response
