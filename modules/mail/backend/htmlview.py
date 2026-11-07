"""
HTML-Ansicht einer Mail (Mail 0.2) - fremdes HTML ist Daten, nie Teil der Seite.

Drei Schichten, jede haelt allein:

1. **Bereinigt mit `nh3`** (html5ever, derselbe Parser wie im Browser) - beim Abholen (`sanitize`) und
   noch einmal vor dem Zeigen (`document`): nur eine Liste von Tags und Attributen, keine Skripte,
   Formulare, Rahmen, `<style>`-Bloecke, Ereignis-Attribute; Stile nur mit erlaubten Eigenschaften (ohne
   Hintergrundbilder); Links nur `http`, `https`, `mailto`, oeffnen in einem neuen Tab mit `noopener
   noreferrer` und dem Ziel als Tooltip; Bilder nur eingebettet (`data:image/…`) oder von aussen.
2. **Bilder von aussen blockiert:** `document` entfernt sie und zaehlt sie. Erst auf „Bilder laden“ holt
   der *Server* sie (`load_images`: nur Ziele im Internet, ohne Cookies, Groesse, Zahl und Zeit begrenzt, Typ
   am Inhalt) und bettet sie als `data:` ein - der Browser spricht nie mit dem Absender.
3. **Abgeschottet im Browser:** das Dokument steht im `iframe` mit `srcdoc` und `sandbox` ohne
   `allow-scripts` und ohne `allow-same-origin`, dazu die CSP `CSP` im Dokument (nichts von aussen, kein
   Skript, kein Formular).

Fehlt `nh3` (alte Installation ohne die Abhaengigkeit), gibt es keine HTML-Ansicht - nur Text.
"""

from __future__ import annotations

import base64
import logging
import re
import time
from urllib.parse import urljoin

from core.backend.outbound import client as outbound

log = logging.getLogger(__name__)

#: So gross darf das bereinigte HTML einer Mail sein (Zeichen) - groesser wird es nicht gespeichert.
MAX_STORED = 1_000_000
#: Bilder von aussen: hoechstens so viele je Mail, je Bild so gross, alle zusammen so gross, so lange.
MAX_IMAGES = 30
MAX_IMAGE_BYTES = 2 * 1024 * 1024
MAX_IMAGES_TOTAL = 8 * 1024 * 1024
IMAGES_DEADLINE = 15.0
IMAGE_TIMEOUT = 5.0
MAX_REDIRECTS = 3

#: Im Dokument des `iframe`: nichts laden ausser eingebetteten Bildern und Schriften, kein Skript, kein Formular.
CSP = ("default-src 'none'; img-src data:; style-src 'unsafe-inline'; font-src data:; form-action 'none'; "
       "base-uri 'none'")

TAGS = {
    "a", "abbr", "address", "article", "b", "bdi", "bdo", "big", "blockquote", "br", "caption", "center", "cite",
    "code", "col", "colgroup", "dd", "del", "dfn", "div", "dl", "dt", "em", "figcaption", "figure", "font", "footer",
    "h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "i", "img", "ins", "kbd", "li", "main", "mark", "ol", "p",
    "pre", "q", "s", "section", "small", "span", "strike", "strong", "sub", "sup", "table", "tbody", "td", "tfoot",
    "th", "thead", "time", "tr", "tt", "u", "ul", "var", "wbr",
}
#: Mit Inhalt entfernt - der Text darin ist kein Text der Mail.
DROP = {"script", "style", "title", "noscript", "template", "iframe", "object", "embed", "svg", "math", "head",
        "select", "textarea", "button", "frameset", "frame", "applet", "audio", "video", "canvas"}
