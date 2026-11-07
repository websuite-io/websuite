"""
Einen Link pruefen, bevor er gespeichert wird: darf die Seite in einem Fenster (Rahmen) der
WebSuite laufen, wie heisst sie, und welches Favicon hat sie (docs/roadmap/v1-3-1/links.md).

Ob eine Seite eingebettet werden darf, sagen die Kopfzeilen ihrer Antwort - dieselben, die der
Browser beim Laden im Rahmen liest:

- `Content-Security-Policy: frame-ancestors …` - wer einbetten darf (`'none'`, `'self'`, `*`,
  Adressen). Geht `X-Frame-Options` vor.
- `X-Frame-Options: DENY | SAMEORIGIN` - die aeltere Form. `ALLOW-FROM` kennen heutige Browser
  nicht mehr und ignorieren die Kopfzeile.

Abgerufen wird wie beim Browser die Endadresse nach Umleitungen, jede Station nur ins Internet
(`public_only` - die Adresse tippt ein Benutzer ein). Was eine Seite erst per JavaScript
verhindert, sieht die Pruefung nicht; der Schalter bleibt deshalb von Hand aenderbar.
"""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from django.db import connection

from core.backend.outbound import OutboundError, request
from core.backend.i18n import tr

MAX_HOPS = 5
MAX_HTML = 512 * 1024
MAX_ICON = 256 * 1024
TIMEOUT = 8
REDIRECTS = (301, 302, 303, 307, 308)

#: Anfang der Datei -> (Endung, Typ). Kein SVG: das kann Skript enthalten.
ICON_MAGIC = (
    (b"\x89PNG\r\n\x1a\n", "png", "image/png"),
    (b"\x00\x00\x01\x00", "ico", "image/x-icon"),
    (b"\xff\xd8\xff", "jpg", "image/jpeg"),
    (b"GIF87a", "gif", "image/gif"),
    (b"GIF89a", "gif", "image/gif"),
)


@dataclass
class Probe:
    reachable: bool
    #: Darf die Seite im Rahmen laufen? `None`: nicht pruefbar.
    frameable: bool | None
    detail: str
    title: str = ""
    icon: bytes | None = None
    icon_ext: str = ""
    icon_mime: str = ""


def origin(url: str) -> str:
    parts = urlsplit(url)
    port = f":{parts.port}" if parts.port and parts.port not in (80, 443) else ""
    return f"{parts.scheme}://{(parts.hostname or '').lower()}{port}"


def without_secrets(url: str) -> str:
    """
    Die Adresse ohne Abfrage und Anker: darin stehen oft Einmal-Schluessel (Anmeldelinks, Freigaben),
    die der Server weder weitergeben noch mit seinem Abruf verbrauchen soll. Die Kopfzeilen fuer den
    Rahmen haengen am Pfad, nicht an der Abfrage.
    """
    return urlsplit(url)._replace(query="", fragment="").geturl()


class DeadlinePool:
    """
    Ein kleiner eigener Pool fuer Abrufe fremder Adressen mit fester Gesamtfrist. Die Frist von httpx
    gilt je Lesen: ein Dienst, der seine Antwort Byte fuer Byte schickt, hielte den Arbeiter der
    Anfrage sonst fest. So wartet die Anfrage hoechstens die Frist; mehr als `workers` haengende
    Abrufe gibt es nicht, weitere warten nicht.
    """

    def __init__(self, name: str, workers: int = 4):
        self._pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix=name)

    @staticmethod
    def _job(function, args):
        try:
            return function(*args)
        finally:
            connection.close()  # die Verbindung zur Datenbank (Protokoll der Abrufe) gehoert diesem Faden

    def run(self, function, *args, timeout: float, default=None):
        future = self._pool.submit(self._job, function, args)
        try:
            return future.result(timeout=timeout)
        except FutureTimeout:
            future.cancel()
            return default


_pool = DeadlinePool("link-probe")
#: Gesamtfrist einer Pruefung fuer die Anfrage, in Sekunden.
DEADLINE = 15.0


def fetch(url: str):
    """GET mit Umleitungen - jede Station geprueft, ohne Abfrage und Anker. Gibt `(antwort, endadresse)` zurueck."""
    current = without_secrets(url)
    for _ in range(MAX_HOPS + 1):
        response = request("GET", current, purpose="links", public_only=True, raise_for_status=False,
                           timeout=TIMEOUT, retry=False, headers={"Accept": "text/html,*/*;q=0.8"})
        if response.status_code in REDIRECTS and response.headers.get("location"):
            current = without_secrets(urljoin(current, response.headers["location"]))
            continue
        return response, current
    raise OutboundError(tr("Zu viele Umleitungen."))


