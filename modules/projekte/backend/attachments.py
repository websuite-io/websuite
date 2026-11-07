"""
Anhaenge an Aufgaben (Projekt 0.9) - hochladen, pruefen, ausliefern, aufraeumen. Nach dem Muster der
Anhaenge an Tickets.

- **Groesse:** hoechstens `MAX_BYTES` je Datei, `MAX_FILES` je Aufgabe; gelesen wird nie mehr als die
  Grenze plus ein Byte. Die ganze Anfrage begrenzt `upload_limit` vorher (`api.py`).
- **Typ:** am Inhalt erkannt (die ersten Bytes), nie an Name oder Angabe des Browsers. Bilder und PDF
  zeigt der Browser an; alles andere kommt nur als Download - mit `nosniff` und `sandbox`, so wird eine
  hochgeladene HTML- oder SVG-Datei nie als Seite unserer Adresse ausgefuehrt.
- **Ausliefern** wie bei den Tickets: im Betrieb Caddy (`X-Accel-Redirect` auf `/protected-media/`), in der
  Entwicklung streamt Django. Wer was sehen darf, pruefen die Aufrufer: das Team ueber `base_queryset`
  (`api.py`), das Portal ueber `public.customer_task_attachment` (nur freigegeben).
- **Papierkorb:** Anhaenge einer Aufgabe im Papierkorb sind unsichtbar (`TaskAttachment.objects`); die
  Datei geht erst, wenn die Zeile endgueltig geloescht wird (`remove_file`).
"""

from __future__ import annotations

import os
from urllib.parse import quote

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.http import FileResponse, HttpResponse
from ninja.errors import HttpError

from core.backend.i18n import tr

from .models import TaskAttachment

MAX_BYTES = 20 * 1024 * 1024
#: Hoechstens so viele Dateien je Aufgabe.
MAX_FILES = 20
#: Hoechstens so viele Dateien in einer Anfrage - so viel darf sie tragen, geprueft, bevor Django sie liest.
MAX_PER_REQUEST = 10
MAX_REQUEST_BYTES = MAX_BYTES * MAX_PER_REQUEST
INTERNAL_PREFIX = "/protected-media/"

#: Was der Browser anzeigen darf - erkannt an den ersten Bytes.
SHOWN = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"%PDF-", "application/pdf"),
)


class AttachmentError(ValueError):
    """Eine Meldung fuer den, der hochlaedt."""


def detect(head: bytes) -> str:
    for magic, kind in SHOWN:
        if head.startswith(magic):
            return kind
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return "application/octet-stream"


def store(task, uploaded, user) -> TaskAttachment:
    """Eine hochgeladene Datei (`UploadedFile` oder etwas mit `.name` und `.read()`) an die Aufgabe."""
    if TaskAttachment.objects.filter(task=task).count() >= MAX_FILES:
        raise AttachmentError(tr("Höchstens {max_files} Dateien je Aufgabe.", max_files=MAX_FILES))
    data = uploaded.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise AttachmentError(tr("Die Datei ist zu gross (höchstens {mb} MB).", mb=MAX_BYTES // (1024 * 1024)))
    if not data:
        raise AttachmentError(tr("Die Datei ist leer."))
    name = os.path.basename(str(getattr(uploaded, "name", "") or "datei").replace("\\", "/"))[:255] or "datei"
    attachment = TaskAttachment(user=user if getattr(user, "is_authenticated", False) else None, task=task,
                                name=name, size=len(data), content_type=detect(data[:16]))
    attachment.file.save(name, ContentFile(data), save=False)
    attachment.save()
    return attachment


def attachment_out(attachment: TaskAttachment) -> dict:
    return {"id": str(attachment.id), "task_id": str(attachment.task_id), "name": attachment.name,
            "size": attachment.size, "content_type": attachment.content_type, "user_id": attachment.user_id,
            "created_at": attachment.created_at.isoformat(), "portal_visible": attachment.portal_visible,
            "url": f"/api/projekte/attachments/{attachment.id}"}


def serve(attachment: TaskAttachment, *, download: bool = False):
    """Die Datei - angezeigt, wenn sie ein Bild oder PDF ist und nicht `download`, sonst als Download."""
    inline = not download and attachment.content_type != "application/octet-stream"
    if getattr(settings, "USE_X_ACCEL_REDIRECT", False):
        response = HttpResponse(status=200)
        response["X-Accel-Redirect"] = INTERNAL_PREFIX + attachment.file.name
    else:
        try:
            response = FileResponse(attachment.file.open("rb"))
        except (FileNotFoundError, OSError) as error:
            raise HttpError(404, tr("Diese Datei gibt es nicht mehr.")) from error
    response["Content-Type"] = attachment.content_type
    response["Content-Disposition"] = f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(attachment.name)}"
    response["X-Content-Type-Options"] = "nosniff"
    # Ein Anhang ist nie eine Seite der WebSuite - auch wenn ein Browser ihn doch als HTML naehme.
    response["Content-Security-Policy"] = "sandbox"
    response["Cache-Control"] = "private, max-age=3600"
    return response


@receiver(post_delete, sender=TaskAttachment, dispatch_uid="projekte_attachment_file")
def remove_file(sender, instance, **kwargs):
    """Die Datei geht mit der Zeile - erst nach dem Speichern, sonst fehlte sie bei einem Rueckrollen."""
    name = instance.file.name if instance.file else ""
    if name:
        storage = instance.file.storage
        transaction.on_commit(lambda: storage.delete(name))
