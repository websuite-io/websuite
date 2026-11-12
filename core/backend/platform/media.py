"""
Medien im Core (Core 1.3.11, `docs/roadmap/v1-3-11/medien.md`) - Bilder, Video, Audio und Dateien in Inhalten.

Der Core speichert, erkennt den Typ, liefert aus und raeumt auf; **wer lesen und schreiben darf, sagt das Modul**,
dem der Ort gehoert (`register_media_access`). Ein **Ort** ist `<modul>[.<erweiterung>].<art>:<kennung>`
(`learn.lesson:42`); das Modul wird aus ihm abgeleitet, nie vom Browser genannt.

- **Hochladen:** `PUT /api/core-media?place=…&name=…` mit der Datei als rohem Koerper. Django liest fuer CSRF dann
  nichts (Token im Kopf), und `upload` prueft Ort, `module_usable`, `write` und `Content-Length`, **bevor** ein Byte
  gelesen wird. Gelesen wird in Bloecken, nie die ganze Datei im Speicher.
- **Ausliefern:** `GET /api/core-media/<id>` - jeder Fehler ist dasselbe 404 (keine Aufzaehlung). Im Betrieb
  liefert Caddy (`X-Accel-Redirect`, Byte-Ranges), sonst `files.serve` mit `Range`.
- **Speichern** eines Dokuments im Modul: `sync(user, place, *docs)` - jede Kennung muss zu diesem Ort gehoeren,
  nicht mehr genannte werden „unbenutzt“.
- **Loeschen:** `drop(place)` (endgueltig geloeschter Datensatz, ueber `register_media_access(model=…)`).

Ein Weg hinein: `store` (vom Hochladen und der Wiederherstellung) und `sync`. `Media` steht nicht in `/api/db`.
"""

from __future__ import annotations

import logging
import re
import tempfile
import uuid

from django.conf import settings
from django.core.files import File
from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.http import Http404
from django.utils import timezone
from ninja import Router, Schema, Status
from ninja.errors import HttpError

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.platform import blockdoc, files
from core.backend.platform.models import Media
from core.backend.platform.uploads import request_length

log = logging.getLogger(__name__)

MB = 1024 * 1024
#: Grenzen je Datei - nach dem am Inhalt erkannten Typ.
IMAGE_BYTES = 20 * MB
VTT_BYTES = 20 * MB
VIDEO_BYTES = 500 * MB
OTHER_BYTES = 100 * MB
#: Die groesste Grenze - mehr wird vor dem Lesen nie angenommen.
MAX_BYTES = max(IMAGE_BYTES, VTT_BYTES, VIDEO_BYTES, OTHER_BYTES)
CHUNK = 1 * MB
#: Unbenutzt seit so vielen Tagen -> weg (fest, nicht einstellbar).
UNUSED_DAYS = 30
#: Nie in einem gespeicherten Dokument genannt -> nach so vielen Tagen weg.
NEVER_USED_DAYS = 2

PLACE = re.compile(r"^([a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*):([A-Za-z0-9_-]{1,64})$")
PLACE_MAX = 128


def limit_for(content_type: str) -> int:
    if content_type.startswith("image/"):
        return IMAGE_BYTES
    if content_type == files.VTT:
        return VTT_BYTES
    if content_type.startswith("video/"):
        return VIDEO_BYTES
    return OTHER_BYTES


def owner_of(place: str):
    """
    Der Zugriff des Moduls, dem `place` gehoert - oder `None`. Vor dem Doppelpunkt steht `<modul>.<art>`; das Modul
    ist der laengste angemeldete Name, nach dem genau ein Teil (die Art) bleibt: `tickets.wissen.article` gehoert
    der Erweiterung `tickets.wissen`, nie `tickets`.
    """
    from core.backend.registry import MEDIA_ACCESS

    if not isinstance(place, str) or len(place) > PLACE_MAX:
        return None
    match = PLACE.match(place)
    if not match:
        return None
    module, _, kind = match.group(1).rpartition(".")
    return MEDIA_ACCESS.get(module) if module and kind else None


