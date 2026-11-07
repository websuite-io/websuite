"""
Cockpit - `/api/libreworkspace/cockpit`, nur Administratoren, nur mit Sitzung.

| Endpunkt | wer |
|---|---|
| `GET ""` - Adresse und Zustand (Cockpit, PCP) von der Erweiterung auf dem Server | Administratoren |
| `PUT ""` - Adresse speichern (`https://`, leer loescht) | Administratoren, frisch angemeldet |

Zugangsdaten zu Cockpit gibt es hier nicht - angemeldet wird in Cockpit selbst.
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr
from modules.libreworkspace.public import ExtensionUnavailable, extension_get

from . import cockpit

router = Router(auth=django_auth)


def _staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das darf nur ein Administrator."))


def _state() -> tuple[dict | None, str]:
    """(Zustand, warum keiner) - ohne Interna."""
    try:
        return extension_get("health/cockpit/"), ""
    except ExtensionUnavailable as exc:
        return None, str(exc)


@router.get("")
def overview(request):
    _staff(request)
    state, why = _state()
    return {**cockpit.read_settings(), "state": state, "state_error": why}


@router.put("")
def save(request, body: dict = Body(...)):
    _staff(request)
    require_recent_login(request)
    try:
        saved = cockpit.write_settings(str(body.get("url") or ""))
    except cockpit.CockpitError as exc:
        raise HttpError(400, str(exc)) from exc
    state, why = _state()
    return {**saved, "state": state, "state_error": why}
