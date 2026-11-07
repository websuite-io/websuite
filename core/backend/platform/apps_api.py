"""
`/api/apps` - die Apps des Systems: eigene Programme neben modulstack.app (Nextcloud, Bitwarden …),
als Kacheln wie die Module (docs/roadmap/v1-3/apps.md).

Verbindungen (ERPNext, Umami, NocoDB …) sind **keine** Apps - sie stehen hinter Modulen, die
nach ihrer Aufgabe heissen. Zwei Quellen, eine Liste:

- **eingetragen** - Links (`LinkedApp`), etwa Bitwarden. Kennung `link.<id>`. Fuer alle (nur
  Administratoren legen sie an) oder nur fuer das eigene Konto (jedes Konto). Beim Anlegen prueft
  der Server die Seite: darf sie in einem Fenster laufen, Titel, Favicon (`link_probe.py`,
  docs/roadmap/v1-3-1/links.md).
- **aus Modulen** - was eine `register_app_source` meldet, etwa die Server-Apps von
  Libre Workspace. Kennung `<quelle>.<id>`.

App-Vorlagen (`/api/apps/templates/<id>`): eine App, die ein Modul installieren lassen kann - nur
Administratoren, Installieren nur frisch angemeldet (`app_templates.py`).

Name und Symbol lassen sich wie bei den Modulen unter Einstellungen → Module und Apps aendern
(`looks_api.py`, ueber dieselbe Kennung); das legt die Oberflaeche darueber.
"""

import logging
import re
import secrets
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlparse

from django.conf import settings
from django.db.models import Q
from django.http import FileResponse, JsonResponse
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.registry import APP_SOURCES, AppInstallError
from core.backend.registry.state import is_enabled

from . import app_templates, link_probe
from .access import public_url
from .models import LinkedApp
from core.backend.i18n import tr

logger = logging.getLogger(__name__)

router = Router(auth=django_auth)

ICON = re.compile(r"^[A-Z][A-Za-z0-9]{1,40}$")
APP_ID = re.compile(r"[^a-z0-9_.-]")
#: Wie es der App geht - nur, wo eine Quelle es weiss (Libre Workspace); sonst leer.
STATES = ("running", "degraded", "stopped", "failed")


def app(*, id: str, label: str, url: str, origin: str, description: str = "",
        icon: str = "", image: str = "", in_window: bool = False, state: str = "", app_id: str = "") -> dict:
    return {"id": id, "label": label, "url": url, "origin": origin, "description": description,
            "icon": icon if ICON.match(icon or "") else "", "image": image, "in_window": bool(in_window),
            "state": state if state in STATES else "", "app_id": APP_ID.sub("", (app_id or "").lower())[:60]}


def visible_links(user):
    return LinkedApp.objects.filter(Q(owner__isnull=True) | Q(owner=user)) if user.is_authenticated \
        else LinkedApp.objects.none()


def may_change(user, link: LinkedApp) -> bool:
    return link.owner_id == user.pk if link.owner_id else bool(user.is_staff)


def linked_apps(request) -> list[dict]:
    out = []
    for a in visible_links(request.user):
        entry = app(id=f"link.{a.id.hex}", label=a.label, url=a.url, origin="link", description=a.description,
                    icon=a.icon, in_window=a.in_window,
                    image=f"/api/apps/links/{a.id.hex}/favicon?v={a.favicon}" if a.favicon else "")
        entry.update(shared=a.owner_id is None, can_edit=may_change(request.user, a), frameable=a.frameable,
                     frame_detail=a.frame_detail)
        out.append(entry)
    return out


def source_apps(request) -> list[dict]:
    found = []
    for source in list(APP_SOURCES.values()):
        if source.module != "core" and not is_enabled(source.module):
            continue
        try:
            items = list(source.list(request))
        except Exception:  # eine Quelle, die gerade nicht antwortet, haelt die anderen nicht auf
            logger.exception("App-Quelle %s", source.name)
            continue
        for item in items:
            if not item.get("url") or item.get("id") in (None, ""):
                continue
            # Nur Webadressen - eine `javascript:`-Adresse einer Kachel liefe im Fenster der App
            # (Sicherheits-Review 21.10.2026).
            if urlparse(str(item["url"]).strip()).scheme not in ("http", "https"):
                continue
            found.append(app(
                id=f"{source.name}.{item['id']}", label=str(item.get("label") or ""), url=str(item["url"]),
                origin=source.name, description=str(item.get("description") or ""),
                icon=str(item.get("icon") or ""), image=str(item.get("image") or ""),
                in_window=bool(item.get("in_window")), state=str(item.get("state") or ""),
                app_id=str(item.get("app_id") or ""),
            ))
    return found


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Links für alle legt nur ein Administrator an."))


def links_dir() -> Path:
    return Path(settings.DATA_DIR) / "links"


def drop_favicon(entry: LinkedApp) -> None:
    if entry.favicon:
        (links_dir() / entry.favicon).unlink(missing_ok=True)
        entry.favicon, entry.favicon_mime = "", ""


def check_link(entry: LinkedApp, request, *, explicit_window: bool) -> None:
    """Die Seite pruefen: Rahmen erlaubt? Favicon. Verbietet sie den Rahmen, ist das Fenster aus -
    ausser es wurde ausdruecklich eingeschaltet (beim Aendern)."""
    too_often(request)
    result = link_probe.probe_with_deadline(entry.url, public_url(request))
    entry.frameable, entry.frame_detail = result.frameable, result.detail[:200]
    if result.frameable is False and not explicit_window:
        entry.in_window = False
    if not entry.label and result.title:
        entry.label = result.title
    drop_favicon(entry)
    if result.icon:
        folder = links_dir()
        folder.mkdir(parents=True, exist_ok=True)
        name = f"{entry.id.hex}-{secrets.token_hex(4)}.{result.icon_ext}"
        (folder / name).write_bytes(result.icon)
        entry.favicon, entry.favicon_mime = name, result.icon_mime


