"""
`/api/automationen/activepieces` - welche Verbindung zu Activepieces gilt. Nur fuer Administratoren.

- `GET|PUT /settings` - die gewaehlte Verbindung.
- `GET /found` - Activepieces auf diesem Server: die Apps des Systems (`/api/apps`, etwa von Libre
  Workspace), die Activepieces sind (`app_id` `activepieces`, sonst der Name in Name oder Adresse).
- `POST /setup` `{url, email, password}` - ein eben installiertes Activepieces einrichten: das erste
  Konto anlegen, die Verbindung damit anlegen und waehlen. Nur fuer eine gefundene Adresse.
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.platform import connections
from core.backend.platform.apps_api import source_apps
from core.backend.platform.models import Connection
from modules.automationen.public import ProviderError

from .models import ActivepiecesSettings
from core.backend.i18n import tr

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das richtet nur ein Administrator ein."))


def settings_info(settings: ActivepiecesSettings) -> dict:
    connection = connections.get(settings.connection_id, "activepieces")
    return {"connection_id": settings.connection_id, "url": connection.url if connection else "",
            "has_credential": bool(settings.key_prefix)}


@router.get("/settings")
def get_settings(request):
    require_admin(request)
    return settings_info(ActivepiecesSettings.load())


def choose(settings: ActivepiecesSettings, connection_id: str) -> None:
    if connection_id != settings.connection_id:
        # Ein anderes Activepieces kennt den Zugang zur WebSuite nicht - beim naechsten Einspielen
        # neu anlegen. Der Schluessel des alten gilt nicht weiter.
        from .provider import revoke_key

        revoke_key(settings.key_prefix)
        settings.key_prefix = ""
    settings.connection_id = connection_id
    settings.save()


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    require_admin(request)
    require_recent_login(request)
    settings = ActivepiecesSettings.load()
    connection_id = str(body.get("connection_id") or "")
    if connection_id and connections.get(connection_id, "activepieces") is None:
        raise HttpError(400, tr("Diese Verbindung ist keine zu Activepieces."))
    choose(settings, connection_id)
    return settings_info(settings)


def is_activepieces(item: dict) -> bool:
    if item.get("app_id"):
        return item["app_id"] == "activepieces"
    return "activepieces" in f"{item.get('label', '')} {item.get('url', '')}".lower()


def found_apps(request) -> list[dict]:
    known = {c.url.rstrip("/") for c in Connection.objects.filter(kind="activepieces")}
    return [
        {"label": item["label"], "url": item["url"].rstrip("/"), "origin": item["origin"], "state": item["state"],
         "connected": item["url"].rstrip("/") in known}
        for item in source_apps(request) if is_activepieces(item)
    ]


@router.get("/found")
def found(request):
    require_admin(request)
    return {"apps": found_apps(request)}


@router.post("/setup")
def setup(request, body: dict = Body(...)):
    """Erstes Konto anlegen und verbinden - nur fuer ein Activepieces, das die Quellen kennen (kein SSRF)."""
    require_admin(request)
    require_recent_login(request)
    from .client import sign_up

    url = str(body.get("url") or "").rstrip("/")
    if url not in {app["url"] for app in found_apps(request) if not app["connected"]}:
        raise HttpError(404, tr("Diese Adresse ist kein Activepieces auf diesem Server."))
    email, password = str(body.get("email") or "").strip(), str(body.get("password") or "")
    if "@" not in email or len(password) < 8:
        raise HttpError(400, tr("E-Mail und ein Passwort mit mindestens 8 Zeichen angeben."))
    try:
        sign_up(url, email, password)
    except ProviderError as error:
        raise HttpError(409, str(error)) from error
    connection = Connection.objects.create(kind="activepieces", label="Activepieces", url=url, secret=password,
                                           options={"username": email}, created_by=request.user)
    settings = ActivepiecesSettings.load()
    choose(settings, str(connection.id))
    return settings_info(settings)
