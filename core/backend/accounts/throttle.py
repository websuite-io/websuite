"""
Eine Bremse gegen Passwort-Raten (Sicherheits-Review 21.10.2026).

Gezaehlt wird je **Benutzername und Adresse** (5 Fehlversuche in 15 Minuten, dann 15 Minuten
gesperrt) und je **Adresse** (30). Nicht je Benutzername allein: sonst koennte jeder das Konto
des Admins von aussen sperren. Eingehaengt ueber Django selbst, damit es ueberall gilt, wo ein
Passwort geprueft wird - `/api/auth/login`, `/admin`, die Freigabe fuer claude.ai:

- `ThrottleBackend` steht vor dem eigentlichen Backend und lehnt gesperrte Versuche ab
  (`PermissionDenied` beendet `authenticate`).
- Das Signal `user_login_failed` zaehlt, `user_logged_in` setzt den Zaehler des Kontos zurueck.

Erneute Anmeldung und Passwortwechsel pruefen das Passwort direkt (`check_password`) und rufen
`blocked`/`failed` selbst.
"""

from __future__ import annotations

import ipaddress
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import timedelta

from django.contrib.auth.backends import BaseBackend
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.utils import timezone

USER_LIMIT = 5
IP_LIMIT = 30
WINDOW = timedelta(minutes=15)
BLOCK = timedelta(minutes=15)
MESSAGE = "Zu viele Fehlversuche. Bitte in 15 Minuten noch einmal."


def message() -> str:
    """`MESSAGE` in der Sprache der Anfrage."""
    from core.backend.i18n import tr

    return tr("Zu viele Fehlversuche. Bitte in 15 Minuten noch einmal.")


def client_ip(request) -> str:
    """Die Adresse des Browsers. Hinter Caddy (Verbindung von dieser Maschine) der letzte Eintrag in
    X-Forwarded-For - den setzt Caddy selbst; was der Browser mitschickt, steht davor."""
    if request is None:
        return ""
    remote = request.META.get("REMOTE_ADDR", "")
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    try:
        local = ipaddress.ip_address(remote).is_loopback
    except ValueError:
        local = False
    if local and forwarded:
        return forwarded.split(",")[-1].strip()[:64]
    return remote[:64]


def ip_key(request) -> str:
    """
    Die Adresse fuer die Schluessel der Bremsen: IPv4 wie sie ist, IPv6 als /64-Praefix - ein
    Anschluss bekommt meist ein ganzes /64 und koennte sonst je Versuch eine neue Adresse nehmen.
    """
    ip = client_ip(request)
    try:
        address = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if address.version == 6 and address.ipv4_mapped is None:
        return str(ipaddress.ip_network(f"{address}/64", strict=False))
    if address.version == 6:
        return str(address.ipv4_mapped)
    return ip


def _keys(request, username: str) -> list[tuple[str, int]]:
    ip = ip_key(request)
    return [(f"u:{(username or '').strip().lower()[:100]}|{ip}", USER_LIMIT), (f"ip:{ip}", IP_LIMIT)]


def blocked(request, username: str = "") -> bool:
    from core.backend.platform.models import LoginThrottle

    now = timezone.now()
    keys = [key for key, _ in _keys(request, username)]
    return LoginThrottle.objects.filter(key__in=keys, blocked_until__gt=now).exists()


def failed(request, username: str = "") -> None:
    from core.backend.platform.models import LoginThrottle

    now = timezone.now()
    for key, limit in _keys(request, username):
        with transaction.atomic():
            try:
                entry, _ = LoginThrottle.objects.select_for_update().get_or_create(
                    key=key, defaults={"window_start": now})
            except IntegrityError:
                entry = LoginThrottle.objects.select_for_update().get(key=key)
            if entry.blocked_until and entry.blocked_until > now:
                continue  # gesperrt zaehlt nicht weiter - sonst verlaengerte jeder Versuch die Sperre
            if now - entry.window_start > WINDOW:
                entry.failures, entry.window_start = 0, now
            entry.failures += 1
            if entry.failures >= limit:
                entry.blocked_until, entry.failures, entry.window_start = now + BLOCK, 0, now
            entry.save()


#: Im Uebungsmodus (`platform/practice.py`) rollt die Anfrage alles zurueck - auch diese Zaehler. Was hier gezaehlt
#: wurde, zaehlt die Middleware danach noch einmal, ausserhalb der verworfenen Transaktion (`replay_counted`).
_counted: ContextVar[list | None] = ContextVar("throttle_counted", default=None)


@contextmanager
def counted_after_rollback():
    """Fuer die Dauer des Blocks merken, was `too_often` zaehlt - danach mit `replay` wirklich zaehlen."""
    token = _counted.set([])
    try:
        yield _counted.get()
    finally:
        _counted.reset(token)


def replay(counted: list) -> None:
    for key, limit, window in counted:
        too_often(key, limit, window)


def too_often(key: str, limit: int, window: timedelta) -> bool:
    """
    Die Bremse fuer haeufige Vorgaenge, die kein Raten sind (Abrufe, neue Zugaenge): zaehlt einen
    Vorgang unter `key` und sagt, ob es mehr als `limit` im Fenster `window` waren.

    Gezaehlt wird ueber die Zeit, in derselben Tabelle wie die Fehlversuche (Schluessel mit `rate:`
    vorn) - nicht im Cache, der je Prozess lebt, und nicht an vorhandenen Zeilen: Loeschen setzt
    nichts zurueck, erst das Ende des Fensters.
    """
    from core.backend.platform.models import LoginThrottle

    pending = _counted.get()
    if pending is not None:
        pending.append((key, limit, window))
    now = timezone.now()
    key = f"rate:{key}"[:200]
    with transaction.atomic():
        try:
            entry, _ = LoginThrottle.objects.select_for_update().get_or_create(key=key, defaults={"window_start": now})
        except IntegrityError:
            entry = LoginThrottle.objects.select_for_update().get(key=key)
        if now - entry.window_start > window:
            entry.failures, entry.window_start = 0, now
        entry.failures += 1
        entry.save()
        return entry.failures > limit


def succeeded(request, username: str = "") -> None:
    from core.backend.platform.models import LoginThrottle

    LoginThrottle.objects.filter(key=_keys(request, username)[0][0]).delete()


class ThrottleBackend(BaseBackend):
    """Vor dem eigentlichen Backend: ein gesperrter Versuch kommt gar nicht erst zur Passwortpruefung."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if request is not None and blocked(request, username or ""):
            raise PermissionDenied(message())
        return None


def on_login_failed(sender, credentials, request=None, **kwargs):
    if request is not None:
        failed(request, (credentials or {}).get("username", ""))


def on_logged_in(sender, request, user, **kwargs):
    if request is not None:
        succeeded(request, user.get_username())
        # Angemeldet (Passwort, Anmeldelink, Code): die Code-Anmeldung des Kontos geht wieder.
        from core.backend.accounts.portal_login import unlock

        unlock(user)
        # Eine Anmeldung mit Passwort ist frisch (`reauth.py`) - auch ueber /admin oder die Freigabe
        # fuer claude.ai. Eine Anmeldung ueber den Anmeldedienst entscheidet `oidc.py` selbst (nur mit
        # geprueftem `auth_time`) und markiert sich mit `modulstack_sso` (F4).
        from core.backend.accounts.reauth import mark_fresh

        if hasattr(request, "session") and not getattr(request, "modulstack_sso", False):
            mark_fresh(request)
