"""
Anhänge an Tickets - hochladen, prüfen, ausliefern, aufräumen.

- **Grösse:** höchstens `MAX_BYTES`; gelesen wird nie mehr als das plus ein Byte.
- **Typ:** am Inhalt erkannt (die ersten Bytes), nicht an Name oder Angabe des Browsers. Bilder und
  PDF zeigt der Browser an; alles andere kommt nur als Download mit `nosniff` - so wird eine
  hochgeladene HTML- oder SVG-Datei nie als Seite unserer Adresse ausgeführt.
- **Ausliefern** wie die Aufnahmen der Skripte: im Betrieb übernimmt Caddy (`X-Accel-Redirect` auf
  `/protected-media/`), in der Entwicklung streamt Django. Wer was sehen darf, prüft der Aufrufer
  (Team: jedes Konto; Kunde: nur seine Organisation und nur, was am Eintrag sichtbar ist).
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

from .models import Ticket, TicketAttachment, TicketEvent
from core.backend.i18n import tr

MAX_BYTES = 20 * 1024 * 1024
#: Höchstens so viele Dateien je Eintrag.
MAX_FILES = 10
#: So viel darf eine Anfrage mit Anhängen tragen - geprüft, bevor Django sie liest.
MAX_REQUEST_BYTES = MAX_BYTES * MAX_FILES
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
    """Eine Meldung für den, der hochlädt."""


def detect(head: bytes) -> str:
    for magic, kind in SHOWN:
        if head.startswith(magic):
            return kind
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return "application/octet-stream"


def store(ticket: Ticket, event: TicketEvent, uploaded, user, *, source: str = "", external_id: str = "") -> TicketAttachment:
    """Eine hochgeladene Datei (`UploadedFile` oder etwas mit `.name` und `.read()`) an den Eintrag."""
    if event.ticket_id != ticket.pk:
        raise AttachmentError(tr("Der Eintrag gehört zu einem anderen Ticket."))
    if event.attachments.count() >= MAX_FILES:
        raise AttachmentError(tr("Höchstens {max_files} Dateien je Eintrag.", max_files=MAX_FILES))
    data = uploaded.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise AttachmentError(tr("Die Datei ist zu gross (höchstens {mb} MB).", mb=MAX_BYTES // (1024 * 1024)))
    if not data:
        raise AttachmentError(tr("Die Datei ist leer."))
    name = os.path.basename(getattr(uploaded, "name", "") or "datei")[:255] or "datei"
    attachment = TicketAttachment(
        user=user if getattr(user, "is_authenticated", False) else None, ticket=ticket, event=event,
        name=name, size=len(data), content_type=detect(data[:16]), source=source, external_id=external_id,
    )
    attachment.file.save(name, ContentFile(data), save=False)
    attachment.save()
    Ticket.objects.filter(pk=ticket.pk).update(updated_at=attachment.created_at)
    return attachment


def attachment_out(attachment: TicketAttachment, url: str) -> dict:
    return {"id": str(attachment.id), "name": attachment.name, "size": attachment.size,
            "content_type": attachment.content_type, "event_id": str(attachment.event_id), "url": url}


def serve(attachment: TicketAttachment, *, download: bool = False):
    """Die Datei - angezeigt, wenn sie ein Bild oder PDF ist und nicht `download`, sonst als Download."""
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
    # Ein Anhang ist nie eine Seite der WebSuite - auch wenn ein Browser ihn doch als HTML naehme.
    response["Content-Security-Policy"] = "sandbox"
    response["Cache-Control"] = "private, max-age=3600"
    return response


@receiver(post_delete, sender=TicketAttachment, dispatch_uid="tickets_attachment_file")
def remove_file(sender, instance, **kwargs):
    """Die Datei geht mit der Zeile - erst nach dem Speichern, sonst fehlte sie bei einem Rückrollen."""
    name = instance.file.name if instance.file else ""
    if name:
        storage = instance.file.storage
        transaction.on_commit(lambda: storage.delete(name))
