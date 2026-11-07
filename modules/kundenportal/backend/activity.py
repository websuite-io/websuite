"""
Aktivität des Kontos (Kunden-Portal 0.6): die letzten Anmeldungen eines Zugangs und „überall abmelden“.

- **Aufgezeichnet** wird jede Anmeldung eines Zugangs dieses Moduls (`user_logged_in`, angemeldet mit
  `connect_receiver(..., module="kundenportal")` - aus heißt aus): wann, Browser und System aus dem
  User-Agent (ohne Version), die gekürzte Adresse (`short_origin`: IPv4 ohne letztes Byte, IPv6 als
  /48) - nie die volle IP. Die Sitzung nur als SHA-256 ihres Schlüssels (`models.PortalLogin`).
- **Gezeigt** wird nur dem Zugang selbst, mit „dieses Gerät“ und „noch angemeldet“.
- **Beenden** kann der Zugang nur eigene Sitzungen: eine bestimmte (nicht die eigene) oder alle außer
  der eigenen - frisch angemeldet (`require_recent_login`): an einem offenen Browser soll niemand den
  Kunden auf seinen anderen Geräten hinauswerfen und so unbemerkt bleiben.

Die Sitzungen stehen in Djangos Tabelle ohne Spalte für das Konto; gesucht wird darum über alle
(`sessions_of`) - so macht es der Core beim Zurücksetzen des zweiten Faktors auch.
"""

from __future__ import annotations

import hashlib
import ipaddress
import re
from datetime import timedelta

from django.utils import timezone

from core.backend.accounts.throttle import client_ip
from core.backend.platform.portal import portal_account

from .models import PortalLogin

MODULE = "kundenportal"

_BROWSERS = (("Edg/", "Edge"), ("OPR/", "Opera"), ("Firefox/", "Firefox"), ("FxiOS/", "Firefox"),
             ("CriOS/", "Chrome"), ("Chrome/", "Chrome"), ("Safari/", "Safari"))
_SYSTEMS = (("iPhone", "iOS"), ("iPad", "iPadOS"), ("Android", "Android"), ("Windows", "Windows"),
            ("Mac OS X", "macOS"), ("Macintosh", "macOS"), ("CrOS", "ChromeOS"), ("Linux", "Linux"))


def session_hash(key: str | None) -> str:
    return hashlib.sha256(key.encode()).hexdigest() if key else ""


def device_of(user_agent: str) -> str:
    """„Firefox · macOS“ - nur Namen, keine Versionen; leer, wenn nichts passt."""
    agent = str(user_agent or "")[:500]
    browser = next((name for mark, name in _BROWSERS if mark in agent), "")
    system = next((name for mark, name in _SYSTEMS if mark in agent), "")
    return " · ".join(filter(None, [browser, system]))[:80]


def short_origin(ip: str) -> str:
    """Die gekürzte Adresse: `203.0.113.x`, `2001:db8:1::/48` - nie die volle IP."""
    try:
        address = ipaddress.ip_address(str(ip or "").strip())
    except ValueError:
        return ""
    if address.version == 6 and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    if address.version == 4:
        return re.sub(r"\.\d+$", ".x", str(address))
    return str(ipaddress.ip_network(f"{address}/48", strict=False))


def on_logged_in(sender, request, user, **kwargs) -> None:
    """Eine Anmeldung eines Zugangs dieses Moduls festhalten - nie ein Fehler, der die Anmeldung aufhält."""
    account = portal_account(user)
    if account is None or account.module != MODULE or request is None:
        return
    try:
        key = request.session.session_key
        PortalLogin.objects.create(account=account, at=timezone.now(),
                                   device=device_of(request.META.get("HTTP_USER_AGENT", "")),
                                   origin=short_origin(client_ip(request)), session_hash=session_hash(key))
        prune(account)
    except Exception:  # noqa: BLE001
        import logging

        logging.getLogger(__name__).exception("Anmeldung nicht festgehalten")


def prune(account) -> None:
    """Nur die letzten `KEEP`, keine älter als `KEEP_DAYS` Tage."""
    rows = PortalLogin.objects.filter(account=account)
    rows.filter(at__lt=timezone.now() - timedelta(days=PortalLogin.KEEP_DAYS)).delete()
    old = list(rows.order_by("-at").values_list("pk", flat=True)[PortalLogin.KEEP:])
    if old:
        PortalLogin.objects.filter(pk__in=old).delete()


def sessions_of(user) -> list:
    """Die offenen Sitzungen dieses Kontos (Djangos Tabelle, abgelaufene nicht)."""
    from django.contrib.sessions.models import Session

    found = []
    for session in Session.objects.filter(expire_date__gt=timezone.now()).iterator():
        try:
            if session.get_decoded().get("_auth_user_id") == str(user.pk):
                found.append(session)
        except Exception:  # noqa: BLE001 - eine kaputte Sitzung gehört niemandem
            continue
    return found


def end_sessions(user, *, keep: str | None = None, only_hash: str = "") -> int:
    """
    Sitzungen dieses Kontos beenden - alle, alle außer `keep` (Schlüssel der eigenen) oder nur die mit
    diesem Hash. Gibt die Zahl zurück.
    """
    count = 0
    for session in sessions_of(user):
        if keep and session.session_key == keep:
            continue
        if only_hash and session_hash(session.session_key) != only_hash:
            continue
        session.delete()
        count += 1
    return count


def logins_out(request, account) -> list[dict]:
    """Die Liste für die Seite - die eigene Sitzung (`current`) und welche noch offen sind (`active`)."""
    prune(account)
    current = session_hash(request.session.session_key)
    active = {session_hash(s.session_key) for s in sessions_of(request.user)}
    rows = PortalLogin.objects.filter(account=account).order_by("-at")[:PortalLogin.KEEP]
    return [{"id": row.pk, "at": row.at.isoformat(), "device": row.device, "origin": row.origin,
             "current": bool(row.session_hash) and row.session_hash == current,
             "active": bool(row.session_hash) and row.session_hash in active} for row in rows]