_COMMON = {"style", "align", "valign", "dir", "lang", "width", "height", "bgcolor", "border"}
ATTRIBUTES = {
    "*": _COMMON,
    # `a` nur mit `href` (dazu `target`/`rel` von hier und `title` mit dem Ziel) - sonst koennte ein eigener `title`
    # ein anderes Ziel vorgaukeln.
    "a": {"href"},
    "img": _COMMON | {"src", "alt", "hspace", "vspace"},
    "table": _COMMON | {"cellpadding", "cellspacing", "summary"},
    "td": _COMMON | {"colspan", "rowspan", "nowrap"},
    "th": _COMMON | {"colspan", "rowspan", "nowrap", "scope"},
    "col": _COMMON | {"span"},
    "colgroup": _COMMON | {"span"},
    "font": _COMMON | {"color", "face", "size"},
    "ol": _COMMON | {"start", "type", "reversed"},
    "ul": _COMMON | {"type"},
    "li": _COMMON | {"value"},
    "time": _COMMON | {"datetime"},
}
#: Stile: Aussehen ja, nichts, was etwas laedt (`background-image`, `background`, `list-style-image`,
#: `content`, `cursor`) oder sich ueber die Seite legt (`position`, `z-index`).
STYLES = {
    "color", "background-color", "font", "font-family", "font-size", "font-style", "font-weight", "font-variant",
    "line-height", "letter-spacing", "word-spacing", "text-align", "text-decoration", "text-indent",
    "text-transform", "white-space", "word-break", "word-wrap", "overflow-wrap", "vertical-align", "direction",
    "margin", "margin-top", "margin-right", "margin-bottom", "margin-left", "padding", "padding-top",
    "padding-right", "padding-bottom", "padding-left", "border", "border-top", "border-right", "border-bottom",
    "border-left", "border-color", "border-style", "border-width", "border-collapse", "border-spacing",
    "border-radius", "width", "min-width", "max-width", "height", "min-height", "max-height", "display",
    "list-style-type", "table-layout", "float", "clear", "opacity",
}
_IMAGE_DATA = re.compile(r"^data:image/(png|jpeg|jpg|gif|webp);base64,[a-z0-9+/=\s]+$", re.I)
_LINK = re.compile(r'<a href="([^"]*)"')

BASE_CSS = (
    ":root{color-scheme:light}html{background:#fff;color:#1f2328}"
    "body{margin:0;padding:16px;font:14px/1.55 system-ui,-apple-system,'Segoe UI',sans-serif;"
    "overflow-wrap:anywhere}img{max-width:100%;height:auto}table{max-width:100%}"
    "a{color:#0b57d0}blockquote{margin:0 0 0 .5em;padding-left:.75em;border-left:2px solid #d0d7de;color:#57606a}"
)


def available() -> bool:
    try:
        import nh3  # noqa: F401
    except ImportError:
        return False
    return True


def _scheme(value: str) -> str:
    return re.sub(r"[\x00-\x20]", "", value or "").split(":", 1)[0].lower() if ":" in (value or "") else ""


def _clean(html: str, attribute_filter) -> str:
    import nh3

    return nh3.clean(
        html, tags=TAGS, clean_content_tags=DROP, attributes=ATTRIBUTES, attribute_filter=attribute_filter,
        strip_comments=True, link_rel="noopener noreferrer nofollow", url_schemes={"http", "https", "mailto", "data"},
        set_tag_attribute_values={"a": {"target": "_blank"}}, filter_style_properties=STYLES, url_relative="deny",
    )


def _base_filter(element: str, attribute: str, value: str) -> str | None:
    if attribute == "href":
        return value if _scheme(value) in ("http", "https", "mailto") else None
    if attribute == "src":
        if _scheme(value) in ("http", "https"):
            return value
        return value if _IMAGE_DATA.match(value or "") else None
    return value


def sanitize(html: str) -> str:
    """Beim Abholen: das HTML einer Mail bereinigt - leer, wenn es keins gibt, `nh3` fehlt oder es zu gross ist."""
    if not (html or "").strip() or not available():
        return ""
    try:
        cleaned = _clean(html, _base_filter)
    except Exception:  # noqa: BLE001 - kaputtes HTML ist keine Ausnahme nach aussen
        log.warning("HTML einer Mail liess sich nicht bereinigen", exc_info=True)
        return ""
    return cleaned if cleaned.strip() and len(cleaned) <= MAX_STORED else ""


