"""Der Client selbst - siehe `__init__.py` fuer das Warum."""

import logging
import os
import ssl
import time
from functools import cache
from urllib.parse import urlsplit

import httpx

from core.backend.registry.activation import core_version
from core.backend.i18n import tr

log = logging.getLogger(__name__)

#: Verbinden darf kurz dauern, Antworten etwas laenger.
DEFAULT_TIMEOUT = httpx.Timeout(10.0, connect=5.0)
#: Gefahrlos wiederholbar (RFC 9110, idempotente Methoden).
IDEMPOTENT = frozenset({"GET", "HEAD", "OPTIONS", "PUT", "DELETE"})
#: Voruebergehend - ein zweiter Versuch hat Aussicht.
TRANSIENT_STATUS = frozenset({502, 503, 504})
#: Pausen vor dem 2. und 3. Versuch.
BACKOFF = (0.5, 1.5)

#: Fuer Tests: ein `httpx.MockTransport` statt des Netzes.
_transport: httpx.BaseTransport | None = None

#: Wo Linux die Zertifikate ablegt, denen der Server vertraut (Debian/Ubuntu, Fedora/RHEL).
SYSTEM_CA_FILES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt")


@cache
def system_trust() -> ssl.SSLContext | bool:
    """
    Den Zertifikaten des Systems vertrauen, nicht nur der Liste, die Python mitbringt (certifi).

    So gilt auch eine eigene Zertifizierungsstelle, der der Server vertraut - etwa die von Caddy bei
    `tls internal` auf einem Server mit Libre Workspace (`/usr/local/share/ca-certificates`).
    `SSL_CERT_FILE` geht vor; ohne Liste des Systems (macOS) bleibt es bei certifi.
    """
    path = os.environ.get("SSL_CERT_FILE") or next((p for p in SYSTEM_CA_FILES if os.path.isfile(p)), "")
    return ssl.create_default_context(cafile=path) if path else True


def _describe(exc: httpx.TransportError) -> str:
    """Ein Zertifikat, dem nicht vertraut wird, sagt das - nicht nur „Netzfehler“."""
    text = str(exc)
    if "CERTIFICATE_VERIFY_FAILED" in text or isinstance(exc.__cause__, ssl.SSLCertVerificationError):
        return tr("Zertifikat nicht vertrauenswürdig")
    return tr("Netzfehler: {name}", name=exc.__class__.__name__)


class OutboundError(Exception):
    """Ein Aufruf nach aussen ist gescheitert - Netz, Zeitlimit oder Fehlerstatus."""

    def __init__(self, message: str, *, status: int | None = None, response: httpx.Response | None = None):
        super().__init__(message)
        self.status = status
        self.response = response


class PrivateTarget(OutboundError):
    """
    Ein Ziel im eigenen Netz, abgelehnt von `check_public`. Eigene Art, damit ein Aufrufer die
    Meldung fuer Konten ohne Adminrecht neutral fassen kann - sonst verriete sie, wohin ein Name
    im eigenen Netz zeigt.
    """


def _record(*, purpose, method, url, status, attempts, started, ok, error=""):
    """Ins Protokoll - und wenn das scheitert, nur ins Log: es darf den Aufruf nie kosten."""
    from core.backend.platform.models import OutboundCall

    parts = urlsplit(url)
    try:
        OutboundCall.objects.create(
            purpose=purpose[:60], method=method, host=(parts.hostname or "")[:255],
            path=(parts.path or "/")[:500], status=status, attempts=attempts,
            duration_ms=int((time.monotonic() - started) * 1000), ok=ok, error=error[:500],
        )
    except Exception:  # noqa: BLE001
        log.exception("Protokoll eines Aufrufs nach aussen nicht geschrieben")


