"""
Wohin eine Datei eines Gespraechs geht - und wie sie dort hinkommt.

`nextcloud` (Voreinstellung): in den Kundenordner, wenn die Organisation einen hat und `crm.nextcloud`
an ist (`crm/public.organization_folder` liefert sonst nichts); sonst lokal. `local`: immer lokal.
Scheitert Nextcloud, wird die Datei nicht still lokal abgelegt - die Meldung sagt es, und man kann es
noch einmal versuchen oder die Ablage umstellen.
"""

from __future__ import annotations

from django.db import transaction

from core.backend.i18n import tr
from modules.crm.public import organization_folder

from . import files, options
from .models import Conversation, ConversationFile
from .webdav import Files, NextcloudError, subfolder


def target(organization_id) -> dict:
    """`{"storage": "nextcloud", "path": …}` oder `{"storage": "local"}`."""
    if options.current()["storage"] == "nextcloud":
        folder = organization_folder(organization_id)
        if folder:
            return {"storage": ConversationFile.NEXTCLOUD, "connection_id": folder["connection_id"],
                    "path": folder["path"], "url": folder["url"]}
    return {"storage": ConversationFile.LOCAL}


def check(uploaded, limit: int) -> dict:
    """Name, Art, Typ und Text einer hochgeladenen Datei - `files.FileError`, wenn sie nicht geht."""
    name = files.clean_name(getattr(uploaded, "name", ""))
    size = int(getattr(uploaded, "size", 0) or 0)
    if size <= 0:
        raise files.FileError(tr("Die Datei {name} ist leer.", name=name))
    if size > limit:
        raise files.FileError(tr("Die Datei {name} ist zu gross (höchstens {mb} MB).", name=name,
                                 mb=limit // (1024 * 1024)))
    uploaded.seek(0)
    head = uploaded.read(64)
    uploaded.seek(0)
    kind, content_type = files.detect(name, head, uploaded)
    return {"name": name, "size": size, "kind": kind, "content_type": content_type,
            "text": files.extract_text(name, content_type, uploaded)}


def store(conversation: Conversation, uploads: list, user) -> list[ConversationFile]:
    """Alle Dateien pruefen, dann ablegen - eine, die nicht geht, haelt alle auf (nichts halb gespeichert)."""
    limit = options.max_bytes()
    if conversation.files.count() + len(uploads) > files.MAX_FILES:
        raise files.FileError(tr("Höchstens {max} Dateien je Gespräch.", max=files.MAX_FILES))
    checked = [(uploaded, check(uploaded, limit)) for uploaded in uploads]
    where = target(conversation.organization_id)
    stored = []
    if where["storage"] == ConversationFile.NEXTCLOUD:
        client = Files.for_id(where["connection_id"])
        day = conversation.occurred_at.date().isoformat()
        folder = f"{where['path'].rstrip('/')}/{subfolder(day, conversation.kind_label or conversation.kind)}"
        client.make_folders(folder)
        for uploaded, info in checked:
            placed = client.put_new(folder, info["name"], uploaded, info["size"], info["content_type"])
            record = ConversationFile(
                conversation=conversation, user=user, name=placed["name"], size=info["size"], kind=info["kind"],
                content_type=info["content_type"], storage=ConversationFile.NEXTCLOUD, text=info["text"],
                nextcloud_connection_id=where["connection_id"], nextcloud_path=placed["path"],
                nextcloud_url=placed["url"],
            )
            record.save()
            stored.append(record)
        return stored
    with transaction.atomic():
        for uploaded, info in checked:
            record = ConversationFile(
                conversation=conversation, user=user, name=info["name"], size=info["size"], kind=info["kind"],
                content_type=info["content_type"], storage=ConversationFile.LOCAL, text=info["text"],
            )
            uploaded.seek(0)
            # Django schreibt in Stuecken aus dem Zwischenspeicher - nie die ganze Datei in den Speicher.
            record.file.save(info["name"], uploaded, save=False)
            record.save()
            stored.append(record)
    return stored


def serve(record: ConversationFile, request, *, download: bool = False):
    if record.storage == ConversationFile.NEXTCLOUD:
        client = Files.for_id(record.nextcloud_connection_id)
        upstream, chunks = client.open(record.nextcloud_path, request.headers.get("Range", ""))
        return files.serve_stream(record, upstream, chunks, download=download)
    if not record.file:
        raise NextcloudError(tr("Die Datei fehlt."))
    return files.serve_local(record, request, download=download)


def remove_local(sender, instance, **kwargs):
    """Die Datei geht mit der Zeile - erst nach dem Speichern, sonst fehlte sie bei einem Rueckrollen.
    In Nextcloud bleibt sie im Kundenordner liegen. `post_delete` kommt fuer jedes Modell - nur unsere."""
    if sender is not ConversationFile:
        return
    name = instance.file.name if instance.file else ""
    if name:
        storage = instance.file.storage
        transaction.on_commit(lambda: storage.delete(name))
