"""
Die Pruefungen - als Aufgaben des Core angemeldet (`apps.py`, `register_schedule`).

- **Erreichbarkeit** (alle 15 Minuten): die Startseite abrufen, Weiterleitungen folgen, Zeit
  messen; dazu das Zertifikat per TLS-Handschlag. Langsam heisst: ueber `SLOW_MS`.
- **WordPress** (einmal am Tag): der Bericht des Plugins (`wordpress.py`) - nur fuer Seiten
  mit Verbindung.

Abgerufen wird parallel (`WORKERS`), geschrieben wird danach in einem Zug.
"""

from __future__ import annotations

import socket
import ssl
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone as dt_timezone
from urllib.parse import urljoin, urlsplit

from django.conf import settings
from django.db import connection as db_connection
from django.utils import timezone

from core.backend.outbound import DemoBlocked, OutboundError, check_public, request
from core.backend.i18n import tr
from core.backend.outbound.client import demo_check
from core.backend.platform.events import notify

from . import umami, wordpress
from .models import Website, WebsiteCheck, WebsiteDay, normalize_url

SLOW_MS = 3000
MAX_REDIRECTS = 5
WORKERS = 8
KEEP_DAYS = 30


@dataclass
class Reachability:
    status: str
    http_status: int | None = None
    response_ms: int | None = None
    detail: str = ""
    cert_expires_at: datetime | None = None
    cert_issuer: str = ""


def certificate(url: str) -> tuple[datetime | None, str, str]:
    """Ablauf, Aussteller und - wenn es nicht passt - der Grund. Nur fuer HTTPS."""
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname:
        return None, "", ""
    try:
        # Auf einer Demo-Instanz geht auch die Pruefung des Zertifikats nicht hinaus.
        demo_check(url, "webseiten.certificate")
        address = check_public(url)
    except OutboundError:
        return None, "", ""
    context = ssl.create_default_context()
    # Zur geprueften Adresse verbinden, nicht den Namen noch einmal aufloesen - sonst koennte er
    # inzwischen ins interne Netz zeigen (DNS-Rebinding, Review w3 vom 21.10.2026, F7). Der Name
    # bleibt fuer SNI und die Pruefung des Zertifikats. `None` nur, wenn der Betreiber interne Ziele
    # erlaubt (`MODULSTACK_OUTBOUND_ALLOW_PRIVATE`) oder in Tests mit nachgebautem Netz.
    target = address or parts.hostname
    try:
        with socket.create_connection((target, parts.port or 443), timeout=10) as sock:
            with context.wrap_socket(sock, server_hostname=parts.hostname) as tls:
                cert = tls.getpeercert()
    except ssl.SSLCertVerificationError as error:
        return None, "", f"Zertifikat ungültig: {error.verify_message or error.reason}"
    except (OSError, ssl.SSLError):
        return None, "", ""  # nicht erreichbar - das meldet der Abruf
    expires = datetime.fromtimestamp(ssl.cert_time_to_seconds(cert["notAfter"]), tz=dt_timezone.utc)
    issuer = dict(item for rdn in cert.get("issuer", ()) for item in rdn)
    return expires, str(issuer.get("organizationName") or issuer.get("commonName") or "")[:200], ""


def check_reachability(url: str) -> Reachability:
    """Die Startseite abrufen - ohne eigene Datenbankarbeit, damit es in einem Thread laufen kann."""
    address = normalize_url(url)
    started = time.monotonic()
    try:
        for _ in range(MAX_REDIRECTS + 1):
            # Die Adresse tippt ein Benutzer ein - also nur Ziele im Internet, bei jeder Weiterleitung neu.
            response = request("GET", address, purpose="webseiten.status", raise_for_status=False,
                               retry=False, attempts=1, timeout=15, public_only=True)
            if response.status_code not in (301, 302, 303, 307, 308) or "location" not in response.headers:
                break
            address = urljoin(address, response.headers["location"])
        elapsed = int((time.monotonic() - started) * 1000)
    except DemoBlocked as error:
        return Reachability(Website.DOWN, detail=str(error)[:300])
    except OutboundError as error:
        _, _, cert_problem = certificate(address)
        if cert_problem:
            return Reachability(Website.ERROR, detail=cert_problem)
        return Reachability(Website.DOWN, detail=str(error)[:300])
    expires, issuer, cert_problem = certificate(normalize_url(url))
    code = response.status_code
    if code >= 400:
        status, detail = Website.ERROR, f"HTTP {code}"
    elif code in (301, 302, 303, 307, 308):
        status, detail = Website.ERROR, "Zu viele Weiterleitungen."
    elif cert_problem:
        status, detail = Website.ERROR, cert_problem
    elif elapsed > SLOW_MS:
        status, detail = Website.SLOW, f"{elapsed} ms"
    else:
        status, detail = Website.OK, ""
    return Reachability(status, code, elapsed, detail, expires, issuer)


def _in_thread(url: str) -> Reachability:
    try:
        return check_reachability(url)
    finally:
        # Das Protokoll der Aufrufe (`OutboundCall`) oeffnet je Thread eine Verbindung.
        db_connection.close()


