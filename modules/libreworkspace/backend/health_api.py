"""
Die Seite „Gesundheit“ der App Server (Server 0.1.3) - `/api/libreworkspace/health/…`.

| Endpunkt | wer |
|---|---|
| `GET ""` - Apps mit Teilen, Dienste ohne App, Werte des Servers, Monitore von aussen, Einstellung | wer das Modul hat (Vorgabe: Administratoren) |
| `GET /outages` - Ausfaelle und Verfuegbarkeit je App | wer das Modul hat |
| `PUT /settings` - Abstand der Blicke, Warnschwellen | Administratoren |
| `GET /apps/{id}/check` - Pruefungen und Logs | Administratoren, frisch angemeldet |
| `GET /apps/{id}/report` - Bericht als Markdown-Datei | Administratoren, frisch angemeldet |
| `GET /system` - SMART, RAID, LVM, Updates, Units, Timer, Cockpit (Server 0.1.5) | Administratoren |
| `GET /history?range=1h|24h|7d` - Verlaeufe aus PCP (Server 0.1.5) | Administratoren |

Der Router steht mit `session_only=True` (`apps.py`): kein API-Schluessel kommt an Logs und
Bericht. Logs koennen Geheimnisse enthalten - die Erweiterung schwaerzt sie, bevor sie den Server
verlassen; der Bericht schwaerzt noch einmal. Der Prompt fuer eine KI geht nur an den Browser.
"""

from datetime import datetime, timezone

from django.http import HttpResponse
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr

from . import client, health, monitors, outages, report
from .api import APP_ID

router = Router(auth=django_auth)


def _staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das sieht nur ein Administrator."))


def _unreachable(exc: client.ExtensionError):
    """Ohne Interna: kein Ziel, keine Ausnahme im Text."""
    if exc.status == 404:
        return HttpError(404, str(exc))
    if exc.status == 502:
        return HttpError(502, tr("Libre Workspace lehnt den Schlüssel ab."))
    if not client.configured():
        return HttpError(503, tr("Die Verbindung zu Libre Workspace ist nicht eingerichtet."))
    return HttpError(503, tr("Libre Workspace ist gerade nicht erreichbar."))


@router.get("")
def overview(request):
    try:
        data = client.get("health/overview/")
    except client.ExtensionError as exc:
        raise _unreachable(exc) from exc
    open_rows = outages.recent(limit=200)
    found, failed = monitors.collect()
    return {
        **data,
        "monitors": found,
        "monitor_errors": failed,
        "settings": health.read_settings(),
        "open_outages": [row for row in open_rows if row["open"]],
        "is_staff": request.user.is_staff,
    }


@router.get("/outages")
def outage_list(request, app: str = "", limit: int = 100):
    if app and not APP_ID.match(app):
        raise HttpError(404, tr("Unbekannte App."))
    return {
        "outages": outages.recent(app or None, limit=max(1, min(500, limit))),
        "availability": outages.availability(),
        "windows": list(outages.WINDOWS),
        "settings": health.read_settings(),
    }


@router.put("/settings")
def save_settings(request, body: dict = Body(...)):
    _staff(request)
    values = {}
    for name, low, high in (("every", health.MIN_EVERY, health.MAX_EVERY), ("warn", 50, 99), ("critical", 51, 100)):
        if name in body:
            try:
                number = int(body[name])
            except (TypeError, ValueError) as exc:
                raise HttpError(400, tr("Bitte eine ganze Zahl.")) from exc
            if not low <= number <= high:
                raise HttpError(400, tr("Erlaubt sind {low} bis {high}.", low=low, high=high))
            values[name] = number
    if values.get("critical", 100) <= values.get("warn", health.read_settings()["warn"]):
        raise HttpError(400, tr("Die rote Schwelle liegt über der gelben."))
    return health.write_settings(values)


def _check(request, app_id: str, lines: int) -> dict:
    """Die Pruefung bei der Erweiterung - nur Administratoren, frisch angemeldet."""
    _staff(request)
    require_recent_login(request)
    if not APP_ID.match(app_id):
        raise HttpError(404, tr("Unbekannte App."))
    count = max(1, min(200, lines))
    try:
        response = client.forward("GET", f"health/apps/{app_id}/check/", query=f"lines={count}", timeout=120)
    except client.ExtensionError as exc:
        raise _unreachable(exc) from exc
    try:
        data = response.json()
    except ValueError:
        data = None
    if response.status_code == 404:
        known = isinstance(data, dict) and (data.get("error") or {}).get("code") == "not_found"
        raise HttpError(404, tr("Unbekannte App.") if known else
                        tr("Die Erweiterung auf dem Server kennt das noch nicht – bitte aktualisieren."))
    if response.status_code >= 400 or not isinstance(data, dict):
        raise HttpError(502, tr("Libre Workspace hat keine lesbare Antwort geschickt."))
    return data


@router.get("/apps/{app_id}/check")
def app_check(request, app_id: str, lines: int = 20):
    data = _check(request, app_id, lines)
    recent = outages.recent(app_id, limit=20)
    return {**data, "outages": recent, "prompt": report.prompt(data, recent)}


@router.get("/apps/{app_id}/report")
def app_report(request, app_id: str, lines: int = 20):
    data = _check(request, app_id, lines)
    text = report.report(data, outages.recent(app_id, limit=20))
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d-%H%M")
    response = HttpResponse(text.encode("utf-8"), content_type="text/markdown; charset=utf-8")
    # Immer als Datei, nie als Seite - und sollte ein Browser es doch zeigen, ohne Skripte.
    response["Content-Disposition"] = f'attachment; filename="bericht-{app_id}-{stamp}.md"'
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "default-src 'none'; sandbox"
    response["Cache-Control"] = "no-store"
    return response


#: Zeitraeume der Verlaeufe - wie in der Erweiterung (`pcp_history.RANGES`).
HISTORY_RANGES = ("1h", "24h", "7d")


@router.get("/system")
def system(request):
    """Daten aus dem System (Server 0.1.5) - nur lesend, von der Erweiterung auf dem Server."""
    _staff(request)
    try:
        return client.get("health/system/")
    except client.ExtensionError as exc:
        raise _unreachable(exc) from exc


@router.get("/history")
def history(request, range: str = "24h"):  # noqa: A002 - so heisst der Parameter in der Adresse
    _staff(request)
    name = range if range in HISTORY_RANGES else "24h"
    try:
        return client.get("health/history/", range=name)
    except client.ExtensionError as exc:
        raise _unreachable(exc) from exc
