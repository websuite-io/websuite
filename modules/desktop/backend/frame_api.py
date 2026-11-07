"""
Laesst sich eine fremde Seite einbetten? (Desktop 1.0) - `POST /api/desktop/frame` mit `{"url": …}`.

Im Browser laesst es sich nicht erkennen: auch ein Rahmen, den die Seite verbietet, meldet `load`.
Die Antwort steht in ihren Kopfzeilen (`X-Frame-Options`, `Content-Security-Policy: frame-ancestors`)
- die liest der Server, mit derselben Auswertung wie beim Anlegen eines Links
(`core.backend.platform.link_probe.frame_verdict`). Ist Einbetten verboten, zeigt das Fenster gleich
„Im Tab oeffnen“ statt leer zu bleiben.

Ein Abruf fremder Adressen, die ein Benutzer eintippt - deshalb eng:

- **nur ins Internet** (`public_only=True`): jede Station, auch nach Umleitungen, wird neu geprueft
  und auf die gepruefte Adresse festgelegt - kein Weg ins eigene Netz (SSRF);
- **ohne Abfrage und Anker** (`without_secrets`): Einmal-Schluessel in der Adresse gehen nicht hinaus;
- **mit fester Frist**: die Abrufe laufen in einem kleinen eigenen Pool (`check_with_deadline`), die
  Anfrage wartet hoechstens 5 s, auch wenn ein Dienst seine Kopfzeilen verschleppt;
- **nur Kopfzeilen**: `HEAD`, und nur wenn der Dienst das nicht kennt ein `GET`, dessen Inhalt nie
  gelesen wird; hoechstens 3 Umleitungen, alles zusammen in 4 s;
- **nur mit Sitzung** (`session_only`, kein API-Schluessel) und als `POST` mit CSRF - eine fremde Seite
  kann den Abruf nicht ausloesen; auf einer Demo zu (Demo-Sperre, und nach aussen geht dort ohnehin
  nichts);
- **gebremst**: 60 Abrufe je Konto und Stunde; das Urteil liegt 10 Minuten je Host im
  Zwischenspeicher (ein unbekanntes eine Minute) und zaehlt dann nicht;
- **die Antwort ist nur ein Urteil** (`true`, `false`, `null` fuer „unbekannt“) - kein Status, kein
  Fehlertext, nichts vom Inhalt. Wer so etwas abfragt, erfaehrt nichts, was er nicht auch im Tab saehe.
"""

from __future__ import annotations

import time
from datetime import timedelta
from urllib.parse import urljoin, urlsplit

from django.core.cache import cache
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr
from core.backend.outbound import OutboundError, request as outbound, stream
from core.backend.platform.access import public_url
from core.backend.platform.link_probe import DeadlinePool, frame_verdict, origin, without_secrets

from .windows_api import web_url

router = Router(auth=django_auth)

#: Umleitungen, denen gefolgt wird (wie der Browser, nur kuerzer).
MAX_HOPS = 3
#: Alles zusammen, in Sekunden - das Fenster soll nicht auf die Pruefung warten.
DEADLINE = 4.0
#: Abrufe je Konto und Stunde (Treffer im Zwischenspeicher zaehlen nicht).
LIMIT = 60
#: So lange gilt ein Urteil je Host - ein unbekanntes (nicht erreichbar, Frist um) kuerzer.
CACHE_SECONDS = 600
CACHE_UNKNOWN = 60
REDIRECTS = (301, 302, 303, 307, 308)
PURPOSE = "desktop.frame"
#: Die Abrufe laufen hier, nicht im Arbeiter der Anfrage: die Frist von httpx gilt je Lesen, und ein
#: Dienst, der seine Kopfzeilen Byte fuer Byte schickt, hielte ihn sonst fest. So wartet die Anfrage
#: hoechstens die Frist; mehr als `WORKERS` haengende Abrufe gibt es nicht, weitere warten nicht.
WORKERS = 4
_pool = DeadlinePool("desktop-frame", WORKERS)


def cache_key(url: str, own: str) -> str:
    return f"desktop.frame:{origin(own)}:{origin(url)}"


def _headers(method: str, url: str, timeout: float):
    """Status und Kopfzeilen einer Station - der Inhalt wird nie gelesen."""
    if method == "HEAD":
        response = outbound("HEAD", url, purpose=PURPOSE, public_only=True, raise_for_status=False,
                            timeout=timeout, retry=False)
        return response.status_code, response.headers
    response, body = stream("GET", url, purpose=PURPOSE, public_only=True, timeout=timeout)
    try:
        return response.status_code, response.headers
    finally:
        body.close()


def check(url: str, own: str) -> bool | None:
    """
    Darf `own` (die WebSuite) die Seite `url` einbetten? `None`: nicht festzustellen (nicht
    erreichbar, im eigenen Netz, Demo, Frist um) - dann wartet das Fenster wie bisher auf die Seite.
    """
    started = time.monotonic()
    current, method = without_secrets(url), "HEAD"
    for _ in range(MAX_HOPS + 2):
        remaining = DEADLINE - (time.monotonic() - started)
        if remaining <= 0.2:
            return None
        try:
            status, headers = _headers(method, current, remaining)
        except OutboundError:
            return None
        if status in REDIRECTS and headers.get("location"):
            current, method = without_secrets(urljoin(current, headers["location"])), "HEAD"
            if not web_url(current):
                return None
            continue
        if method == "HEAD" and status in (405, 501):
            method = "GET"  # kennt kein HEAD - dieselbe Adresse noch einmal, nur die Kopfzeilen
            continue
        if status >= 400:
            # Eine Fehlerseite traegt oft andere Kopfzeilen als die Seite selbst.
            return None
        allowed, _ = frame_verdict(headers, origin(own), origin(current))
        return allowed
    return None


def check_with_deadline(url: str, own: str) -> bool | None:
    """`check` mit fester Gesamtfrist fuer die Anfrage - auch wenn ein Abruf haengt."""
    return _pool.run(check, url, own, timeout=DEADLINE + 1)


@router.post("")
def frame(request, body: dict = Body(...)):
    url = body.get("url") if isinstance(body, dict) else None
    if not web_url(url) or not urlsplit(url).hostname:
        raise HttpError(422, tr("Eine fremde Seite im Fenster braucht eine Adresse mit https:// oder http://."))
    own = public_url(request)
    # Eine Seite mit http:// in einer App mit https:// laedt der Browser im Rahmen ohnehin nicht.
    if own.startswith("https://") and url.lower().startswith("http://"):
        return {"frameable": False}
    if origin(url) == origin(own):
        return {"frameable": None}
    key = cache_key(url, own)
    hit = cache.get(key)
    if hit is not None:
        return {"frameable": hit.get("frameable")}

    from core.backend.accounts import throttle

    if throttle.too_often(f"desktop-frame:{request.user.pk}", LIMIT, timedelta(hours=1)):
        raise HttpError(429, tr("Zu viele Prüfungen in kurzer Zeit - bitte später noch einmal."))
    verdict = check_with_deadline(url, own)
    cache.set(key, {"frameable": verdict}, CACHE_SECONDS if verdict is not None else CACHE_UNKNOWN)
    return {"frameable": verdict}
