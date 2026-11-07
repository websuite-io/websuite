"""
Dateien an Bausteinen - Antworten auf Fragen der Art „Datei“ (Logo, Styleguide, Fotos).

Nach dem Muster der Anhaenge an Aufgaben: hoechstens `MAX_BYTES` je Datei und `MAX_FILES` je Baustein,
gelesen nie mehr als die Grenze plus ein Byte; Typ am Inhalt (`projekte/public.detect_file_type`), nie am
Namen; ausgeliefert mit `serve_attachment` (`nosniff`, `sandbox`, Bilder und PDF angezeigt, sonst
Download) - nie als Seite. Wer was sehen darf, prueft `api.py` ueber `base_queryset`.
"""

from __future__ import annotations

import os

from django.core.files.base import ContentFile
from django.db import transaction

from core.backend.i18n import tr

MAX_BYTES = 20 * 1024 * 1024
MAX_FILES = 30
MAX_PER_REQUEST = 10
MAX_REQUEST_BYTES = MAX_BYTES * MAX_PER_REQUEST

SAFE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".txt", ".csv", ".docx", ".xlsx", ".pptx",
                   ".odt", ".ods", ".odp", ".zip", ".mp4", ".mov"}
# Keine `.svg`, `.html` o. ae. auf der Platte - der Name, den man sieht und herunterlaedt, bleibt der echte.


class FileError(ValueError):
    """Eine Meldung fuer den, der hochlaedt."""


def store(asset, question_id: str, uploaded, user):
    from modules.projekte.public import detect_file_type

    from .models import AssetFile

    kinds = {q["id"]: q["kind"] for q in asset.asset_type.questions}
    if kinds.get(question_id) != "file":
        raise FileError(tr("Zu dieser Frage gehören keine Dateien."))
    if AssetFile.objects.filter(asset=asset).count() >= MAX_FILES:
        raise FileError(tr("Höchstens {max_files} Dateien je Baustein.", max_files=MAX_FILES))
    data = uploaded.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise FileError(tr("Die Datei ist zu gross (höchstens {mb} MB).", mb=MAX_BYTES // (1024 * 1024)))
    if not data:
        raise FileError(tr("Die Datei ist leer."))
    name = os.path.basename(str(getattr(uploaded, "name", "") or "datei").replace("\\", "/"))[:255] or "datei"
    record = AssetFile(user=user if getattr(user, "is_authenticated", False) else None, asset=asset,
                       question_id=question_id, name=name, size=len(data), content_type=detect_file_type(data[:16]))
    record.file.save(name, ContentFile(data), save=False)
    record.save()
    return record


def file_out(record) -> dict:
    return {"id": str(record.pk), "asset_id": str(record.asset_id), "question_id": record.question_id,
            "name": record.name, "size": record.size, "content_type": record.content_type,
            "user_id": record.user_id, "created_at": record.created_at.isoformat(),
            "url": f"/api/projekte/bausteine/files/{record.pk}"}


def remove_file(sender, instance, **kwargs):
    """Die Datei geht mit der Zeile - nach dem Speichern. `post_delete` kommt fuer jedes Modell - nur unsere."""
    from .models import AssetFile

    if sender is not AssetFile:
        return
    name = instance.file.name if instance.file else ""
    if name:
        storage = instance.file.storage
        transaction.on_commit(lambda: storage.delete(name))
