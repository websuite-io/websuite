"""
Termine fuer den Kalender des Dashboards - aus Nextcloud, ueber die Verbindung `nextcloud`.

Vom Browser kommen nur die Kennung der Verbindung und der Pfad eines Kalenders, den der Server
selbst vorher aufgelistet hat (`calendars`) - ein anderer Pfad wird abgelehnt, die Zugangsdaten
der Verbindung gelten also nur fuer deren Kalender. Kalender werden fuenf Minuten zwischengespeichert,
Termine eines Monats ebenso.

**Wer sieht welchen Kalender?** Die Verbindung liest mit den Zugangsdaten eines Benutzers der
Nextcloud. Administratoren sehen alle Kalender; Konten ohne Adminrecht nur die, die ein
Administrator freigibt (`GET/PUT /settings`, `CalendarSharing`) - ohne Freigabe keinen.
"""

from __future__ import annotations

import hashlib

from django.core.cache import cache
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr
from core.backend.platform import connections
from core.backend.platform.models import Connection

from . import caldav
from .models import CalendarSharing

router = Router(auth=django_auth)

CACHE = 5 * 60
MAX_SHARED = 200


def _key(*parts) -> str:
    return "dashboard.calendar:" + hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()


def calendars_of(connection: Connection) -> list[dict]:
    key = _key("calendars", connection.pk, connection.updated_at)
    if (hit := cache.get(key)) is not None:
        return hit
    found = caldav.calendars(connection)
    cache.set(key, found, CACHE)
    return found


def _shared_only(request) -> set[str] | None:
    """`None` fuer Administratoren (alle Kalender), sonst die freigegebenen."""
    return None if request.user.is_staff else CalendarSharing.values()


def _require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das dürfen nur Administratoren."))


@router.get("/calendars")
def calendars(request):
    """Die Kalender aller Nextcloud-Verbindungen fuer die Auswahl im Widget - ohne Adminrecht nur freigegebene."""
    shared = _shared_only(request)
    out, failed = [], []
    for connection in Connection.objects.filter(kind="nextcloud").order_by("label"):
        if shared is not None and not any(v.startswith(f"{connection.pk}:") for v in shared):
            continue  # ohne Freigabe fragt der Server diese Nextcloud gar nicht erst
        try:
            out += [{"value": f"{connection.pk}:{c['href']}", "label": c["title"], "color": c["color"],
                     "connection": connection.label} for c in calendars_of(connection)
                    if shared is None or f"{connection.pk}:{c['href']}" in shared]
        except caldav.CalDavError as error:
            failed.append({"connection": connection.label, "error": str(error) if shared is None else ""})
    return {"calendars": out, "failed": failed}


@router.get("/settings")
def get_settings(request):
    _require_admin(request)
    return {"shared": CalendarSharing.load().shared}


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    """Welche Kalender alle Konten sehen - `<verbindung>:<pfad>` je Eintrag, wie in der Auswahl."""
    _require_admin(request)
    values = body.get("shared")
    if not isinstance(values, list) or len(values) > MAX_SHARED:
        raise HttpError(400, tr("Die Freigabe ist eine Liste von Kalendern."))
    clean = []
    for value in values:
        connection_id, _, href = str(value).partition(":")
        if not href or len(href) > 500 or connections.get(connection_id, kind="nextcloud") is None:
            raise HttpError(400, tr("Diesen Kalender gibt es nicht."))
        clean.append(f"{connection_id}:{href}")
    sharing = CalendarSharing.load()
    sharing.shared = list(dict.fromkeys(clean))
    sharing.save()
    return {"shared": sharing.shared}


@router.get("/events")
def events(request, calendar: str = "", month: str = ""):
    connection_id, _, href = calendar.partition(":")
    connection = connections.get(connection_id, kind="nextcloud")
    if connection is None or not href:
        raise HttpError(400, tr("Erst einen Kalender wählen."))
    shared = _shared_only(request)
    if shared is not None and f"{connection.pk}:{href}" not in shared:
        raise HttpError(403, tr("Diesen Kalender hat ein Administrator nicht freigegeben."))
    span = caldav.month_range(month)
    if span is None:
        raise HttpError(400, tr("Den Monat gibt es nicht."))
    start, end = span
    try:
        known = calendars_of(connection)
        if href not in {c["href"] for c in known}:
            raise HttpError(404, tr("Diesen Kalender gibt es nicht."))
        key = _key("events", connection.pk, connection.updated_at, href, month)
        found = cache.get(key)
        if found is None:
            found = caldav.events(connection, href, start, end)
            cache.set(key, found, CACHE)
    except caldav.CalDavError as error:
        # Einzelheiten zur Verbindung (Host, Grund) nur für Administratoren - wie in `calendars`.
        raise HttpError(502, str(error) if shared is None else tr("Nextcloud ist gerade nicht erreichbar.")) from error
    meta = next(c for c in known if c["href"] == href)
    return {"calendar": {"title": meta["title"], "color": meta["color"]}, "events": found}


def check_connection(connection) -> dict:
    """Die Pruefung unter Einstellungen → Verbindungen: liest die Kalender."""
    try:
        found = caldav.calendars(connection)
    except caldav.CalDavError as error:
        return {"ok": False, "detail": str(error), "extra": {}}
    return {"ok": True, "detail": tr("{count} Kalender in Nextcloud.", count=len(found)), "extra": {}}
