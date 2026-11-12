"""
Anhaenge sicher annehmen und ausliefern (Core 1.3.8, `docs/roadmap/v1-3-8/index.md#anhänge-als-baustein`) - der
eine Baustein fuer Tickets, Mail, Projekte und jedes Modul, das Dateien von Menschen zeigt.

- **Typ** am Inhalt erkannt (`detect`, die ersten Bytes) - nie am Namen oder an der Angabe des Browsers. Bilder
  (PNG, JPEG, GIF, WebP) und PDF darf der Browser anzeigen; alles andere ist `application/octet-stream` und kommt
  nur als Download.
- **Name** ohne Pfad und Steuerzeichen (`safe_name`).
- **Ausliefern** (`serve`) nie als Seite unserer Adresse: `nosniff`, `Content-Security-Policy: sandbox`, privat
  zwischengespeichert; im Betrieb uebernimmt Caddy (`X-Accel-Redirect` auf `/protected-media/`), in der Entwicklung
  streamt Django.

Wer was sehen darf, prueft das Modul, bevor es `serve` ruft.

**Medien** (Core 1.3.11, `media.py`, `docs/roadmap/v1-3-11/medien.md`) haben eine eigene, laengere Liste: dazu Video,
Audio und Untertitel (`detect_media`, `MEDIA_SHOWN`, erkannt an `MEDIA_HEAD_BYTES`). Anhaenge zeigen weiter nur Bilder
und PDF. Ohne Caddy beantwortet `serve` mit `request` auch `Range` (`range_response`, Video spulen) - aus den
Gespraechen des CRM hierher gezogen, die es seitdem von hier nehmen.
"""

from __future__ import annotations

import os
import re
import unicodedata
from urllib.parse import quote

from django.conf import settings
from django.http import FileResponse, HttpResponse, StreamingHttpResponse

INTERNAL_PREFIX = "/protected-media/"
#: So viele Bytes braucht `detect` hoechstens.
HEAD_BYTES = 16
DOWNLOAD = "application/octet-stream"

#: Was der Browser anzeigen darf - erkannt an den ersten Bytes.
SHOWN = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
    (b"%PDF-", "application/pdf"),
)


def detect(head: bytes) -> str:
    """Der Typ aus den ersten Bytes - einer zum Anzeigen oder `application/octet-stream`."""
    for magic, kind in SHOWN:
        if head.startswith(magic):
            return kind
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return DOWNLOAD


#: So viele Bytes braucht `detect_media` - die Marke nach `ftyp` und die Kennung von WebM, WAV stehen weiter hinten.
MEDIA_HEAD_BYTES = 64
VTT = "text/vtt; charset=utf-8"
#: Marken nach `ftyp`, die Bilder sind (HEIC, AVIF) - kein Video, nur Download.
_IMAGE_BRANDS = (b"heic", b"heix", b"hevc", b"heim", b"heis", b"mif1", b"msf1", b"avif", b"avis")


def sniff_av(head: bytes) -> str | None:
    """Video oder Audio an den ersten Bytes - oder `None`. Gemeinsam fuer Medien und die Gespraeche im CRM."""
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in (b"M4A ", b"M4B ", b"M4P "):
            return "audio/mp4"
        if brand in _IMAGE_BRANDS:
            return None
        return "video/quicktime" if brand == b"qt  " else "video/mp4"
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"
    if head.startswith(b"ID3") or (len(head) > 1 and head[0] == 0xFF and head[1] & 0xE0 == 0xE0):
        return "audio/mpeg"
    if head.startswith(b"OggS"):
        return "audio/ogg"
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "audio/wav"
    return None


#: Was ein Medium im Browser zeigen oder abspielen darf - alles andere nur als Download.
MEDIA_SHOWN = frozenset({kind for _, kind in SHOWN} | {
    "image/webp", "video/mp4", "video/webm", "video/quicktime",
    "audio/mp4", "audio/mpeg", "audio/ogg", "audio/wav", VTT,
})