def check_public(url: str) -> str | None:
    """
    Nur Ziele im Internet - fuer Adressen, die ein Benutzer eintippt (`public_only=True`).

    Sonst liesse sich der Server dazu bringen, Dienste im eigenen Netz abzufragen (SSRF):
    `127.0.0.1`, `192.168.…`, `10.…`, `169.254.169.254` und Co. Jede Adresse, auf die der
    Name zeigt, muss oeffentlich sein; bei Weiterleitungen prueft der Aufrufer jedes Ziel neu.

    Gibt die gepruefte Adresse zurueck, zu der `request` dann verbindet (oder `None`, wenn nicht
    geprueft wurde). Loeste httpx den Namen danach selbst noch einmal auf, koennte ein Name mit
    kurzer Lebensdauer zwischen beiden Abfragen auf eine interne Adresse wechseln (DNS-Rebinding,
    Sicherheits-Review 21.10.2026).
    """
    import ipaddress
    import socket

    parts = urlsplit(url)
    host = parts.hostname
    if parts.scheme not in ("http", "https") or not host:
        raise OutboundError(tr("Nur Adressen mit http:// oder https://."))
    if _transport is not None and not isinstance(_transport, httpx.HTTPTransport):
        return None  # Tests mit nachgebautem Netz: es gibt keine Namen aufzuloesen
    # Der Betreiber kann es erlauben - etwa wenn eigene Webseiten im eigenen Netz liegen und der
    # DNS des Servers (Samba bei Libre Workspace) ihre Namen auf interne Adressen aufloest.
    # Metadaten der Cloud und Link-Local bleiben auch dann zu.
    if os.environ.get("MODULSTACK_OUTBOUND_ALLOW_PRIVATE", "").lower() in ("1", "true", "yes"):
        return check_never(url)
    try:
        infos = socket.getaddrinfo(host, parts.port or (443 if parts.scheme == "https" else 80),
                                   proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise OutboundError(tr("{host} nicht erreichbar (Name unbekannt).", host=host)) from exc
    checked = []
    for info in infos:
        address = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        if not address.is_global or address.is_multicast:
            raise PrivateTarget(tr("{host} zeigt ins interne Netz - solche Ziele ruft der Server nicht ab.", host=host))
        checked.append(address)
    return str(checked[0]) if checked else None


#: Nie ein Ziel, auch wo das eigene Netz erlaubt ist: die Metadaten-Dienste der Cloud (dort liegen Zugangsdaten des
#: Servers) und Link-Local ueberhaupt (169.254.0.0/16, fe80::/10) - kein Dienst eines Benutzers wohnt dort.
METADATA_ADDRESSES = frozenset({"169.254.169.254", "169.254.170.2", "100.100.100.200", "fd00:ec2::254"})


def check_never(url: str) -> str | None:
    """
    Fuer jeden Abruf ohne `public_only` (Webhooks, Automationen, KI-Verbindung eines Admins - das eigene Netz ist dort
    gewollt): kein Ziel unter den Metadaten-Diensten der Cloud und kein Link-Local, auch nicht ueber einen Namen und
    auch nicht mit `MODULSTACK_OUTBOUND_ALLOW_PRIVATE`. Gibt die gepruefte Adresse zurueck, zu der `request` dann
    verbindet (gegen DNS-Rebinding wie bei `check_public`), oder `None`, wenn nicht aufgeloest wurde.
    """
    import ipaddress
    import socket

    parts = urlsplit(url)
    host = parts.hostname
    if parts.scheme not in ("http", "https") or not host:
        raise OutboundError(tr("Nur Adressen mit http:// oder https://."))
    if _transport is not None and not isinstance(_transport, httpx.HTTPTransport):
        return None  # Tests mit nachgebautem Netz

    def refused(address) -> bool:
        mapped = getattr(address, "ipv4_mapped", None) or address
        return str(mapped) in METADATA_ADDRESSES or mapped.is_link_local

    try:
        literal = ipaddress.ip_address(host.strip("[]").split("%", 1)[0])
    except ValueError:
        literal = None
    if literal is not None:
        # Schon eine Adresse (etwa ein festgelegtes Ziel aus `check_public`) - kein DNS, nichts festzulegen.
        if refused(literal):
            raise PrivateTarget(tr("{host} zeigt auf Metadaten der Cloud oder Link-Local - solche Ziele ruft der Server nie ab.",
                                   host=host))
        return None
    try:
        infos = socket.getaddrinfo(host, parts.port or (443 if parts.scheme == "https" else 80),
                                   proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise OutboundError(tr("{host} nicht erreichbar (Name unbekannt).", host=host)) from exc
    checked = []
    for info in infos:
        address = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        if refused(address):
            raise PrivateTarget(tr("{host} zeigt auf Metadaten der Cloud oder Link-Local - solche Ziele ruft der Server nie ab.",
                                   host=host))
        checked.append(address)
    return str(checked[0]) if checked else None


def pinned(url: str, address: str, headers: dict, kwargs: dict) -> str:
    """
    Die Adresse auf die gepruefte IP festlegen. Der Name bleibt fuer `Host` und - bei https - fuer
    SNI und die Pruefung des Zertifikats (`sni_hostname`).
    """
    parts = urlsplit(url)
    host = parts.hostname or ""
    literal = f"[{address}]" if ":" in address else address
    netloc = literal + (f":{parts.port}" if parts.port else "")
    headers.setdefault("Host", host + (f":{parts.port}" if parts.port else ""))
    if parts.scheme == "https":
        kwargs["extensions"] = {**(kwargs.get("extensions") or {}), "sni_hostname": host}
    return parts._replace(netloc=netloc).geturl()


class DemoBlocked(OutboundError):
    """
    Auf einer Demo-Instanz geht nichts nach aussen (Core 1.3.7): Webhooks, Regeln der Automationen,
    Abgleiche, Pruefungen von Verbindungen - Besucher sollen die Demo nicht als Sprungbrett nutzen.
    Nur mit `MODULSTACK_DEMO_OUTBOUND=1` erlaubt.
    """


class PracticeBlocked(OutboundError):
    """Im Uebungsmodus (Core 1.3.8, `platform/practice.py`) geht nichts nach aussen - die Anfrage wird verworfen."""


def demo_check(url: str, purpose: str) -> None:
    """Auf einer Demo ohne `MODULSTACK_DEMO_OUTBOUND=1` scheitert jeder Abruf mit `DemoBlocked`."""
    from django.conf import settings

    from core.backend.platform.practice import practicing

    if practicing():
        _record(purpose=purpose, method="-", url=url, status=None, attempts=0, started=time.monotonic(), ok=False,
                error="practice")
        raise PracticeBlocked(tr("Im Übungsmodus geht nichts nach außen ({hostname}).", hostname=urlsplit(url).hostname))
    if getattr(settings, "DEMO", False) and not getattr(settings, "DEMO_OUTBOUND", False):
        _record(purpose=purpose, method="-", url=url, status=None, attempts=0, started=time.monotonic(), ok=False,
                error="demo")
        raise DemoBlocked(tr("Auf einer Demo-Instanz geht nichts nach außen ({hostname}).",
                             hostname=urlsplit(url).hostname))


def request(
    method: str,
    url: str,
    *,
    purpose: str = "",
    public_only: bool = False,
    retry: bool | None = None,
    attempts: int = 3,
    timeout: httpx.Timeout | float | None = None,
    raise_for_status: bool = True,
    verify: bool | str = True,
    **kwargs,
) -> httpx.Response:
    """
    Ein Aufruf nach aussen. `kwargs` gehen an `httpx` (`json`, `params`, `headers`, …).

    `retry` - None heisst: wiederholen, wenn die Methode idempotent ist.
    `raise_for_status` - ein Status ab 400 wird zu `OutboundError`.
    `verify` - Zertifikate prüfen (Vorgabe: mit den Zertifikaten des Systems, `system_trust`)
    oder der Pfad zu einer eigenen Zertifizierungsstelle. Nie `False` im Betrieb.
    `public_only` - nur Ziele im Internet (`check_public`), fuer Adressen von Benutzern.
    """
    demo_check(url, purpose)
    method = method.upper()
    may_retry = (method in IDEMPOTENT) if retry is None else retry
    tries = max(1, attempts if may_retry else 1)
    headers = {"User-Agent": f"Modulstack/{core_version()}", **(kwargs.pop("headers", None) or {})}
    target = url
    # Mit `public_only` nur das Internet; sonst wenigstens nie Metadaten der Cloud und Link-Local.
    address = check_public(url) if public_only else check_never(url)
    if address:
        target = pinned(url, address, headers, kwargs)
    started = time.monotonic()
    last_error = ""

    with httpx.Client(
        timeout=timeout or DEFAULT_TIMEOUT, transport=_transport, follow_redirects=False,
        verify=system_trust() if verify is True else verify,
    ) as client:
        for attempt in range(1, tries + 1):
            try:
                response = client.request(method, target, headers=headers, **kwargs)
            except httpx.TimeoutException:
                last_error = "Zeitlimit überschritten"
            except httpx.TransportError as exc:
                last_error = _describe(exc)
            else:
                if response.status_code in TRANSIENT_STATUS and attempt < tries:
                    last_error = f"HTTP {response.status_code}"
                else:
                    ok = response.status_code < 400
                    _record(purpose=purpose, method=method, url=url, status=response.status_code,
                            attempts=attempt, started=started, ok=ok,
                            error="" if ok else f"HTTP {response.status_code}")
                    if not ok and raise_for_status:
                        raise OutboundError(
                            tr("{hostname} antwortet mit {status_code}.", hostname=urlsplit(url).hostname, status_code=response.status_code),
                            status=response.status_code, response=response,
                        )
                    return response
            if attempt < tries:
                time.sleep(BACKOFF[min(attempt - 1, len(BACKOFF) - 1)])

    _record(purpose=purpose, method=method, url=url, status=None, attempts=tries,
            started=started, ok=False, error=last_error)
    raise OutboundError(tr("{hostname} nicht erreichbar ({last_error}).", hostname=urlsplit(url).hostname, last_error=last_error))


def stream(
    method: str,
    url: str,
    *,
    purpose: str = "",
    timeout: httpx.Timeout | float | None = None,
    verify: bool | str = True,
    chunk_size: int | None = 1024 * 1024,
    public_only: bool = False,
    **kwargs,
):
    """
    Wie `request`, aber die Antwort wird durchgereicht statt geladen - fuer grosse Dateien.

    Gibt `(response, chunks)` zurueck: Status und Kopf sind schon da, der Inhalt kommt Stueck
    fuer Stueck aus `chunks` (etwa in eine `StreamingHttpResponse`). Erst wenn `chunks` zu Ende
    gelesen oder geschlossen ist, wird die Verbindung frei - `close()` gilt auch ungelesen.
    `chunk_size=None`: jedes Stueck, wie es ankommt (fuer Fristen je Stueck). Keine Wiederholung - ein halber
    Download laesst sich nicht unbemerkt neu anfangen. `public_only` wie bei `request`.
    """
    demo_check(url, purpose)
    method = method.upper()
    headers = {"User-Agent": f"Modulstack/{core_version()}", **(kwargs.pop("headers", None) or {})}
    target = url
    # Mit `public_only` nur das Internet; sonst wenigstens nie Metadaten der Cloud und Link-Local.
    address = check_public(url) if public_only else check_never(url)
    if address:
        target = pinned(url, address, headers, kwargs)
    started = time.monotonic()
    client = httpx.Client(
        timeout=timeout or DEFAULT_TIMEOUT, transport=_transport, follow_redirects=False,
        verify=system_trust() if verify is True else verify,
    )
    try:
        response = client.send(client.build_request(method, target, headers=headers, **kwargs), stream=True)
    except httpx.TimeoutException as exc:
        client.close()
        _record(purpose=purpose, method=method, url=url, status=None, attempts=1, started=started, ok=False,
                error="Zeitlimit überschritten")
        raise OutboundError(tr("{hostname} nicht erreichbar (Zeitlimit überschritten).", hostname=urlsplit(url).hostname)) from exc
    except httpx.TransportError as exc:
        client.close()
        _record(purpose=purpose, method=method, url=url, status=None, attempts=1, started=started, ok=False,
                error=_describe(exc))
        raise OutboundError(tr("{hostname} nicht erreichbar ({value}).", hostname=urlsplit(url).hostname, value=_describe(exc))) from exc
    ok = response.status_code < 400
    _record(purpose=purpose, method=method, url=url, status=response.status_code, attempts=1, started=started,
            ok=ok, error="" if ok else f"HTTP {response.status_code}")

    return response, Body(response, client, chunk_size)


class Body:
    """
    Der Inhalt einer Antwort aus `stream`, Stueck fuer Stueck. `close()` gibt die Verbindung frei -
    auch wenn nie gelesen wurde (HEAD, Umleitung): ein Generator liefe sein `finally` dann nicht,
    und Antwort und Client blieben offen. Am Ende des Inhalts oder bei einem Fehler schliesst er
    sich selbst; `StreamingHttpResponse` ruft `close()` am Ende der Antwort.
    """

    def __init__(self, response: httpx.Response, client: httpx.Client, chunk_size: int | None):
        self._response, self._client, self._chunk_size = response, client, chunk_size
        self._parts = None

    def __iter__(self):
        return self

    def __next__(self) -> bytes:
        if self._parts is None:
            self._parts = self._response.iter_bytes(self._chunk_size)
        try:
            return next(self._parts)
        except BaseException:
            self.close()
            raise

    def close(self) -> None:
        self._response.close()
        self._client.close()
