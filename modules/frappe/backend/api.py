"""
`/api/frappe` - die Einstellungsseite des Moduls (nur Administratoren, nur mit Sitzung).

- `GET /status`: Verbindung, Stand der Instanz (Benutzer, Frappe-Version, Apps mit Version) und
  welche Erweiterung welche App braucht - mit „da“ oder „fehlt“.
- `PUT /settings`: die Verbindung waehlen (`connection_id`, leer: keine).

Nachinstallieren geht hier nicht - die WebSuite fuehrt auf dem Server keine Befehle aus. Die Seite
sagt nur, wie es geht (`bench install-app`, bei `modulstack-frappe` `INSTALL_APPS`).
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr
from core.backend.platform import connections

from .instance import status
from .models import FrappeSettings

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Frappe richtet nur ein Administrator ein."))


@router.get("/status")
def get_status(request):
    require_admin(request)
    return status()


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    require_admin(request)
    connection_id = str(body.get("connection_id") or "").strip()
    if connection_id and connections.get(connection_id, "frappe") is None:
        raise HttpError(400, tr("Diese Verbindung gibt es nicht."))
    settings = FrappeSettings.load()
    settings.connection_id = connection_id
    settings.save()
    return status()