#: Pruefungen je Konto und Stunde (Dialog und Speichern zusammen) - jede ruft eine fremde Adresse ab.
PROBE_LIMIT = 60


def too_often(request) -> None:
    from core.backend.accounts import throttle

    if throttle.too_often(f"links-probe:{request.user.pk}", PROBE_LIMIT, timedelta(hours=1)):
        raise HttpError(429, tr("Zu viele Prüfungen in kurzer Zeit - bitte später noch einmal."))


def checked_url(value) -> str:
    url = str(value or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HttpError(400, tr("Die Adresse muss mit https:// oder http:// beginnen."))
    return url[:300]


def apply(entry: LinkedApp, body: dict) -> None:
    if "label" in body:
        entry.label = str(body.get("label") or "").strip()[:60]
    if "url" in body:
        entry.url = checked_url(body.get("url"))
    if "description" in body:
        entry.description = str(body.get("description") or "").strip()[:200]
    if "icon" in body:
        icon = str(body.get("icon") or "").strip()
        if icon and not ICON.match(icon):
            raise HttpError(400, tr("Unbekanntes Symbol."))
        entry.icon = icon
    if "in_window" in body:
        entry.in_window = bool(body.get("in_window"))
    if not entry.url:
        raise HttpError(400, tr("Die Adresse fehlt."))
    if entry.pk and not entry._state.adding and not entry.label:
        raise HttpError(400, tr("Der Name fehlt."))


def find(request, link_id: str) -> LinkedApp:
    """Ein Link, den dieses Konto sieht - fremde eigene Links gibt es fuer es nicht."""
    try:
        return visible_links(request.user).get(pk=link_id)
    except (LinkedApp.DoesNotExist, ValueError, Exception):
        raise HttpError(404, tr("Diesen Link gibt es nicht."))


def find_changeable(request, link_id: str) -> LinkedApp:
    entry = find(request, link_id)
    if not may_change(request.user, entry):
        raise HttpError(403, tr("Diesen Link ändert nur ein Administrator."))
    return entry


@router.get("")
def list_apps(request):
    return {"apps": linked_apps(request) + source_apps(request)}


@router.post("/links/check")
def check(request, body: dict = Body(...)):
    """Fuer den Dialog: darf die Seite ins Fenster, wie heisst sie - ohne zu speichern."""
    url = checked_url(body.get("url"))
    too_often(request)
    result = link_probe.probe_with_deadline(url, public_url(request), with_icon=False)
    return {"reachable": result.reachable, "frameable": result.frameable, "detail": result.detail,
            "title": result.title}


@router.post("/links")
def create_link(request, body: dict = Body(...)):
    """Jedes Konto legt eigene Links an; `shared: true` (fuer alle) nur ein Administrator."""
    shared = bool(body.get("shared"))
    if shared:
        require_admin(request)
    entry = LinkedApp(owner=None if shared else request.user)
    apply(entry, {"label": "", "url": "", **body})
    # Ohne Namen nimmt er den Titel der Seite, sonst ihren Rechnernamen.
    check_link(entry, request, explicit_window=False)
    entry.label = entry.label or (urlparse(entry.url).hostname or entry.url)[:60]
    entry.save()
    return {**list_apps(request), "created": f"link.{entry.id.hex}"}


@router.put("/links/{link_id}")
def update_link(request, link_id: str, body: dict = Body(...)):
    entry = find_changeable(request, link_id)
    old_url = entry.url
    apply(entry, body)
    if entry.url != old_url:
        check_link(entry, request, explicit_window="in_window" in body)
    entry.save()
    return list_apps(request)


@router.delete("/links/{link_id}")
def delete_link(request, link_id: str):
    entry = find_changeable(request, link_id)
    drop_favicon(entry)
    entry.delete()
    return list_apps(request)


@router.get("/links/{link_id}/favicon")
def favicon(request, link_id: str, v: str = ""):
    entry = find(request, link_id)
    path = links_dir() / entry.favicon
    if not entry.favicon or not path.is_file():
        raise HttpError(404, tr("Kein Favicon."))
    response = FileResponse(path.open("rb"), content_type=entry.favicon_mime or "application/octet-stream")
    response["X-Content-Type-Options"] = "nosniff"
    # Ein Bild, nie eine Seite - auch wenn jemand es direkt oeffnet.
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Cache-Control"] = "private, max-age=31536000, immutable"
    return response


def find_template(template_id: str):
    found = app_templates.template(template_id)
    if found is None:
        raise HttpError(404, tr("Diese App-Vorlage gibt es nicht."))
    return found


@router.get("/templates/{template_id}")
def template_state(request, template_id: str):
    if not request.user.is_staff:
        raise HttpError(403, tr("Das sieht nur ein Administrator."))
    return app_templates.state(find_template(template_id))


@router.post("/templates/{template_id}/install")
def install_template(request, template_id: str, body: dict = Body(default={})):
    """Eine App auf dem Server installieren - laeuft dort als root: nur frisch angemeldet."""
    if not request.user.is_staff:
        raise HttpError(403, tr("Apps installiert nur ein Administrator."))
    require_recent_login(request)
    found = find_template(template_id)
    try:
        return app_templates.install(found, force=bool((body or {}).get("force")))
    except AppInstallError as error:
        # `code` sagt der Oberflaeche, was sie anbieten kann - etwa `hardware`: „Trotzdem installieren“.
        return JsonResponse({"detail": str(error), "code": error.code}, status=error.status)