def external_images(html: str) -> list[str]:
    """Die Adressen der Bilder von aussen (`http`/`https`), jede einmal, in der Reihenfolge der Mail."""
    found: list[str] = []

    def collect(element, attribute, value):
        if element == "img" and attribute == "src" and _scheme(value) in ("http", "https") and value not in found:
            found.append(value)
        return _base_filter(element, attribute, value)

    if html and available():
        _clean(html, collect)
    return found


def document(html: str, images: dict[str, str] | None = None) -> tuple[str, int]:
    """
    Das Dokument fuer `srcdoc` und die Zahl der blockierten Bilder: noch einmal bereinigt, Bilder von aussen
    entfernt - ausser denen in `images` (Adresse → `data:`-Adresse, von `load_images`).
    """
    images = images or {}
    blocked = 0

    def view(element, attribute, value):
        nonlocal blocked
        value = _base_filter(element, attribute, value)
        if value is not None and attribute == "src" and _scheme(value) in ("http", "https"):
            if value in images:
                return images[value]
            blocked += 1
            return None
        return value

    body = _clean(html or "", view) if available() else ""
    # Das Ziel jedes Links als Tooltip (sichtbar vor dem Klick). `nh3` gibt `href` als einziges eigenes
    # Attribut von `a` aus, `"` darin als `&quot;` - der Wert ist schon fertig maskiert.
    body = _LINK.sub(lambda m: f'<a href="{m.group(1)}" title="{m.group(1)}"', body)
    head = (f'<meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{CSP}">'
            f'<meta name="referrer" content="no-referrer"><style>{BASE_CSS}</style>')
    return f"<!doctype html><html><head>{head}</head><body>{body}</body></html>", blocked


def _fetch_image(url: str, budget: int, until: float) -> str | None:
    """Ein Bild von aussen als `data:`-Adresse - nur Ziele im Internet, ohne Cookies, Typ am Inhalt."""
    from .files import detect

    for _ in range(MAX_REDIRECTS + 1):
        if _scheme(url) not in ("http", "https") or time.monotonic() > until:
            return None
        try:
            response, chunks = outbound.stream("GET", url, purpose="mail.image", public_only=True,
                                               timeout=IMAGE_TIMEOUT, chunk_size=None,
                                               headers={"Accept": "image/png,image/jpeg,image/gif,image/webp"})
        except outbound.OutboundError:
            return None
        try:
            if response.status_code in (301, 302, 303, 307, 308) and response.headers.get("location"):
                url = urljoin(url, response.headers["location"])
                continue
            if response.status_code != 200:
                return None
            data = bytearray()
            for chunk in chunks:
                data += chunk
                if len(data) > min(MAX_IMAGE_BYTES, budget) or time.monotonic() > until:
                    return None
            kind = detect(bytes(data[:16]))
            if not kind.startswith("image/"):
                return None
            return f"data:{kind};base64,{base64.b64encode(bytes(data)).decode('ascii')}"
        except Exception:  # noqa: BLE001 - ein Bild haelt die Mail nicht auf
            return None
        finally:
            chunks.close()
    return None


def load_images(html: str) -> dict[str, str]:
    """„Bilder laden“: die Bilder von aussen, vom Server geholt - begrenzt in Zahl, Groesse und Zeit."""
    until = time.monotonic() + IMAGES_DEADLINE
    loaded: dict[str, str] = {}
    total = 0
    for url in external_images(html)[:MAX_IMAGES]:
        if time.monotonic() > until or total >= MAX_IMAGES_TOTAL:
            break
        data = _fetch_image(url, MAX_IMAGES_TOTAL - total, until)
        if data:
            loaded[url] = data
            total += len(data)
    return loaded
