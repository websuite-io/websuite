"""
Text aus Dokumenten, die jemand hochlaedt - fuer alle Module (Core 1.3.10, Plan `docs/roadmap/v1-3-10/rust.md`).

    from core.backend.platform.documents import docx_text
    text = docx_text(upload)            # Datei oder Bytes; "" wenn es keine lesbare docx ist

**docx** ohne XML-Parser: ein Durchlauf ueber die Tags, die zaehlen (`<w:p>`, `<w:t>`, `<w:tab/>`, `<w:br/>`),
Text nur zwischen `<w:t>` und `</w:t>` im Absatz - keine Entitaeten ausser denen von XML, keine DTD, also
nichts, was sich aufblaehen liesse; dazu eine Grenze beim Entpacken. Mit dem Rust-Teil (`docx.rs`), wenn er da
ist; sonst - und bei sehr grossen Dateien, die Python Stueck fuer Stueck oeffnet - in Python.

Kam aus der CRM-Erweiterung Gespraeche (`docx_text`), damit jedes Modul es nutzen kann.
"""

from __future__ import annotations

import html
import io
import re
import zipfile

#: So gross darf `word/document.xml` entpackt sein.
MAX_DOCX_XML = 10 * 1024 * 1024
#: Bis zu dieser Groesse liest der Rust-Teil die ganze Datei in den Speicher; darueber Python, das das
#: ZIP Stueck fuer Stueck oeffnet.
MAX_NATIVE_FILE = 50 * 1024 * 1024

#: Start- und Endtags, die zaehlen. `[^<>]*` endet am naechsten `<` - so bleibt die Zerlegung linear,
#: auch wenn schliessende Tags fehlen (kein `.*?` ueber das ganze Dokument).
DOCX_TOKEN = re.compile(rb"<w:p(?:\s[^<>]*)?/?>|</w:p>|<w:t(?:\s[^<>]*)?>|</w:t>|<w:tab/>|<w:br/>")


def docx_paragraphs(xml: bytes) -> list[str]:
    """Ein Durchlauf ueber die Tags mit Zustand - Text nur zwischen `<w:t>` und `</w:t>` im Absatz."""
    paragraphs: list[str] = []
    parts: list[str] | None = None
    text_start: int | None = None
    for match in DOCX_TOKEN.finditer(xml):
        token = match.group(0)
        if token.startswith(b"<w:p"):
            if parts is not None:
                paragraphs.append("".join(parts))
            text_start = None
            if token.endswith(b"/>"):
                paragraphs.append("")
                parts = None
            else:
                parts = []
        elif token == b"</w:p>":
            if parts is not None:
                paragraphs.append("".join(parts))
            parts, text_start = None, None
        elif parts is None:
            continue
        elif token == b"<w:tab/>":
            parts.append("\t")
        elif token == b"<w:br/>":
            parts.append("\n")
        elif token == b"</w:t>":
            if text_start is not None:
                raw = xml[text_start : match.start()]
                parts.append(html.unescape(raw.decode("utf-8", errors="replace")))
            text_start = None
        else:
            text_start = match.end()
    if parts is not None:
        paragraphs.append("".join(parts))
    return paragraphs


def docx_text_python(source) -> str:
    """Die Python-Fassung - `source` ist eine Datei (wird zurueckgespult) oder Bytes."""
    handle = io.BytesIO(source) if isinstance(source, (bytes, bytearray)) else source
    try:
        handle.seek(0)
        with zipfile.ZipFile(handle) as archive:
            info = archive.getinfo("word/document.xml")
            if info.file_size > MAX_DOCX_XML:
                return ""
            with archive.open(info) as part:
                xml = part.read(MAX_DOCX_XML + 1)
    except (KeyError, zipfile.BadZipFile, OSError, ValueError, RuntimeError):
        return ""
    finally:
        handle.seek(0)
    if len(xml) > MAX_DOCX_XML:
        return ""
    return "\n".join(docx_paragraphs(xml)).strip()


def _size(source) -> int:
    if isinstance(source, (bytes, bytearray)):
        return len(source)
    position = source.tell()
    source.seek(0, io.SEEK_END)
    size = source.tell()
    source.seek(position)
    return size


def docx_text(source) -> str:
    """Der Text aller Absaetze einer docx - "" fuer alles, was keine lesbare docx ist."""
    from core.backend import native

    module = native.module()
    if module is None or _size(source) > MAX_NATIVE_FILE:
        return docx_text_python(source)
    if isinstance(source, (bytes, bytearray)):
        data = bytes(source)
    else:
        source.seek(0)
        data = source.read()
        source.seek(0)
    try:
        return module.docx_text(data, MAX_DOCX_XML) or ""
    except native.error_type():
        return ""
