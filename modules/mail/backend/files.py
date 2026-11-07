"""
Anhaenge von Mails - speichern und ausliefern wie die Anhaenge der Tickets.

- **Typ am Inhalt erkannt** (die ersten Bytes): Bilder und PDF zeigt der Browser an, alles andere
  kommt als Download mit `nosniff`. Eine HTML- oder SVG-Datei aus einer Mail laeuft so nie als
  Seite der WebSuite.
- **Immer** `Content-Security-Policy: sandbox` - auch wenn ein Browser den Typ doch anders naehme.
- Im Betrieb liefert Caddy aus (`X-Accel-Redirect`), in der Entwicklung Django.

Dieselbe Erkennung steht in den Tickets (`tickets/attachments.py`); ein gemeinsamer Baustein ist ein
Punkt in Core 1.3.8.
"""

from __future__ import annotations

from urllib.parse import quote

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.http import FileResponse, HttpResponse

from .models import Attachment, Message

INTERNAL_PREFIX = "/protected-media/"

SHOWN = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"%PDF-", "application/pdf"),
)


def detect(head: bytes) -> str:
    for magic, kind in SHOWN:
        if head.startswith(magic):
            return kind
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return "application/octet-stream"


def store(message: Message, name: str, content: bytes) -> Attachment:
    attachment = Attachment(message=message, name=(name or "anhang")[:255], size=len(content),
                            content_type=detect(content[:16]))
    attachment.file.save(attachment.name, ContentFile(content), save=False)
    attachment.save()
    return attachment


def read(attachment: Attachment) -> bytes:
    with attachment.file.open("rb") as handle:
        return handle.read()


def serve(attachment: Attachment, *, download: bool = False):
    inline = not download and attachment.content_type != "application/octet-stream"
    disposition = f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(attachment.name)}"
    if getattr(settings, "USE_X_ACCEL_REDIRECT", False):
        response = HttpResponse(status=200)
        response["X-Accel-Redirect"] = INTERNAL_PREFIX + attachment.file.name
    else:
        response = FileResponse(attachment.file.open("rb"))
    response["Content-Type"] = attachment.content_type
    response["Content-Disposition"] = disposition
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox"
    response["Cache-Control"] = "private, max-age=3600"
    return response


@receiver(post_delete, sender=Attachment, dispatch_uid="mail_attachment_file")
def remove_file(sender, instance, **kwargs):
    """Die Datei geht mit der Zeile - erst nach dem Speichern."""
    name = instance.file.name if instance.file else ""
    if name:
        storage = instance.file.storage
        transaction.on_commit(lambda: storage.delete(name))
