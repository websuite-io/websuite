"""
`/api/zugaenge/vaultwarden` - welche Verbindung zu Vaultwarden gilt.

- `GET /settings` - Adresse der gewaehlten Verbindung, fuer „Neues Send“; fuer jeden, der das
  Modul sieht (Freigabe je Modul, Vorgabe nur Administratoren). Die Adresse ist kein Geheimnis.
- `PUT /settings` - Verbindung waehlen: Administrator, frisch angemeldet.
- `GET /found` - Vaultwarden auf diesem Server (Apps von Libre Workspace), nur Administratoren.
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.platform import connections
from core.backend.platform.apps_api import source_apps
from core.backend.platform.models import Connection

from .models import VaultwardenSettings
from core.backend.i18n import tr

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das richtet nur ein Administrator ein."))


def settings_info(settings: VaultwardenSettings) -> dict:
    connection = connections.get(settings.connection_id, "vaultwarden")
    return {"connection_id": settings.connection_id if connection else "",
            "url": (connection.url or "").rstrip("/") if connection else ""}


@router.get("/settings")
def get_settings(request):
    return settings_info(VaultwardenSettings.load())


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    require_admin(request)
    require_recent_login(request)
    connection_id = str(body.get("connection_id") or "")
    if connection_id and connections.get(connection_id, "vaultwarden") is None:
        raise HttpError(400, tr("Diese Verbindung ist keine zu Vaultwarden."))
    settings = VaultwardenSettings.load()
    settings.connection_id = connection_id
    settings.save()
    return settings_info(settings)


def is_vaultwarden(item: dict) -> bool:
    if item.get("app_id"):
        return item["app_id"] in ("vaultwarden", "bitwarden")
    text = f"{item.get('label', '')} {item.get('url', '')}".lower()
    return "vaultwarden" in text or "bitwarden" in text


@router.get("/found")
def found(request):
    require_admin(request)
    known = {c.url.rstrip("/") for c in Connection.objects.filter(kind="vaultwarden")}
    return {"apps": [
        {"label": item["label"], "url": item["url"].rstrip("/"), "connected": item["url"].rstrip("/") in known}
        for item in source_apps(request) if is_vaultwarden(item)
    ]}