def _allowed(check, user, place: str) -> bool:
    """Eine Pruefung des Moduls - eine Ausnahme zaehlt als „nein“ und wird protokolliert."""
    try:
        return bool(check(user, place))
    except Exception:  # noqa: BLE001 - ein Fehler im Modul gibt nie Zugriff
        log.exception("Medien: Pruefung fuer %s scheiterte", place)
        return False


def _usable(user, module: str) -> bool:
    from core.backend.platform.module_gate import module_usable

    return bool(user and user.is_authenticated) and module_usable(user, module)


def may_read(user, row: Media) -> bool:
    from core.backend.registry import MEDIA_ACCESS

    access = MEDIA_ACCESS.get(row.module)
    return access is not None and _usable(user, row.module) and _allowed(access.read, user, row.place)


def writable(user, place: str):
    """Der Zugriff fuer `place`, wenn `user` dort schreiben darf - sonst `HttpError` (400, 403, 404)."""
    access = owner_of(place)
    if access is None:
        if not isinstance(place, str) or not PLACE.match(place or "") or len(place) > PLACE_MAX:
            raise HttpError(400, tr("Dieser Ort für Dateien ist ungültig."))
        raise HttpError(403, tr("Hier dürfen keine Dateien abgelegt werden."))
    if not _usable(user, access.module):
        raise HttpError(404, tr("Nicht gefunden"))
    if not _allowed(access.write, user, place):
        raise HttpError(403, tr("Hier dürfen keine Dateien abgelegt werden."))
    return access


