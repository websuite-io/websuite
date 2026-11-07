"""
Was die App „Server“ und ihre Widgets lesen - weitergereicht von der Erweiterung.

Die Erweiterung handelt als Administrator von Libre Workspace (siehe
`server/websuite/api/modulstack_key.py`). Wer hier was sieht, entscheidet
deshalb dieses Modul:

| Endpunkt | wer |
|---|---|
| `GET /status` - CPU, RAM, Platten | alle Angemeldeten |
| `GET /apps` - installierte Apps und Katalog | alle; `can_manage` nur fuer Administratoren |
| `GET /apps/health` - Zustand je App | alle |
| `GET /cards` - die Kacheln des Portals | alle, gefiltert nach ihren Gruppen |
| `GET /tasks` - die Warteschlange | nur Administratoren |
| `GET`/`PUT /connection`, `POST /connection/test` - wo Libre Workspace ist | nur Administratoren |
| `* /v2/<pfad>` - Durchgang fuer die uebernommenen Seiten aus WebSuite | siehe `allowed()` |

Der Durchgang `/v2/` reicht Anfragen unveraendert an die Erweiterung weiter,
damit Client und Komponenten aus dem WebSuite-Frontend unveraendert bleiben
koennen. Er ist eine Freigabeliste: was nicht darin steht, geht nicht durch.
"""

import re

from django.conf import settings
from django.http import HttpResponse
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from . import client
from .connection import read_connection, write_connection
from core.backend.accounts.reauth import require_recent_login
from urllib.parse import urlparse
from core.backend.i18n import tr

router = Router(auth=django_auth)


def _get(path: str, **params) -> dict:
    try:
        return client.get(path, **params)
    except client.ExtensionError as exc:
        raise HttpError(exc.status, str(exc)) from exc


def _require_staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das sieht nur ein Administrator."))


@router.get("/info")
def info(request):
    """Ob die Verbindung eingerichtet ist - die Oberflaeche erklaert es sonst."""
    return {
        "configured": client.configured(),
        "is_staff": request.user.is_staff,
        "portal_url": client.portal_url() if request.user.is_staff else "",
    }


@router.get("/connection")
def connection(request):
    """Adresse und Portal; vom Schluessel nur, ob einer da ist."""
    _require_staff(request)
    return {
        "url": client.base_url(),
        "portal_url": client.portal_url(),
        "has_key": client.configured(),
        "default_url": client.DEFAULT_URL,
    }


@router.put("/connection")
def save_connection(request, body: dict = Body(...)):
    """
    Speichern. Ein leerer oder fehlender Schluessel behaelt den bisherigen -
    der Browser kennt ihn nicht und kann ihn deshalb nicht mitschicken.
    """
    _require_staff(request)
    require_recent_login(request)
    current = read_connection(settings.DATA_DIR)
    values = {
        "url": str(body.get("url") or "").strip(),
        "portal_url": str(body.get("portal_url") or "").strip(),
        "key": str(body.get("key") or "").strip() or current.get("key", ""),
    }
    for name in ("url", "portal_url"):
        if values[name] and not values[name].startswith(("http://", "https://")):
            raise HttpError(400, tr("Die Adresse beginnt mit http:// oder https://."))
    # Der Schluessel geht als Bearer mit - ueber http nur zu dieser Maschine (Review 21.10.2026).
    if values["url"].startswith("http://") and urlparse(values["url"]).hostname not in ("localhost", "127.0.0.1", "::1"):
        raise HttpError(400, tr("Die Erweiterung über http:// nur auf diesem Rechner (127.0.0.1) – sonst https://."))
    # Eine neue Adresse bekommt den alten Schluessel nicht: sonst ginge er an ein beliebiges Ziel.
    if values["url"] != current.get("url", "") and not str(body.get("key") or "").strip():
        values["key"] = ""
    write_connection(settings.DATA_DIR, values)
    return connection(request)


@router.post("/connection/test")
def test_connection(request):
    """Fragt die Erweiterung mit dem, was gespeichert ist - und sagt, was nicht stimmt."""
    _require_staff(request)
    try:
        client.get("status/")
    except client.ExtensionError as exc:
        return {"ok": False, "detail": str(exc)}
    return {"ok": True, "detail": ""}


@router.get("/status")
def status(request):
    return _get("status/")


@router.get("/apps")
def apps(request, load_catalog: bool = False):
    data = _get("apps/", **({"load_catalog": "1"} if load_catalog else {}))
    # Die Erweiterung sagt immer ja - sie handelt als Administrator.
    data["can_manage"] = bool(request.user.is_staff)
    return data


@router.get("/apps/health")
def apps_health(request):
    return _get("apps/health/")


def visible_cards(cards: list[dict], user) -> list[dict]:
    """Wie das Portal: eine Kachel mit Gruppen sieht nur, wer in einer davon ist."""
    if user.is_staff:
        return cards
    own = set(user.groups.values_list("name", flat=True))
    out = []
    for card in cards:
        wanted = {g.strip() for g in (card.get("groups") or "").split(",") if g.strip()}
        if not wanted or wanted & own:
            out.append(card)
    return out


