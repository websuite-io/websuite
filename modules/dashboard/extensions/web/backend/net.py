"""
Abrufe fuer die Widgets - ueber den ausgehenden Client des Core, mit Groessengrenze.

`request` laedt die ganze Antwort in den Speicher. Fuer Adressen, die ein Benutzer eintippt
(Feeds, Dienste), reicht das nicht: ein Ziel koennte beliebig viel schicken. Darum hier `stream`,
das nach `max_bytes` abbricht - mit derselben Pruefung auf Ziele im Internet wie `request`
(`check_public` und die feste IP gegen DNS-Rebinding, `pinned`).

Dazu eine **Gesamtfrist** (`deadline`) ueber den ganzen Abruf mit allen Umleitungen, bei jedem
Stueck geprueft: die Frist von httpx gilt nur je Lesen, ein Ziel, das tropfenweise schickt, hielte
den Faden sonst beliebig lange fest. Und eine Meldung ohne Orakel: ob ein Name ins eigene Netz
zeigt, erfaehrt nur ein Administrator (`explain`).
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit

from core.backend.i18n import tr
from core.backend.outbound import OutboundError, PrivateTarget, check_public, stream
from core.backend.outbound.client import pinned

REDIRECTS = (301, 302, 303, 307, 308)


class TooLarge(OutboundError):
    pass


@dataclass
class Fetched:
    status: int
    url: str
    headers: dict
    body: bytes


def check_url(url: str) -> str:
    """Nur `http(s)` mit Host - sonst eine Meldung fuer den Menschen."""
    url = (url or "").strip()
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname or len(url) > 2000:
        raise OutboundError(tr("Nur Adressen mit http:// oder https://."))
    return url


def fetch(method: str, url: str, *, purpose: str, public_only: bool, timeout: float, max_bytes: int,
          deadline: float, follow: int = 0, headers: dict | None = None, explain: bool = False) -> Fetched:
    """
    Ein Abruf, hoechstens `max_bytes` gelesen und fertig bis `deadline` (`time.monotonic()`).
    `follow`: wie viele Umleitungen - jede Station wird neu geprueft (`public_only` gilt fuer jedes
    Ziel, nicht nur das erste). `explain`: die genaue Meldung bei Zielen im eigenen Netz.
    """
    current = check_url(url)

    def left() -> float:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise OutboundError(tr("{host} braucht zu lange.", host=urlsplit(current).hostname))
        return remaining

    for _ in range(follow + 1):
        sent = dict(headers or {})
        kwargs: dict = {}
        target = current
        if public_only:
            try:
                address = check_public(current)
            except PrivateTarget:
                if explain:
                    raise
                raise OutboundError(tr("{host} ist nicht erreichbar.", host=urlsplit(current).hostname)) from None
            if address:
                target = pinned(current, address, sent, kwargs)
        response, chunks = stream(method, target, purpose=purpose, timeout=min(timeout, left()), headers=sent,
                                  chunk_size=None, **kwargs)
        try:
            if response.status_code in REDIRECTS and response.headers.get("location") and follow:
                current = check_url(urljoin(current, response.headers["location"]))
                continue
            body = bytearray()
            if method != "HEAD" and max_bytes > 0:
                for chunk in chunks:
                    left()
                    body += chunk
                    if len(body) > max_bytes:
                        raise TooLarge(tr("{host} schickt zu viel.", host=urlsplit(current).hostname))
            return Fetched(response.status_code, current, dict(response.headers), bytes(body))
        finally:
            chunks.close()
    raise OutboundError(tr("Zu viele Umleitungen."))