def apply_reachability(website: Website, result: Reachability, now: datetime) -> None:
    before = website.status
    if result.status == Website.OK:
        website.problem_since = None
    elif website.status in (Website.OK, Website.UNKNOWN) or website.problem_since is None:
        website.problem_since = now
    website.status = result.status
    website.http_status = result.http_status
    website.response_ms = result.response_ms
    website.status_detail = result.detail
    website.checked_at = now
    if result.cert_expires_at is not None:
        website.cert_expires_at = result.cert_expires_at
        website.cert_issuer = result.cert_issuer
    website.save(update_fields=[
        "status", "http_status", "response_ms", "status_detail", "checked_at", "problem_since",
        "cert_expires_at", "cert_issuer", "updated_at",
    ])
    WebsiteCheck.objects.create(website=website, status=result.status, http_status=result.http_status,
                                response_ms=result.response_ms)
    # Wechsel in den Ereignisspeicher (Core) - Ausfaelle und Wiederkehr; die Messungen selbst
    # stehen in `WebsiteCheck`. Der erste Befund nach „unbekannt“ ist kein Wechsel.
    if before != result.status and before != Website.UNKNOWN:
        notify("webseiten.site.status_changed", {"id": str(website.pk), "name": website.name, "url": website.url,
                                                 "from": before, "to": result.status,
                                                 "http_status": result.http_status, "response_ms": result.response_ms})


def check_websites(websites: list[Website]) -> dict[str, int]:
    """Erreichbarkeit pruefen und speichern - zaehlt je Status."""
    if not websites:
        return {}
    with ThreadPoolExecutor(max_workers=min(WORKERS, len(websites))) as pool:
        results = list(pool.map(lambda w: _in_thread(w.url), websites))
    now = timezone.now()
    counts: dict[str, int] = {}
    for website, result in zip(websites, results):
        apply_reachability(website, result, now)
        counts[result.status] = counts.get(result.status, 0) + 1
    return counts


def demo_without_outbound() -> bool:
    """Eine Demo ohne Weg nach aussen (`MODULSTACK_DEMO_OUTBOUND`) - dort waere jede Seite „nicht erreichbar“."""
    return bool(getattr(settings, "DEMO", False)) and not getattr(settings, "DEMO_OUTBOUND", False)


def check_all_reachability() -> str:
    if demo_without_outbound():
        # Der Stand der Demo-Daten bleibt stehen; „Jetzt prüfen“ an einer Seite geht weiter (und zeigt, warum nicht).
        return tr("Demo-Instanz: keine Prüfung nach außen.")
    counts = check_websites(list(Website.objects.all()))
    WebsiteCheck.objects.filter(created_at__lt=timezone.now() - timedelta(days=KEEP_DAYS)).delete()
    labels = dict(Website.STATUSES)
    return " · ".join(f"{count} {labels[status]}" for status, count in sorted(counts.items())) or "Keine Seiten."


def check_wordpress(website: Website) -> None:
    """Den Bericht des Plugins holen und speichern; ein Fehler steht an der Seite."""
    connection = wordpress.connection_for(website)
    if connection is None:
        return
    now = timezone.now()
    try:
        data = wordpress.normalize(
            wordpress.fetch_status(connection.url or website.url, *wordpress.credentials(connection))
        )
    except wordpress.WordPressError as error:
        website.wordpress_error = str(error)[:300]
        website.wordpress_checked_at = now
        website.save(update_fields=["wordpress_error", "wordpress_checked_at", "updated_at"])
        return
    for key, value in data.items():
        setattr(website, key, value)
    website.wordpress_error = ""
    website.wordpress_checked_at = now
    website.save(update_fields=[*data, "wordpress_error", "wordpress_checked_at", "updated_at"])


def check_all_wordpress() -> str:
    websites = [w for w in Website.objects.exclude(connection_id="")]
    for website in websites:
        check_wordpress(website)
    failed = sum(1 for w in websites if w.wordpress_error)
    updates = sum(w.updates_count for w in websites if not w.wordpress_error)
    return f"{len(websites)} Seiten mit Plugin · {updates} Updates offen" + (f" · {failed} mit Fehler" if failed else "")


HISTORY_DAYS = 90
REFRESH_DAYS = 14


def fetch_umami(website: Website) -> None:
    """Besucher von heute, 7 Tage, Vorwoche und die letzten Tage einzeln - ein Fehler steht an der Seite."""
    client = umami.client_for(website)
    if client is None:
        return
    now = timezone.now()
    local = timezone.localtime(now)
    midnight = local.replace(hour=0, minute=0, second=0, microsecond=0)
    try:
        today = client.stats(website.umami_website_id, midnight, now)
        week = client.stats(website.umami_website_id, now - timedelta(days=7), now)
        days = client.daily(website.umami_website_id, midnight - timedelta(days=REFRESH_DAYS - 1), now)
    except umami.UmamiError as error:
        website.umami_error = str(error)[:300]
        website.umami_checked_at = now
        website.save(update_fields=["umami_error", "umami_checked_at", "updated_at"])
        return
    for day, values in days.items():
        WebsiteDay.objects.update_or_create(website=website, day=day, defaults=values)
    WebsiteDay.objects.filter(website=website, day__lt=(local - timedelta(days=HISTORY_DAYS)).date()).delete()
    website.visitors_today = today["visitors"]
    website.visitors_7d = week["visitors"]
    website.visitors_prev_7d = week["previous"]["visitors"]
    website.pageviews_7d = week["pageviews"]
    website.umami_error = ""
    website.umami_checked_at = now
    website.save(update_fields=["visitors_today", "visitors_7d", "visitors_prev_7d", "pageviews_7d",
                                "umami_error", "umami_checked_at", "updated_at"])


def check_all_umami() -> str:
    websites = list(Website.objects.exclude(umami_connection_id="").exclude(umami_website_id=""))
    for website in websites:
        fetch_umami(website)
    failed = sum(1 for w in websites if w.umami_error)
    visitors = sum(w.visitors_7d or 0 for w in websites if not w.umami_error)
    return f"{len(websites)} Seiten mit Umami · {visitors} Besucher in 7 Tagen" + (f" · {failed} mit Fehler" if failed else "")