def detect_media(head: bytes) -> str:
    """Der Typ eines Mediums aus den ersten `MEDIA_HEAD_BYTES` - Bild, PDF, Video, Audio, WebVTT oder Download."""
    kind = detect(head)
    if kind != DOWNLOAD:
        return kind
    av = sniff_av(head)
    if av:
        return av
    text = head[3:] if head.startswith(b"\xef\xbb\xbf") else head
    if text.startswith(b"WEBVTT") and (len(text) == 6 or text[6:7] in (b" ", b"\t", b"\n", b"\r")):
        return VTT
    return DOWNLOAD


def safe_name(name: str, default: str = "datei") -> str:
    """Der Dateiname ohne Pfad, Steuerzeichen und Zeilenumbrueche, hoechstens 255 Zeichen."""
    base = os.path.basename(str(name or "").replace("\\", "/"))
    base = "".join(c for c in base if unicodedata.category(c)[0] != "C").strip().strip(".")
    return base[:255] or default


RANGE = re.compile(r"^bytes=(\d*)-(\d*)$")


def _chunks(handle, start: int, length: int, size: int = 1024 * 1024):
    try:
        handle.seek(start)
        left = length
        while left > 0:
            block = handle.read(min(size, left))
            if not block:
                break
            left -= len(block)
            yield block
    finally:
        handle.close()


def range_response(file, request):
    """
    Die Datei ganz (200) oder den erbetenen Bereich (206, `Range: bytes=a-b`, `a-`, `-n`) - ohne Caddy, etwa in der
    Entwicklung. Ein Bereich ausserhalb: 416. Mehrere Bereiche: die ganze Datei. Immer `Accept-Ranges: bytes`.
    Die Koepfe zu Typ und Anzeige setzt der Aufrufer.
    """
    total = file.size
    match = RANGE.match((request.headers.get("Range", "") if request is not None else "").strip())
    if match and (match.group(1) or match.group(2)):
        if match.group(1):
            start = int(match.group(1))
            end = min(int(match.group(2)), total - 1) if match.group(2) else total - 1
        else:
            start, end = max(0, total - int(match.group(2))), total - 1
        if start > end or start >= total:
            response = HttpResponse(status=416)
            response["Content-Range"] = f"bytes */{total}"
            return response
        response = StreamingHttpResponse(_chunks(file.open("rb"), start, end - start + 1), status=206)
        response["Content-Range"] = f"bytes {start}-{end}/{total}"
        response["Content-Length"] = str(end - start + 1)
    else:
        response = FileResponse(file.open("rb"))
    response["Accept-Ranges"] = "bytes"
    return response


def serve(file, name: str, content_type: str, *, download: bool = False, cache: str = "private, max-age=3600",
          request=None, shown=None):
    """
    Eine gespeicherte Datei (`FieldFile`) ausliefern - angezeigt, wenn `content_type` einer zum Anzeigen ist und
    nicht `download`, sonst als Download. Der Typ kommt aus `detect` beim Speichern, nie aus der Anfrage.

    `shown`: welche Typen angezeigt werden (Vorgabe: Bilder und PDF; Medien geben `MEDIA_SHOWN`). Mit `request`
    beantwortet die Auslieferung ohne Caddy auch `Range`.
    """
    shown = shown if shown is not None else ({kind for _, kind in SHOWN} | {"image/webp"})
    kind = content_type if content_type in shown else DOWNLOAD
    inline = not download and kind != DOWNLOAD
    disposition = f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(safe_name(name))}"
    if getattr(settings, "USE_X_ACCEL_REDIRECT", False):
        response = HttpResponse(status=200)
        response["X-Accel-Redirect"] = INTERNAL_PREFIX + file.name
    elif request is not None:
        response = range_response(file, request)
    else:
        response = FileResponse(file.open("rb"))
    response["Content-Type"] = kind
    response["Content-Disposition"] = disposition
    response["X-Content-Type-Options"] = "nosniff"
    # Ein Anhang ist nie eine Seite der WebSuite - auch wenn ein Browser ihn doch als HTML naehme.
    response["Content-Security-Policy"] = "sandbox"
    response["Cache-Control"] = cache
    return response