def server_apps(request) -> list[dict]:
    """Die Kacheln des Portals als Apps des Systems (`register_app_source`, `/api/apps`)."""
    if not client.configured():
        return []
    data = client.get("dashboard/cards/")
    active = [c for c in data.get("cards", []) if c.get("is_active", True)]
    try:
        health = client.get("apps/health/").get("apps", {})
    except client.ExtensionError:  # ohne Zustand gibt es die Kacheln trotzdem
        health = {}
    return [
        {
            "id": card.get("id"),
            "label": card.get("title") or "",
            "url": card.get("link") or "",
            "description": card.get("description") or "",
            "icon": "Globe",
            "image": f"/api/libreworkspace-icons/{card['app_id']}" if card.get("app_id") else "",
            "in_window": not card.get("disable_iframe"),
            "state": (health.get(card.get("app_id") or "") or {}).get("health", ""),
            "app_id": card.get("app_id") or "",
        }
        for card in visible_cards(active, request.user)
    ]


@router.get("/cards")
def cards(request):
    data = _get("dashboard/cards/")
    active = [c for c in data.get("cards", []) if c.get("is_active", True)]
    return {"cards": visible_cards(active, request.user)}


@router.get("/tasks")
def tasks(request):
    _require_staff(request)
    return _get("tasks/")


# --- Durchgang fuer die Seiten aus WebSuite --------------------------------------

#: Lesen ohne Administrator - seit der Server nur fuer Administratoren ist (`"access": "admin"`), gilt
#: es nur noch fuer Konten, denen ein Administrator das Modul freigegeben hat.
READ_FOR_ALL = re.compile(r"^(status|apps|apps/health|footer|apps/[a-z0-9][a-z0-9_-]*/icon)/$")
APP_ID = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
#: Nie - die Erweiterung bietet es ohnehin nicht an, hier ist es zweimal zu.
NEVER = re.compile(r"^(auth|setup|branding)(/|$)")
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


def allowed(user, method: str, path: str) -> bool:
    """
    Wer darf durch: Lesen von Status, Apps, Zustand, Footer und Symbolen jeder, der
    angemeldet ist; alles andere - jede Aenderung, Aufgaben, Kacheln, Dateien -
    nur Administratoren. Die Erweiterung handelt als Administrator von Libre
    Workspace, darum steht die Pruefung hier.
    """
    if NEVER.match(path) or ".." in path:
        return False
    if user.is_staff:
        return True
    return method == "GET" and bool(READ_FOR_ALL.match(path))


@router.api_operation(list(METHODS), "/v2/{path:path}")
def passthrough(request, path: str):
    if not allowed(request.user, request.method, path):
        raise HttpError(403, tr("Das darf nur ein Administrator."))
    # Aendern heisst hier: als root auf dem Server - nur mit frischer Anmeldung (Review 21.10.2026).
    if request.method != "GET":
        require_recent_login(request)
    content_type = request.META.get("CONTENT_TYPE", "")
    kwargs: dict = {"query": request.META.get("QUERY_STRING", "")}
    if request.method == "GET":
        pass
    elif content_type.startswith("multipart/form-data"):
        # Die CSRF-Pruefung hat `request.POST` schon gelesen - der rohe Inhalt ist
        # weg. Also neu zusammensetzen: Felder und Dateien.
        kwargs["data"] = {k: request.POST.getlist(k) for k in request.POST}
        kwargs["files"] = [(name, (f.name, f.read(), f.content_type)) for name, f in request.FILES.items()]
    else:
        kwargs["body"] = request.body
        kwargs["content_type"] = content_type
    try:
        response = client.forward(request.method, path, **kwargs)
    except client.ExtensionError as exc:
        raise HttpError(exc.status, str(exc)) from exc
    return HttpResponse(response.content, status=response.status_code,
                        content_type=response.headers.get("content-type", "application/json"))


# --- Symbole der App-Kacheln, fuer jedes Konto ---------------------------------

#: Eigener Router mit `everyone=True` (`apps.py`): die Kacheln von Nextcloud & Co. sieht jeder
#: (`/api/apps`, nach den Gruppen von Libre Workspace) - ihre Symbole also auch, obwohl das Modul
#: Server sonst nur fuer Administratoren ist.
icons_router = Router(auth=django_auth)


@icons_router.get("/{app_id}")
def app_icon(request, app_id: str):
    if not APP_ID.match(app_id):
        raise HttpError(404, tr("Unbekannte App."))
    try:
        response = client.forward("GET", f"apps/{app_id}/icon/", query="")
    except client.ExtensionError as exc:
        raise HttpError(exc.status, str(exc)) from exc
    result = HttpResponse(response.content, status=response.status_code,
                          content_type=response.headers.get("content-type", "image/png"))
    result["Cache-Control"] = "private, max-age=3600"
    return result
