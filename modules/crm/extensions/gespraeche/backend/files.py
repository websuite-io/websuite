"""
Dateien an einem Gespraech: pruefen, Text auslesen, ablegen, ausliefern.

- **Erlaubt** sind Transkripte (`.txt`, `.vtt`, `.srt`, `.md`, `.docx`, `.pdf`), Videos (`.mp4`,
  `.webm`) und Audio (`.m4a`, `.mp3`). Die Endung waehlt die Familie, der **Inhalt** muss dazu passen
  (`detect`, die ersten Bytes) - eine `x.mp4`, die HTML ist, wird abgelehnt. Gespeichert wird der am
  Inhalt erkannte Typ, nie der des Browsers.
- **Groesse:** hoechstens die Grenze aus den Einstellungen (`options.max_bytes`). Die Anfrage wird
  schon an ihrer Laenge abgelehnt, bevor Django sie liest (`api.upload`); Django schreibt grosse
  Dateien in den Zwischenspeicher statt in den Arbeitsspeicher, hier wird in Stuecken gelesen.
- **Text:** vtt und srt ohne Zeitstempel und Nummern, docx die Absaetze (aus `word/document.xml`, mit
  `zipfile` der Standardbibliothek und begrenzt), txt und md wie sie sind. Aus PDF wird nichts gelesen -
  es gibt im Projekt keine Bibliothek dafuer; die Datei liegt trotzdem am Gespraech.
- **Ablage:** im Kundenordner in Nextcloud (`crm/public.organization_folder`, Unterordner
  `Gespräche/<Datum> <Art>`), wenn die Einstellungen es wollen und die Organisation einen hat; sonst im
  Medienspeicher des Servers.
- **Ausliefern** nie als Seite: `nosniff`, `Content-Disposition`, `Content-Security-Policy: sandbox`.
  Lokal wie die Anhaenge der Tickets (`X-Accel-Redirect`, Caddy liefert Byte-Ranges fuers Spulen; in der
  Entwicklung Byte-Ranges hier), aus Nextcloud durchgereicht mit `Range`.
"""

from __future__ import annotations

import html
import os
import re
import zipfile
from urllib.parse import quote

from django.conf import settings
from django.http import HttpResponse, StreamingHttpResponse

from core.backend.i18n import tr
from core.backend.platform import files as core_files
from core.backend.outbound import webdav as webdav_names

from .models import ConversationFile

TRANSCRIPT_EXT = {".txt", ".vtt", ".srt", ".md", ".docx", ".pdf"}
VIDEO_EXT = {".mp4", ".webm"}
AUDIO_EXT = {".m4a", ".mp3"}
ALLOWED = TRANSCRIPT_EXT | VIDEO_EXT | AUDIO_EXT
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TEXT = "text/plain; charset=utf-8"
#: Was der Browser zeigen oder abspielen darf - alles andere nur als Download.
INLINE = {"video/mp4", "video/webm", "audio/mp4", "audio/mpeg", "application/pdf", TEXT}
#: Text wird hoechstens aus so vielen Bytes gelesen; laengere Transkripte bleiben als Datei.
MAX_TEXT_SOURCE = 20 * 1024 * 1024
#: So viel Text bleibt durchsuchbar.
MAX_TEXT = 2_000_000
# Die Grenze beim Entpacken einer docx steht im Core (`documents.MAX_DOCX_XML`).
MAX_FILES = 20
#: Hoechstens so viele Dateien in einer Anfrage - die Oberflaeche schickt mehr nacheinander.
MAX_PER_REQUEST = 5
UNSAFE = webdav_names.UNSAFE_NAME
INTERNAL_PREFIX = "/protected-media/"


class FileError(ValueError):
    """Eine Meldung fuer den, der hochlaedt."""


def clean_name(original: str) -> str:
    """Der Dateiname ohne Pfad, Steuer- und Sonderzeichen, hoechstens 200 Zeichen (die Endung bleibt) - Core."""
    return webdav_names.clean_name(original)


def extension(name: str) -> str:
    return os.path.splitext(name)[1].lower()


def _is_text(head: bytes) -> bool:
    if b"\x00" in head:
        return False
    sample = head[3:] if head.startswith(b"\xef\xbb\xbf") else head
    try:
        sample.decode("utf-8")
        return True
    except UnicodeDecodeError as error:
        # Abgeschnitten mitten in einem Zeichen ist kein Fehler.
        return error.start >= len(sample) - 3 and error.reason == "unexpected end of data"


