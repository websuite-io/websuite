"""
Wazuh - `/api/libreworkspace/wazuh`, nur Administratoren, nur mit Sitzung.

| Endpunkt | wer |
|---|---|
| `GET ""` - Einstellung: Verbindungen, Agent, Stufen | Administratoren |
| `PUT ""` - Einstellung speichern | Administratoren, frisch angemeldet |
| `GET /overview` - Agent, Dateiintegritaet, Alarme fuer die Seite Gesundheit | Administratoren |

Zugangsdaten stehen nur in den Verbindungen des Core (Einstellungen → Verbindungen, frisch
angemeldet, das Geheimnis kommt nie zurueck). Nach Wazuh geht nur Lesendes.
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr

from . import wazuh

router = Router(auth=django_auth)


def _staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das darf nur ein Administrator."))


@router.get("")
def settings_view(request):
    _staff(request)
    return wazuh.read_settings()


@router.put("")
def save(request, body: dict = Body(...)):
    _staff(request)
    require_recent_login(request)
    try:
        values = wazuh.clean_settings(body)
    except ValueError as exc:
        raise HttpError(400, str(exc)) from exc
    return wazuh.write_settings(values)


@router.get("/overview")
def overview(request):
    _staff(request)
    return wazuh.overview()
