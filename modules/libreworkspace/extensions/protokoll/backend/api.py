"""
Das Protokoll des Servers - `/api/libreworkspace/protokoll`, nur Administratoren, nur mit Sitzung,
**immer frisch angemeldet** (Befehlszeilen und Ausgaben koennen trotz Schwaerzen Heikles zeigen).

| Endpunkt | Inhalt |
|---|---|
| `GET /status` | auditd an, Regeln gesperrt, sudo-I/O, Aufbewahrung |
| `GET /logins?range=&user=` | Anmeldungen ueber SSH und Cockpit |
| `GET /commands?range=&user=&kind=` | Befehle (angemeldete Benutzer, Dienste, Container) |
| `GET /sessions?user=` | aufgezeichnete sudo-Sitzungen |
| `GET /sessions/{id}` | eine Sitzung als Text, gekuerzt |
| `GET /weitergabe` | Weitergabe an einen anderen Server: Ziel, Warteschlange, ob sie haengt (Stufe 4) - **ohne** frische Anmeldung, es ist kein Inhalt des Protokolls |
| `PUT /weitergabe` | Schwelle fuer den Alarm (Minuten) - frisch angemeldet |

Eingerichtet wird die Weitergabe nur auf dem Server (`websuite-host protokoll --weiterleiten`), nie hier.
Nur lesend; was die Erweiterung auf dem Server liefert, ist dort schon geschwaerzt.
"""

import re

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr
from modules.libreworkspace.public import ExtensionUnavailable, extension_get

from . import weitergabe

router = Router(auth=django_auth)

RANGES = ("today", "yesterday", "week", "month")
KINDS = ("user", "service", "container")
USER = re.compile(r"^[A-Za-z0-9._@-]{1,64}$")
#: Kennung einer sudo-Sitzung: `000001` oder `00/00/01`.
TSID = re.compile(r"^[A-Za-z0-9]{1,16}(?:/[A-Za-z0-9]{1,16}){0,3}$")


def _staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das darf nur ein Administrator."))


def _guard(request) -> None:
    _staff(request)
    require_recent_login(request)


def _get(path: str, **params) -> dict:
    try:
        return extension_get(path, **{k: v for k, v in params.items() if v})
    except ExtensionUnavailable as exc:
        raise HttpError(exc.status, str(exc)) from exc


def _range(value: str) -> str:
    return value if value in RANGES else "today"


def _user(value: str) -> str:
    return value if USER.match(value or "") else ""


@router.get("/status")
def status(request):
    _guard(request)
    return _get("protocol/status/")


@router.get("/logins")
def logins(request, range: str = "today", user: str = ""):  # noqa: A002 - Name in der Adresse
    _guard(request)
    return _get("protocol/logins/", range=_range(range), user=_user(user))


@router.get("/commands")
def commands(request, range: str = "today", user: str = "", kind: str = ""):  # noqa: A002
    _guard(request)
    return _get("protocol/commands/", range=_range(range), user=_user(user), kind=kind if kind in KINDS else "")


@router.get("/sessions")
def sessions(request, user: str = ""):
    _guard(request)
    return _get("protocol/sessions/", user=_user(user))


@router.get("/sessions/{path:tsid}")
def session(request, tsid: str):
    _guard(request)
    if not TSID.match(tsid) or ".." in tsid:
        raise HttpError(404, tr("Unbekannte Sitzung."))
    return _get(f"protocol/sessions/{tsid}/")


@router.get("/weitergabe")
def forwarding(request):
    """Zustand der Weitergabe fuer die Seite Gesundheit - Zahlen, kein Inhalt des Protokolls."""
    _staff(request)
    return weitergabe.fetch()


@router.put("/weitergabe")
def forwarding_settings(request, body: dict = Body(...)):
    _guard(request)
    minutes = body.get("stuck_minutes")
    try:
        return weitergabe.write_settings(minutes)
    except ValueError as exc:
        raise HttpError(400, tr("Erlaubt sind {low} bis {high} Minuten.", low=weitergabe.MIN_MINUTES,
                                high=weitergabe.MAX_MINUTES)) from exc
