"""
Noch einmal anmelden, bevor es heikel wird - etwa vor dem Öffnen einer Sicherung.

Eine Sitzung hält lange; an einem offenen Rechner eines Administrators sässe
sonst jeder mit dessen Rechten. Für heikle Endpunkte reicht darum nicht, dass
jemand angemeldet ist - die Anmeldung muss frisch sein (`require_recent_login`,
Vorgabe 15 Minuten). Frisch wird sie durch jede Anmeldung und durch
`POST /api/auth/reauth`:

- lokales Konto: das Passwort noch einmal,
- Konto aus Libre Workspace (OIDC, ohne eigenes Passwort): die Anmeldung dort
  noch einmal (`/api/auth/oidc/login?prompt=login&next=…`).

Was fehlt, meldet ein 403 mit `"code": "reauth_required"`; die Oberfläche zeigt
dann den Dialog (`core/frontend/auth/ReauthDialog.svelte`) und versucht es erneut.
"""

import time

from ninja.errors import HttpError

SESSION_KEY = "modulstack_auth_at"
DEFAULT_MINUTES = 15


class ReauthRequired(HttpError):
    def __init__(self):
        super().__init__(403, "Bitte noch einmal anmelden.")


class TwoFactorRequired(HttpError):
    """Frisch anmelden mit zweitem Faktor: das Passwort stimmt, es fehlt der Code (`"code": "two_factor_required"`)."""

    def __init__(self):
        from core.backend.i18n import tr

        super().__init__(403, tr("Bitte auch den Code aus der App eingeben."))


def mark_fresh(request) -> None:
    """Frisch angemeldet - nie ein Demo-Konto auf einer Demo-Instanz (`platform/demo.py`)."""
    from core.backend.platform.demo import demo_locked

    if demo_locked(getattr(request, "user", None)):
        request.session.pop(SESSION_KEY, None)
        return
    request.session[SESSION_KEY] = time.time()


def fresh_until(request, minutes: int = DEFAULT_MINUTES) -> float:
    return float(request.session.get(SESSION_KEY, 0) or 0) + minutes * 60


def is_fresh(request, minutes: int = DEFAULT_MINUTES) -> bool:
    return time.time() < fresh_until(request, minutes)


#: Erlaubte Abweichung der Uhren zwischen Anmeldedienst und Server.
CLOCK_SKEW = 60


def recent_auth_time(value, *, seconds: int = DEFAULT_MINUTES * 60, now: float | None = None) -> bool:
    """
    Ist `auth_time` aus einem ID-Token ein Nachweis, dass der Mensch sich gerade angemeldet hat?

    Nur eine Zahl, nicht aelter als `seconds`, nicht in der Zukunft (bis auf `CLOCK_SKEW`). Ohne
    `auth_time` gibt es keinen Nachweis - eine stille Anmeldung beim Anmeldedienst (SSO) ist keine
    erneute Anmeldung (Sicherheits-Review w3 vom 21.10.2026, F4).
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    now = time.time() if now is None else now
    return now - seconds <= float(value) <= now + CLOCK_SKEW


def require_recent_login(request, minutes: int = DEFAULT_MINUTES) -> None:
    """
    Heikles nur frisch angemeldet. Ein Demo-Konto auf einer Demo-Instanz kommt nie hierher durch
    (`DemoLocked`, 403 ohne Rueckfrage) - die Liste der heiklen Wege ist genau diese Pruefung.
    """
    from core.backend.platform.demo import DemoLocked, demo_locked

    if demo_locked(getattr(request, "user", None)):
        raise DemoLocked()
    if not is_fresh(request, minutes):
        raise ReauthRequired()


def method(user) -> str:
    """Wie dieses Konto sich noch einmal anmeldet: `password`, `oidc` - oder `link` (Portal-Konto ohne Passwort)."""
    if user.has_usable_password():
        return "password"
    from core.backend.platform.portal import is_portal

    return "link" if is_portal(user) else "oidc"
