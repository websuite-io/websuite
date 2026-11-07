"""
Dokumente aus dem Nextcloud-Ordner der Organisation (Kunden-Portal 1.0).

Hat die Organisation einen Kundenordner (`crm/public.organization_folder`, gefuehrt von `crm.nextcloud`)
und hat das Unternehmen es eingeschaltet (`DocumentSettings.nextcloud`), zeigt das Portal zusaetzlich:

- was im freigegebenen Unterordner liegt (`nextcloud_folder`, Vorgabe „Freigegeben“) - nur Dateien,
  eine Stufe, keine Unterordner;
- was Kunden hochgeladen haben (`nextcloud_upload_folder`, Vorgabe „Vom Kunden“) - dorthin gehen ihre
  Uploads, solange der Ordner gilt (statt unter `MEDIA_ROOT`).

**Pfade.** Der Kundenordner wird noch einmal gesaeubert (`clean_path`), die Unterordner beim Speichern
und hier (`join`); eine Datei wird nur ausgeliefert, wenn sie in der Liste des Ordners steht - die
Kennung (`nc-s-…`, `nc-c-…`) traegt nur den Namen, nie einen Pfad. So kommt nichts von ausserhalb des
Kundenordners ins Portal.

**Zwischenspeicher.** Die Liste je Unternehmen, Organisation und Ordner haelt `LIST_SECONDS` (Django-Cache);
ein Upload leert sie.

**Rechte.** Wie ein Dokument ohne Projekt: jeder Zugang der Organisation in diesem Unternehmen sieht sie;
loeschen kann man sie im Portal nicht (das geht in Nextcloud). Hochladen wie sonst: Einstellung,
schreibender Zugang, gebremst.

**Gleichzeitige Downloads.** Eine Datei aus Nextcloud fliesst durch den Server - der Thread bleibt
belegt, solange der Browser liest, auch wenn er absichtlich langsam liest. Darum je Arbeitsprozess
hoechstens `STREAMS_PER_PROCESS` solche Downloads und je Zugang `STREAMS_PER_ACCESS`; darueber 429
mit Meldung. Gezaehlt im Prozess, weil es um dessen Threads geht (gunicorn: 3 Prozesse x 4 Threads -
mindestens die Haelfte bleibt frei). Freigegeben wird, wenn die Antwort endet oder abbricht (`close`).

**Aus heisst aus.** Ist `crm.nextcloud` aus, liefert `organization_folder` nichts; ist
`kundenportal.dokumente` aus, gibt es die Endpunkte nicht - in beiden Faellen kein Abruf nach aussen.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import logging
import mimetypes
import os
import threading
import time
from dataclasses import dataclass
from itertools import chain
from urllib.parse import quote

from django.core.cache import cache
from django.http import StreamingHttpResponse
from ninja.errors import HttpError

from core.backend.i18n import tr
from core.backend.outbound.webdav import FORBIDDEN, PathError, WebDav, WebDavError, clean_name, clean_path, join
from core.backend.platform import connections
from modules.crm.public import organization_folder

from .models import DocumentSettings

log = logging.getLogger(__name__)

PURPOSE = "kundenportal.dokumente"
#: So gross darf eine Datei aus Nextcloud sein, die das Portal durchreicht.
MAX_DOWNLOAD = 500 * 1024 * 1024
#: So lange gilt die Liste eines Ordners.
LIST_SECONDS = 60
SHARED, CUSTOMER = "s", "c"
#: Downloads aus Nextcloud, die ein Arbeitsprozess gleichzeitig durchreicht - insgesamt und je Zugang.
STREAMS_PER_PROCESS = 2
STREAMS_PER_ACCESS = 1
#: Danach zaehlt ein Download nicht mehr mit (500 MB mit 150 kB/s).
STREAM_MAX_SECONDS = 3600
PREFIX = "nc-"
MAX_NAME = 255


class StorageUnavailable(Exception):
    """Nextcloud ist gerade nicht erreichbar - das Portal zeigt den Rest und sagt es."""


@dataclass(frozen=True)
class Source:
    client: WebDav
    company_id: str
    organization_id: str
    folders: dict  # {SHARED: pfad, CUSTOMER: pfad}

    def cache_key(self, area: str) -> str:
        digest = hashlib.sha256(f"{self.client.root}|{self.folders[area]}".encode()).hexdigest()[:24]
        return f"kundenportal-dokumente:nc:{self.company_id}:{self.organization_id}:{area}:{digest}"


def source(scope) -> Source | None:
    """Der Nextcloud-Ordner fuer diesen Zugang - `None`, wenn es keinen gibt oder er nicht gilt."""
    if not scope.company_id:
        return None
    settings = DocumentSettings.objects.filter(company_id=scope.company_id, nextcloud=True).first()
    if settings is None:
        return None
    folder = organization_folder(scope.organization_id)
    if not folder:
        return None
    connection = connections.get(folder.get("connection_id"), "nextcloud")
    username = str(((connection.options or {}) if connection else {}).get("username") or "")
    if connection is None or not connection.url or not username or not connection.secret:
        return None
    try:
        base = clean_path(folder.get("path") or "")
        if not base:
            return None
        folders = {SHARED: join(base, settings.nextcloud_folder), CUSTOMER: join(base, settings.nextcloud_upload_folder)}
    except PathError:
        return None
    if any(path == base for path in folders.values()):
        return None  # nie der ganze Kundenordner
    client = WebDav.nextcloud(connection.url, username, connection.secret, purpose=PURPOSE, service="Nextcloud")
    return Source(client, str(scope.company_id), str(scope.organization_id), folders)


def _id(area: str, name: str) -> str:
    return PREFIX + area + "-" + base64.urlsafe_b64encode(name.encode()).decode().rstrip("=")


def parse_id(document_id: str) -> tuple[str, str] | None:
    """`(bereich, name)` aus `nc-s-…` - `None`, wenn es keine gueltige Kennung ist."""
    text = str(document_id or "")
    if not text.startswith(PREFIX) or len(text) > 600:
        return None
    area, _, encoded = text[len(PREFIX):].partition("-")
    if area not in (SHARED, CUSTOMER) or not encoded:
        return None
    try:
        name = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4)).decode()
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return None
    if not name or "/" in name or name in (".", "..") or FORBIDDEN.search(name) or len(name) > MAX_NAME:
        return None
    return area, name


def _listing(src: Source, area: str) -> list[dict]:
    key = src.cache_key(area)
    found = cache.get(key)
    if found is not None:
        return found
    try:
        entries = src.client.list(src.folders[area]) or []
    except WebDavError as error:
        log.warning("Nextcloud-Ordner fuer das Portal nicht lesbar (%s): %s", src.organization_id, error)
        raise StorageUnavailable() from error
    found = [{"name": e.name, "size": e.size, "modified": e.modified, "content_type": e.content_type}
             for e in entries if not e.folder and e.name and len(e.name) <= MAX_NAME and e.size <= MAX_DOWNLOAD]
    found.sort(key=lambda f: f["modified"], reverse=True)
    cache.set(key, found, LIST_SECONDS)
    return found


def document_out(area: str, item: dict) -> dict:
    kind = (mimetypes.guess_type(item["name"])[0] or "application/octet-stream")[:100]
    title = os.path.splitext(item["name"])[0].strip() or item["name"]
    return {"id": _id(area, item["name"]), "title": title[:200], "name": item["name"], "size": item["size"],
            "content_type": kind, "created_at": item["modified"] or "", "from_customer": area == CUSTOMER,
            "project_id": "", "admins_only": False, "mine": False, "source": "nextcloud"}


def documents(scope) -> tuple[list[dict], bool]:
    """`(dokumente, vollstaendig)` - nicht vollstaendig, wenn Nextcloud gerade nicht antwortet."""
    src = source(scope)
    if src is None:
        return [], True
    out, complete = [], True
    for area in (SHARED, CUSTOMER):
        try:
            out += [document_out(area, item) for item in _listing(src, area)]
        except StorageUnavailable:
            complete = False
    return out, complete


_streams_lock = threading.Lock()
#: Die laufenden Downloads dieses Prozesses.
_slots: set["_Slot"] = set()


class _Slot:
    """Ein Platz fuer einen Download - `release` gibt ihn zurueck, auch zweimal aufgerufen nur einmal."""

    def __init__(self, key: str):
        self.key, self.since = key, time.monotonic()

    def release(self) -> None:
        with _streams_lock:
            _slots.discard(self)


def take_slot(key: str) -> _Slot:
    """
    Einen Platz nehmen - sonst 429: zu viele gleichzeitig, fuer diesen Zugang oder fuer den Prozess. Ein
    Platz, der laenger als `STREAM_MAX_SECONDS` belegt ist, zaehlt nicht mehr - ginge eine Freigabe je
    verloren, sperrte sie sonst den Prozess fuer immer.
    """
    with _streams_lock:
        oldest = time.monotonic() - STREAM_MAX_SECONDS
        for stale in [slot for slot in _slots if slot.since < oldest]:
            _slots.discard(stale)
        if len(_slots) >= STREAMS_PER_PROCESS or sum(slot.key == key for slot in _slots) >= STREAMS_PER_ACCESS:
            raise HttpError(429, tr("Gerade laufen zu viele Downloads. Bitte gleich noch einmal."))
        slot = _Slot(key)
        _slots.add(slot)
    return slot


class _Stream:
    """
    Der Inhalt der Antwort: die Stuecke aus Nextcloud. Django ruft `close` am Ende jeder Antwort - auch
    wenn der Browser abbricht oder nie zu lesen beginnt; dann endet der Abruf und der Platz wird frei.
    """

    def __init__(self, first: bytes, chunks, slot: _Slot):
        self.first, self.chunks, self.slot = first, chunks, slot

    def __iter__(self):
        try:
            yield from chain([self.first], self.chunks)
        finally:
            self.close()

    def close(self) -> None:
        try:
            self.chunks.close()
        finally:
            self.slot.release()


def serve(scope, document_id: str, *, download: bool = False, detect=None, holder: str = ""):
    """
    Die Datei, durch den Server gereicht - nur, wenn sie in der Liste des Ordners steht. `holder`: wer
    laedt (Konto), fuer die Grenze gleichzeitiger Downloads je Zugang.
    """
    parsed = parse_id(document_id)
    src = source(scope) if parsed else None
    if parsed is None or src is None:
        raise HttpError(404, tr("Dieses Dokument gibt es nicht."))
    area, name = parsed
    try:
        listed = {item["name"] for item in _listing(src, area)}
    except StorageUnavailable as error:
        raise HttpError(502, tr("Die Ablage ist gerade nicht erreichbar. Bitte später noch einmal.")) from error
    if name not in listed:
        raise HttpError(404, tr("Dieses Dokument gibt es nicht."))
    slot = take_slot(str(holder))
    try:
        upstream, chunks = src.client.open(join(src.folders[area]) + "/" + name, max_bytes=MAX_DOWNLOAD)
    except (WebDavError, PathError) as error:
        slot.release()
        log.warning("Datei aus Nextcloud fuer das Portal nicht lesbar: %s", error)
        if getattr(error, "status", None) == 404:
            raise HttpError(404, tr("Diese Datei gibt es nicht mehr.")) from error
        raise HttpError(502, tr("Die Ablage ist gerade nicht erreichbar. Bitte später noch einmal.")) from error
    except BaseException:
        slot.release()
        raise
    try:
        first = next(chunks, b"")
    except Exception as error:  # noqa: BLE001 - Grenze oder Netz: nichts halb ausliefern
        chunks.close()
        slot.release()
        raise HttpError(502, tr("Die Ablage ist gerade nicht erreichbar. Bitte später noch einmal.")) from error
    content_type = detect(first[:16]) if detect else "application/octet-stream"
    inline = not download and content_type != "application/octet-stream"
    response = StreamingHttpResponse(_Stream(first, chunks, slot))
    length = upstream.headers.get("Content-Length", "")
    if upstream.status_code == 200 and length.isdigit():
        response["Content-Length"] = length
    response["Content-Type"] = content_type
    response["Content-Disposition"] = f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(name)}"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox"
    response["Cache-Control"] = "private, no-store"
    return response


def upload(scope, uploaded, *, max_bytes: int, detect) -> dict | None:
    """
    Ein Upload des Kunden in den Ordner „Vom Kunden“ - `None`, wenn es keinen Nextcloud-Ordner gibt
    (dann legt der Aufrufer die Datei wie bisher unter `MEDIA_ROOT` ab).
    """
    src = source(scope)
    if src is None:
        return None
    size = int(getattr(uploaded, "size", 0) or 0)
    if size <= 0:
        raise HttpError(400, tr("Die Datei ist leer."))
    if size > max_bytes:
        raise HttpError(400, tr("Die Datei ist zu groß (höchstens {mb} MB).", mb=max_bytes // (1024 * 1024)))
    uploaded.seek(0)
    head = uploaded.read(16)
    uploaded.seek(0)
    name = clean_name(getattr(uploaded, "name", "") or "datei")
    folder = src.folders[CUSTOMER]
    try:
        src.client.make_folders(folder)
        placed = src.client.put_new(folder, name, uploaded, size=size, content_type=detect(head))
    except (WebDavError, PathError) as error:
        log.warning("Upload des Kunden nicht nach Nextcloud (%s): %s", src.organization_id, error)
        raise HttpError(502, tr("Die Ablage ist gerade nicht erreichbar. Bitte später noch einmal.")) from error
    cache.delete(src.cache_key(CUSTOMER))
    from django.utils import timezone

    return document_out(CUSTOMER, {"name": placed["name"], "size": size, "modified": timezone.now().isoformat()})