def detect(name: str, head: bytes, uploaded=None) -> tuple[str, str]:
    """`(art, typ)` aus Endung und ersten Bytes - `FileError`, wenn beides nicht zusammenpasst."""
    ext = extension(name)
    if ext not in ALLOWED:
        raise FileError(tr("Dieser Dateityp geht nicht: {ext}. Erlaubt: {allowed}.", ext=ext or "–",
                           allowed=", ".join(sorted(ALLOWED))))
    wrong = FileError(tr("Der Inhalt passt nicht zur Endung {ext}.", ext=ext))
    # Video und Audio erkennt der Core (`files.sniff_av`, auch fuer Medien) - hier muss es zur Endung passen.
    av = core_files.sniff_av(head)
    if ext in (".mp4", ".m4a"):
        if av not in ("video/mp4", "video/quicktime", "audio/mp4"):
            raise wrong
        if ext == ".m4a" or av == "audio/mp4":
            return ConversationFile.AUDIO, "audio/mp4"
        return ConversationFile.VIDEO, "video/mp4"
    if ext == ".webm":
        if av != "video/webm":
            raise wrong
        return ConversationFile.VIDEO, "video/webm"
    if ext == ".mp3":
        if av != "audio/mpeg":
            raise wrong
        return ConversationFile.AUDIO, "audio/mpeg"
    if ext == ".pdf":
        if not head.startswith(b"%PDF-"):
            raise wrong
        return ConversationFile.TRANSCRIPT, "application/pdf"
    if ext == ".docx":
        if not head.startswith(b"PK\x03\x04") or uploaded is None or not _docx(uploaded):
            raise wrong
        return ConversationFile.TRANSCRIPT, DOCX
    if not _is_text(head):
        raise wrong
    return ConversationFile.TRANSCRIPT, TEXT


def _docx(uploaded) -> bool:
    try:
        uploaded.seek(0)
        with zipfile.ZipFile(uploaded) as archive:
            return "word/document.xml" in archive.namelist()
    except (zipfile.BadZipFile, OSError, ValueError):
        return False
    finally:
        uploaded.seek(0)


# --- Text auslesen ------------------------------------------------------------------------------

TIMING = re.compile(r"^\s*(\d{1,2}:)?\d{1,2}:\d{2}[.,]\d{1,3}\s*-->")
TAG = re.compile(r"<[^<>]*>")  # `[^<>]`: endet am naechsten `<` - linear, auch ohne `>`
VOICE = re.compile(r"<v(?:\.[^ <>]*)?\s+([^<>]+)>")


def decode(data: bytes) -> str:
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("utf-8", errors="replace")


def captions(text: str) -> str:
    """vtt und srt als Fliesstext: ohne Kopf, Nummern, Zeiten, Hinweise und Formatierung."""
    lines, block_skip, last = [], False, None
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        line = raw.strip()
        if not line:
            block_skip = False
            continue
        if block_skip:
            continue
        if line.startswith("WEBVTT") or line.startswith(("NOTE", "STYLE", "REGION")):
            block_skip = True
            continue
        if TIMING.match(line) or line.isdigit():
            continue
        line = VOICE.sub(lambda m: f"{m.group(1).strip()}: ", line)
        line = html.unescape(TAG.sub("", line)).strip()
        # Automatische Untertitel wiederholen eine Zeile im naechsten Abschnitt.
        if line and line != last:
            lines.append(line)
            last = line
    return "\n".join(lines)


# Text aus einer docx: im Core (`core/backend/platform/documents.py`, mit Rust), damit jedes Modul es nutzen
# kann. Die Namen bleiben hier erreichbar.
from core.backend.platform.documents import docx_paragraphs as _docx_paragraphs  # noqa: E402
from core.backend.platform.documents import docx_text  # noqa: E402


def extract_text(name: str, content_type: str, uploaded) -> str:
    """Der durchsuchbare Text eines Transkripts - leer bei PDF, Audio, Video und zu grossen Dateien."""
    ext = extension(name)
    if content_type == DOCX:
        return docx_text(uploaded)[:MAX_TEXT]
    if content_type != TEXT:
        return ""
    uploaded.seek(0)
    data = uploaded.read(MAX_TEXT_SOURCE + 1)
    uploaded.seek(0)
    if len(data) > MAX_TEXT_SOURCE:
        data = data[:MAX_TEXT_SOURCE]
    text = decode(data)
    if ext in (".vtt", ".srt"):
        text = captions(text)
    return text.replace("\x00", "").strip()[:MAX_TEXT]


# --- Ausliefern ---------------------------------------------------------------------------------



def _headers(response, record: ConversationFile, download: bool):
    inline = not download and record.content_type in INLINE
    response["Content-Type"] = record.content_type
    response["Content-Disposition"] = f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(record.name)}"
    response["X-Content-Type-Options"] = "nosniff"
    # Eine Datei am Gespraech ist nie eine Seite der WebSuite - auch wenn ein Browser sie doch als HTML naehme.
    response["Content-Security-Policy"] = "sandbox"
    response["Cache-Control"] = "private, max-age=3600"
    return response


def serve_local(record: ConversationFile, request, *, download: bool = False):
    if getattr(settings, "USE_X_ACCEL_REDIRECT", False):
        # Caddy liefert die Bytes - mit Byte-Ranges (Video spulen, iPhone).
        response = HttpResponse(status=200)
        response["X-Accel-Redirect"] = INTERNAL_PREFIX + record.file.name
        return _headers(response, record, download)
    # Ohne Caddy (Entwicklung) Byte-Ranges aus dem Core (`files.range_response`).
    response = core_files.range_response(record.file, request)
    return _headers(response, record, download)


def serve_stream(record: ConversationFile, upstream, chunks, *, download: bool = False):
    """Was Nextcloud liefert, durchgereicht - Status 200/206 und die Angaben zum Bereich von dort."""
    response = StreamingHttpResponse(chunks, status=upstream.status_code if upstream.status_code in (200, 206) else 200)
    for name in ("Content-Length", "Content-Range", "Accept-Ranges"):
        if upstream.headers.get(name):
            response[name] = upstream.headers[name]
    return _headers(response, record, download)
