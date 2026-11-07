"""
RSS und Atom lesen - sicher, ohne fremde Bibliothek.

`defusedxml` ist nicht installiert, `lxml` loest Entities auf. Darum `xml.etree` mit zwei
Grenzen vorweg: kein `<!ENTITY` (Milliarden-Lacher, externe Entities) und keine Kodierung, in der
diese Pruefung blind waere (UTF-16/32). `xml.etree` laedt ohnehin keine externen DTDs.

Verstanden werden RSS 2.0, RSS 1.0 (RDF) und Atom - Titel, Link, Datum. Namensraeume zaehlen
nicht, nur der lokale Name eines Elements.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlsplit


class FeedError(ValueError):
    pass


_ENTITY = re.compile(rb"<!ENTITY", re.IGNORECASE)
_WIDE = (b"\xff\xfe", b"\xfe\xff", b"\x00\x00\xfe\xff", b"\xff\xfe\x00\x00")


def safe_xml(data: bytes) -> ET.Element:
    """Ein XML-Dokument - oder `FeedError`, wenn es Entities deklariert oder nicht lesbar ist."""
    if data.startswith(_WIDE) or b"\x00" in data[:200] or _ENTITY.search(data):
        raise FeedError("unsafe")
    try:
        return ET.fromstring(data)
    except ET.ParseError as error:
        raise FeedError("broken") from error


def local(tag) -> str:
    return tag.rsplit("}", 1)[-1].lower() if isinstance(tag, str) else ""


def child(element: ET.Element, name: str) -> ET.Element | None:
    return next((c for c in element if local(c.tag) == name), None)


def first_text(element: ET.Element, name: str) -> str:
    """Der erste Text unter diesem Namen - `atom:link rel=self` im RSS-Kanal ist leer und zaehlt nicht."""
    return next((t for t in (text_of(c) for c in element if local(c.tag) == name) if t), "")


def text_of(element: ET.Element | None) -> str:
    if element is None:
        return ""
    return " ".join("".join(element.itertext()).split())


def when(value: str) -> str | None:
    """Ein Datum aus RFC 822 (RSS) oder ISO 8601 (Atom) - als ISO in UTC, sonst `None`."""
    value = (value or "").strip()
    if not value:
        return None
    parsed = None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC).isoformat()


def web_link(value: str, base: str) -> str:
    """Nur `http(s)` - ein `javascript:` aus einem Feed wird nie ein Link."""
    url = urljoin(base, (value or "").strip())
    return url if urlsplit(url).scheme in ("http", "https") else ""


def parse(data: bytes, base: str) -> dict:
    """`{"title": …, "link": …, "items": [{"title", "link", "date"}]}`."""
    root = safe_xml(data)
    kind = local(root.tag)
    items: list[dict] = []
    if kind == "feed":  # Atom
        title = text_of(child(root, "title"))
        site = _atom_link(root, base)
        for entry in (e for e in root if local(e.tag) == "entry"):
            items.append({
                "title": text_of(child(entry, "title"))[:300],
                "link": _atom_link(entry, base),
                "date": when(text_of(child(entry, "published")) or text_of(child(entry, "updated"))),
            })
    elif kind in ("rss", "rdf"):
        channel = child(root, "channel")
        if channel is None:
            raise FeedError("no channel")
        title = text_of(child(channel, "title"))
        site = web_link(first_text(channel, "link"), base)
        # RSS 2.0: `item` im Kanal; RSS 1.0: `item` neben dem Kanal.
        entries = [e for e in channel if local(e.tag) == "item"] + [e for e in root if local(e.tag) == "item"]
        for entry in entries:
            items.append({
                "title": text_of(child(entry, "title"))[:300],
                "link": web_link(first_text(entry, "link"), base),
                "date": when(text_of(child(entry, "pubdate")) or text_of(child(entry, "date"))),
            })
    else:
        raise FeedError("not a feed")
    return {"title": title[:120], "link": site, "items": [i for i in items if i["title"]]}


def _atom_link(element: ET.Element, base: str) -> str:
    links = [c for c in element if local(c.tag) == "link"]
    chosen = next((c for c in links if c.get("rel", "alternate") == "alternate"), links[0] if links else None)
    return web_link(chosen.get("href", ""), base) if chosen is not None else ""
