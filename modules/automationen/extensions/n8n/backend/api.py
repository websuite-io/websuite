"""
`/api/automationen/n8n` - welche Verbindung zu n8n gilt. Nur fuer Administratoren.

- `GET|PUT /settings` - die gewaehlte Verbindung.
- `GET /found` - n8n auf diesem Server: die Apps des Systems (`/api/apps`, etwa die von Libre
  Workspace), die n8n sind (`app_id` `n8n`, sonst „n8n“ im Namen oder in der Adresse). Ohne
  Libre Workspace oder ohne n8n dort: leer - dann verbindet man ein externes n8n von Hand.
- `POST /setup` `{url, email, password}` - ein eben installiertes n8n einrichten: Besitzer anlegen,
  API-Schluessel ausstellen, die Verbindung damit anlegen und waehlen. Nur fuer eine gefundene Adresse.
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.platform import connections
from core.backend.platform.apps_api import source_apps
from core.backend.platform.models import Connection

from .models import N8nSettings
from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das richtet nur ein Administrator ein."))


def settings_info(settings: N8nSettings) -> dict:
    connection = connections.get(settings.connection_id, "n8n")
    return {"connection_id": settings.connection_id, "url": connection.url if connection else "",
            "has_credential": bool(settings.credential_id)}


@router.get("/settings")
def get_settings(request):
    require_admin(request)
    return settings_info(N8nSettings.load())


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    require_admin(request)
    require_recent_login(request)
    settings = N8nSettings.load()
    connection_id = str(body.get("connection_id") or "")
    if connection_id and connections.get(connection_id, "n8n") is None:
        raise HttpError(400, tr("Diese Verbindung ist keine zu n8n."))
    choose(settings, connection_id)
    return settings_info(settings)


def choose(settings: N8nSettings, connection_id: str) -> None:
    if connection_id != settings.connection_id:
        # Ein anderes n8n kennt den Zugang zur WebSuite nicht - beim naechsten Einspielen neu anlegen.
        # Der Schluessel des alten gilt nicht weiter.
        from .provider import revoke_key

        revoke_key(settings.key_prefix)
        settings.credential_id, settings.key_prefix = "", ""
    settings.connection_id = connection_id
    settings.save()


def is_n8n(item: dict) -> bool:
    if item.get("app_id"):
        return item["app_id"] == "n8n"
    return "n8n" in f"{item.get('label', '')} {item.get('url', '')}".lower()


def found_apps(request) -> list[dict]:
    known = {c.url.rstrip("/") for c in Connection.objects.filter(kind="n8n")}
    return [
        {"label": item["label"], "url": item["url"].rstrip("/"), "origin": item["origin"], "state": item["state"],
         "connected": item["url"].rstrip("/") in known}
        for item in source_apps(request) if is_n8n(item)
    ]


@router.get("/found")
def found(request):
    require_admin(request)
    return {"apps": found_apps(request)}


@router.post("/setup")
def setup(request, body: dict = Body(...)):
    """Besitzer anlegen und verbinden - nur fuer ein n8n, das die Quellen kennen (kein SSRF)."""
    require_admin(request)
    require_recent_login(request)
    from modules.automationen.public import ProviderError

    from .client import setup_owner

    url = str(body.get("url") or "").rstrip("/")
    if url not in {app["url"] for app in found_apps(request) if not app["connected"]}:
        raise HttpError(404, tr("Diese Adresse ist kein n8n auf diesem Server."))
    email, password = str(body.get("email") or "").strip(), str(body.get("password") or "")
    if "@" not in email or len(password) < 8:
        raise HttpError(400, tr("E-Mail und ein Passwort mit mindestens 8 Zeichen angeben."))
    try:
        key = setup_owner(url, email, password)
    except ProviderError as error:
        raise HttpError(409, str(error)) from error
    connection = Connection.objects.create(kind="n8n", label="n8n", url=url, secret=key, created_by=request.user)
    settings = N8nSettings.load()
    choose(settings, str(connection.id))
    return settings_info(settings)