def store(user, place: str, read, name: str, *, length: int | None = None, media_id: uuid.UUID | None = None) -> Media:
    """
    Eine Datei an `place` ablegen - der eine Weg hinein (Hochladen, Wiederherstellen). `read(n)` liefert hoechstens
    `n` Bytes (`request.read`, eine offene Datei). Prueft Rechte, Typ am Inhalt und Grenze; schreibt in Bloecken in
    eine Zwischendatei unter `DATA_DIR` und von dort in die Ablage.
    """
    access = writable(user, place)
    if length is not None and length > MAX_BYTES:
        raise HttpError(413, tr("Die Datei ist größer als {limit} MB.", limit=MAX_BYTES // MB))
    with tempfile.TemporaryFile(dir=settings.FILE_UPLOAD_TEMP_DIR) as tmp:
        head = b""
        total = 0
        limit = MAX_BYTES
        while True:
            want = CHUNK if length is None else min(CHUNK, length - total)
            if want <= 0:
                break
            block = read(want)
            if not block:
                break
            if len(head) < files.MEDIA_HEAD_BYTES:
                head += block[: files.MEDIA_HEAD_BYTES - len(head)]
                # Die Grenze nach Typ erst, wenn der Kopf ganz da ist - ein kurzer erster Block raet sonst falsch.
                if len(head) >= files.MEDIA_HEAD_BYTES:
                    limit = limit_for(files.detect_media(head))
            total += len(block)
            if total > limit:
                raise HttpError(413, tr("Die Datei ist größer als {limit} MB.", limit=limit // MB))
            tmp.write(block)
        if total == 0:
            raise HttpError(400, tr("Die Datei ist leer."))
        if length is not None and total < length:
            raise HttpError(400, tr("Die Datei kam nicht vollständig an."))
        content_type = files.detect_media(head)
        if total > limit_for(content_type):
            raise HttpError(413, tr("Die Datei ist größer als {limit} MB.", limit=limit_for(content_type) // MB))
        tmp.seek(0)
        row = Media(
            module=access.module, place=place, owner=user if getattr(user, "pk", None) else None,
            name=files.safe_name(name), content_type=content_type, size=total, unused_since=timezone.now(),
        )
        if media_id is not None:
            row.id = media_id
        row.file.save(row.id.hex, File(tmp), save=False)
        try:
            row.save(force_insert=True)
        except Exception:
            row.file.delete(save=False)
            raise
    return row


def find(media_id) -> Media | None:
    try:
        key = uuid.UUID(hex=str(media_id))
    except (ValueError, TypeError, AttributeError):
        return None
    return Media.objects.filter(pk=key).first()


def sync(user, place: str, *docs) -> None:
    """
    Beim Speichern eines Inhalts (im Modul, in seiner Transaktion, nach `blockdoc.validate`): `docs` sind **alle**
    lebenden Dokumente des Orts (Entwurf und veroeffentlicht). Jede genannte Kennung muss zu `place` gehoeren - sonst
    `DataRuleError` (ein Text fuer alle Faelle). Genannte gelten als benutzt, die uebrigen des Orts als unbenutzt -
    ausser ein Dokument hat einen Block, den der Server nicht kennt: dessen Medien kennt er nicht, also bleibt alles.
    """
    access = owner_of(place)
    if access is None:
        raise DataRuleError(tr("Dieser Ort für Dateien ist ungültig."))
    named: set[str] = set()
    unknown = False
    for doc in docs:
        if doc is None:
            continue
        named |= blockdoc.media_ids(doc)
        unknown = unknown or blockdoc.has_unknown_blocks(doc)
    keys = set()
    for media_id in named:
        try:
            keys.add(uuid.UUID(hex=media_id))
        except ValueError:
            raise DataRuleError(tr("Eine Datei gehört nicht zu diesem Inhalt – bitte neu hochladen.")) from None
    rows = Media.objects.filter(module=access.module, place=place)
    if keys and rows.filter(pk__in=keys).count() != len(keys):
        raise DataRuleError(tr("Eine Datei gehört nicht zu diesem Inhalt – bitte neu hochladen."))
    now = timezone.now()
    if keys:
        rows.filter(pk__in=keys, used_at__isnull=True).update(used_at=now)
        rows.filter(pk__in=keys).exclude(unused_since=None).update(unused_since=None)
    if not unknown:
        rows.exclude(pk__in=keys).filter(unused_since=None).update(unused_since=now)


def drop(place: str) -> int:
    """Alle Medien eines Orts weg - der Datensatz ist endgueltig geloescht. Die Dateien gehen nach dem Commit."""
    deleted, _ = Media.objects.filter(place=place).delete()
    return deleted


def drop_module(module: str) -> int:
    """Alle Medien eines Moduls (und seiner Erweiterungen) weg - beim Deinstallieren mit Loeschen der Tabellen."""
    deleted, _ = Media.objects.filter(module=module).delete()
    deleted_ext, _ = Media.objects.filter(module__startswith=f"{module}.").delete()
    return deleted + deleted_ext


def cleanup(now=None) -> str:
    """
    Taeglich (`core.media.cleanup`): unbenutzt seit `UNUSED_DAYS` Tagen und nie gespeichert seit `NEVER_USED_DAYS`
    Tagen -> weg. Nur Dateien eingeschalteter Module - ist eines aus, ruht seine Frist.
    """
    from datetime import timedelta

    from django.db.models import Q

    from core.backend.registry.state import is_enabled

    now = now or timezone.now()
    stale = Q(unused_since__lt=now - timedelta(days=UNUSED_DAYS)) | Q(
        used_at__isnull=True, created_at__lt=now - timedelta(days=NEVER_USED_DAYS)
    )
    modules = set(Media.objects.filter(stale).values_list("module", flat=True).distinct())
    total = 0
    for module in sorted(modules):
        if not is_enabled(module):
            continue
        deleted, _ = Media.objects.filter(stale, module=module).delete()
        total += deleted
    return f"{total} Medien gelöscht" if total else "nichts zu löschen"


@receiver(post_delete, sender=Media, dispatch_uid="core.media.file")
def _remove_file(sender, instance: Media, **kwargs):
    # Erst nach dem Commit: rollt die Transaktion zurueck, ist die Zeile wieder da - und muss ihre Datei haben.
    if instance.file:
        name, storage = instance.file.name, instance.file.storage
        transaction.on_commit(lambda: storage.delete(name))


# --- Sicherung -------------------------------------------------------------------------------------------------


class MediaBackup:
    """
    Die Medien eines Moduls in der Sicherung - je angemeldetem Modul ein Beitrag (`register_media_access`), damit
    der Filter je Modul der Sicherung greift (`backup.contributions`).

    - **Hinaus** nur Dateien an Orten, die das Konto lesen darf (`read` des Moduls), mit ihrem Stand (benutzt oder
      nicht).
    - **Herein** nur wie beim Hochladen (`store`): `write` am Ort, Typ am Inhalt, Grenzen. Die Kennung bleibt, damit
      die Dokumente der Sicherung sie finden; ist sie belegt, bleibt die vorhandene (dieselbe Datei).
    - Nach den Zeilen der Module (`order` 995): ein Ort gehoert einem Datensatz, der dann schon da ist.
    - `clear` loescht nichts: Medien gehen mit ihrem Datensatz.
    """

    order = 995

    def __init__(self, module: str):
        self.module = module
        self.section = f"core_media.{module}"

    def tables(self):
        return ()

    def _rows(self, user):
        rows = Media.objects.filter(module=self.module)
        allowed = [place for place in rows.values_list("place", flat=True).distinct() if self._readable(user, place)]
        return rows.filter(place__in=allowed)

    def _readable(self, user, place: str) -> bool:
        access = owner_of(place)
        return access is not None and access.module == self.module and _allowed(access.read, user, place)

    def export(self, user):
        from core.backend.database.tables import Table

        table = Table(Media, ("id", "place", "name", "content_type", "size", "file", "in_use"),
                      column_source={"file": "file.name"})
        yield self.section, table, self._rows(user).order_by("created_at")

    def files(self, user):
        for row in self._rows(user).iterator():
            yield row.file.name, row.file

    def file_stats(self, user):
        from django.db.models import Count, Sum

        stats = self._rows(user).aggregate(count=Count("id"), bytes=Sum("size"))
        return stats["count"] or 0, stats["bytes"] or 0

    def clear(self, user) -> None:
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths) -> dict[str, int]:
        import io

        written = 0
        present = set(Media.objects.values_list("pk", flat=True))
        for row in data.get(self.section) or []:
            if not isinstance(row, dict):
                continue
            try:
                key = uuid.UUID(str(row.get("id") or ""))
            except ValueError:
                continue
            place = str(row.get("place") or "")
            access = owner_of(place)
            if key in present or access is None or access.module != self.module:
                continue
            content = open_file(str(row.get("file") or ""))
            if not content:
                continue
            try:
                stored = store(user, place, io.BytesIO(content).read, str(row.get("name") or ""),
                               length=len(content), media_id=key)
            except HttpError:
                continue
            written_paths.append(stored.file.name)
            if row.get("in_use") is True:
                now = timezone.now()
                Media.objects.filter(pk=stored.pk).update(used_at=now, unused_since=None)
            present.add(key)
            written += 1
        return {self.section: written} if written else {}


# --- HTTP ------------------------------------------------------------------------------------------------------

router = Router()


class MediaOut(Schema):
    id: str
    name: str
    content_type: str
    size: int


@router.put("", response={201: MediaOut})
def upload(request, place: str, name: str = ""):
    """Eine Datei hochladen - der Koerper ist die Datei. Rechte und Laenge vor dem ersten gelesenen Byte."""
    writable(request.user, place)
    length = request_length(request)
    if length <= 0:
        raise HttpError(411, tr("Die Länge der Datei fehlt."))
    if length > MAX_BYTES:
        raise HttpError(413, tr("Die Datei ist größer als {limit} MB.", limit=MAX_BYTES // MB))
    row = store(request.user, place, request.read, name, length=length)
    return Status(201, {"id": row.id.hex, "name": row.name, "content_type": row.content_type, "size": row.size})


@router.get("/{media_id}")
def download(request, media_id: str, download: bool = False):
    """Eine Datei ausliefern - unbekannt, fremd, Modul aus oder nicht frei: dasselbe 404."""
    row = find(media_id)
    if row is None or not may_read(request.user, row):
        raise Http404
    return files.serve(
        row.file, row.name, row.content_type, download=download, cache="private, no-cache",
        request=request, shown=files.MEDIA_SHOWN,
    )
