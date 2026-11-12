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


from django.core.files.base import ContentFile
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from core.backend.platform import files as core_files

from .models import Attachment, Message


def detect(head: bytes) -> str:
    """Der Typ am Inhalt - der Baustein des Core (`platform/files.py`)."""
    return core_files.detect(head)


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
    return core_files.serve(attachment.file, attachment.name, attachment.content_type, download=download)


@receiver(post_delete, sender=Attachment, dispatch_uid="mail_attachment_file")
def remove_file(sender, instance, **kwargs):
    """Die Datei geht mit der Zeile - erst nach dem Speichern."""
    name = instance.file.name if instance.file else ""
    if name:
        storage = instance.file.storage
        transaction.on_commit(lambda: storage.delete(name))