def _source_allows(source: str, own: str, page: str) -> bool:
    source = source.strip().lower()
    if source == "*":
        return True
    if source == "'self'":
        return own == page
    if source in ("'none'", ""):
        return False
    own_parts = urlsplit(own)
    if "://" not in source:  # nur Host, oder nur Schema (`https:`)
        if source.endswith(":"):
            return own_parts.scheme == source[:-1]
        source = f"{own_parts.scheme}://{source}"
    src = urlsplit(source)
    if src.scheme and src.scheme != own_parts.scheme:
        return False
    host, mine = (src.hostname or ""), (own_parts.hostname or "")
    if host.startswith("*."):
        if not mine.endswith(host[1:]):
            return False
    elif host != mine:
        return False
    return src.port is None or src.port == own_parts.port


def frame_verdict(headers, own: str, page: str) -> tuple[bool, str]:
    """Erlauben die Kopfzeilen, dass `own` (die WebSuite) die Seite `page` einbettet?"""
    for policy in headers.get_list("content-security-policy"):
        for directive in policy.split(";"):
            parts = directive.strip().split()
            if parts and parts[0].lower() == "frame-ancestors":
                sources = parts[1:]
                if any(_source_allows(s, own, page) for s in sources):
                    return True, ""
                if not sources or [x.lower() for x in sources] == ["'none'"]:
                    return False, "Die Seite verbietet das Einbetten (frame-ancestors 'none')."
                return False, f"Die Seite erlaubt das Einbetten nur für: {' '.join(sources)}."
    option = (headers.get("x-frame-options") or "").strip().upper()
    if option == "DENY":
        return False, "Die Seite verbietet das Einbetten (X-Frame-Options: DENY)."
    if option == "SAMEORIGIN" and own != page:
        return False, "Die Seite erlaubt das Einbetten nur auf ihrer eigenen Adresse (X-Frame-Options: SAMEORIGIN)."
    return True, ""


class _Head(HTMLParser):
    """Titel und `<link rel="icon">` aus dem Kopf einer Seite."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.icons, self._in_title, self._titled = "", [], False, False

    def handle_starttag(self, tag, attrs):
        values = {k.lower(): (v or "") for k, v in attrs}
        if tag == "title" and not self._titled:  # nur der erste - SVGs in der Seite haben eigene
            self._in_title = True
        elif tag == "link" and "icon" in values.get("rel", "").lower().split():
            if values.get("href") and not values["href"].lower().split("?")[0].endswith(".svg") \
                    and "svg" not in values.get("type", "").lower():
                size = max((int(n) for n in re.findall(r"(\d+)x\d+", values.get("sizes", ""))), default=0)
                self.icons.append((size, values["href"]))

    def handle_endtag(self, tag):
        if tag == "title" and self._in_title:
            self._in_title, self._titled = False, True

    def handle_data(self, data):
        if self._in_title and len(self.title) < 200:
            self.title += data


def sniff(data: bytes) -> tuple[str, str] | None:
    for magic, ext, mime in ICON_MAGIC:
        if data.startswith(magic):
            return ext, mime
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp", "image/webp"
    return None


def _icon(candidates: list[str]) -> tuple[bytes, str, str] | None:
    for url in candidates:
        try:
            response, _ = fetch(url)
        except OutboundError:
            continue
        data = response.content
        if response.status_code != 200 or not data or len(data) > MAX_ICON:
            continue
        kind = sniff(data)
        if kind:
            return data, kind[0], kind[1]
    return None


def probe(url: str, own_url: str, with_icon: bool = True) -> Probe:
    """`own_url`: die oeffentliche Adresse der WebSuite - sie bettet ein."""
    try:
        response, final = fetch(url)
    except OutboundError as error:
        return Probe(reachable=False, frameable=None, detail=str(error))
    allowed, why = frame_verdict(response.headers, origin(own_url), origin(final))
    head = _Head()
    if "html" in response.headers.get("content-type", "").lower():
        try:
            head.feed(response.text[:MAX_HTML])
        except Exception:  # noqa: BLE001 - kaputtes HTML: dann eben ohne Titel und Symbol
            pass
    result = Probe(reachable=response.status_code < 400, frameable=allowed, detail=why,
                   title=" ".join(head.title.split())[:60])
    if with_icon:
        ordered = [urljoin(final, href) for _, href in sorted(head.icons, key=lambda i: -i[0])]
        found = _icon([u for u in ordered if urlsplit(u).scheme in ("http", "https")][:3]
                      + [urljoin(final, "/favicon.ico")])
        if found:
            result.icon, result.icon_ext, result.icon_mime = found
    return result


def probe_with_deadline(url: str, own_url: str, *, with_icon: bool = True) -> Probe:
    """`probe` mit fester Gesamtfrist fuer die Anfrage - auch wenn ein Dienst nur tropfenweise antwortet."""
    result = _pool.run(probe, url, own_url, with_icon, timeout=DEADLINE)
    return result or Probe(reachable=False, frameable=None, detail=tr("Die Seite antwortet nicht rechtzeitig."))
