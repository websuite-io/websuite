"""
`/api/kpi/insights` - Diagramme und Kennzahlen aus Frappe Insights, nur lesend.

Wer das Modul KPI erreicht (Freigabe je Modul), mit Sitzung oder Schluessel - und sieht nur, was ein
Administrator freigegeben hat (`InsightsSettings.released`), und davon nur, was in Insights fuer alle
oder oeffentlich frei ist (`insights.py`). Ein fremdes, privates oder nicht freigegebenes Diagramm ist
404 - gleich, ob es fehlt oder nicht frei ist.

- `GET /charts`: die freigegebenen Diagramme (fuer Widgets und die Seite „Frappe Insights“).
- `GET /dashboards`: die Dashboards, auf denen ein freigegebenes Diagramm liegt.
- `GET /chart/{name}/data?dashboard=&filters=`: Spalten, Zeilen, Diagrammart und Achsen, normalisiert.
- `GET /chart/{name}/csv`: alle Zeilen als Datei - nur mit dem Recht `core.export`, protokolliert.

`/api/kpi/insights/settings` - nur Sitzung, nur Administrator:

- `GET ""`: Stand, Adresse des Webhooks, alle in Frage kommenden Diagramme mit `released`.
- `PUT /charts` `{released: [Name, …]}`: freigeben - nur Namen, die in Frage kommen.
- `POST /secret/show`: das Geheimnis des Webhooks zeigen (frische Anmeldung).
- `POST /secret`: ein neues Geheimnis (frische Anmeldung).

`POST /api/kpi/insights/alert` - **oeffentlich, ohne CSRF** (`webhook=True`): eine Warnung aus Insights
(*Insights Alert*, Kanal Webhook) mit `Authorization: Bearer <Geheimnis>`. Daraus wird das Ereignis
`kpi.insights.alert` - fuer Automationen, Webhooks und Benachrichtigungen. Mit Bremse je Adresse.

Fehler nennen nie Texte von Frappe (`InsightsError`), nur unseren Satz und den Status. Alle Aufrufe
einer Anfrage nach Frappe haben zusammen eine Gesamtfrist (`insights.DEADLINE`).
"""

from __future__ import annotations

import hmac
import json
import re

from django.core.cache import cache
from django.http import HttpResponse
from django.utils import timezone
from django.utils.html import strip_tags
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.accounts.throttle import ip_key
from core.backend.i18n import tr
from core.backend.platform import webforms
from core.backend.platform.access import public_url
from core.backend.platform.events import emit
from core.backend.platform.exports import can_export, log_export, require_export

from .insights import Insights, InsightsError
from .models import InsightsSettings, new_secret

router = Router(auth=django_auth)
settings_router = Router(auth=django_auth)
hook_router = Router(auth=None)

#: So viele Warnungen je Adresse und Minute - mehr schickt kein Zeitplan.
ALERTS_PER_MINUTE = 30
#: So viele Zeilen einer Warnung gehen ins Ereignis - der Rest bleibt in Insights.
ALERT_ROWS = 20
MAX_TEXT = 2000


def released() -> frozenset[str]:
    names = InsightsSettings.load().released
    return frozenset(str(n) for n in names) if isinstance(names, list) else frozenset()


def insights(*, everything: bool = False) -> Insights:
    """Der Draht - mit der Freigabe des Administrators; `everything` nur fuer seine Einstellungen."""
    try:
        return Insights.for_module(None if everything else released())
    except InsightsError as error:
        raise HttpError(error.status, str(error)) from error


def guarded(compute):
    try:
        return compute()
    except InsightsError as error:
        raise HttpError(error.status, str(error)) from error


def parse_filters(raw: str) -> dict:
    if not raw:
        return {}
    try:
        filters = json.loads(raw)
    except ValueError:
        filters = None
    if not isinstance(filters, dict):
        raise HttpError(400, tr("Die Filter sind kein JSON-Objekt."))
    return {str(k)[:100]: v for k, v in list(filters.items())[:20] if isinstance(v, (str, int, float, bool, list))}


@router.get("/charts")
def charts(request):
    client = insights()
    return guarded(lambda: {"charts": client.charts(), "insights_url": client.home_url(),
                            "can_export": can_export(request.user)})


@router.get("/dashboards")
def dashboards(request):
    client = insights()
    return guarded(lambda: {"dashboards": client.released_dashboards(), "insights_url": client.home_url()})


@router.get("/chart/{name}/data")
def chart_data(request, name: str, dashboard: str = "", filters: str = ""):
    client = insights()
    wanted = parse_filters(filters)
    data = guarded(lambda: client.chart_data(name[:140], dashboard[:140], wanted))
    chart = guarded(lambda: client.allowed(name[:140]))
    return {**data, "url": chart["url"], "can_export": can_export(request.user)}


@router.get("/chart/{name}/csv")
def chart_csv(request, name: str, dashboard: str = "", filters: str = ""):
    require_export(request)
    client = insights()
    wanted = parse_filters(filters)
    content = guarded(lambda: client.csv(name[:140], dashboard[:140], wanted))
    chart = guarded(lambda: client.allowed(name[:140]))
    rows = max(0, content.count(b"\n") - 1)
    log_export(request.user, "kpi.insights.csv", rows=rows, chart=name[:140])
    response = HttpResponse(content, content_type="text/csv; charset=utf-8")
    filename = re.sub(r"[^A-Za-z0-9._-]+", "_", chart["title"]).strip("_") or "insights"
    response["Content-Disposition"] = f'attachment; filename="{filename}.csv"'
    return response


# --- Einstellungen (nur Sitzung) -----------------------------------------------------------


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Einstellungen von Frappe Insights ändert nur ein Administrator."))


def settings_out(request, settings: InsightsSettings, *, secret: str = "") -> dict:
    out = {
        # Aus der Konfiguration (`public_url`), nie aus dem Host der Anfrage.
        "webhook_url": public_url(request) + "/api/kpi/insights/alert",
        "secret": secret,
        "alerts_received": settings.alerts_received,
        "last_alert_at": settings.last_alert_at.isoformat() if settings.last_alert_at else None,
        "last_alert_title": settings.last_alert_title,
        "last_error": settings.last_error,
        "insights_url": "", "version": 0, "error": "", "charts": [],
    }
    chosen = set(settings.released or [])
    try:
        client = Insights.for_module()
        out["insights_url"] = client.home_url()
        out["version"] = client.version()
        out["charts"] = [{**chart, "released": chart["name"] in chosen} for chart in client.candidates()]
    except InsightsError as error:
        out["error"] = str(error)
    return out


@settings_router.get("")
def get_settings(request):
    """Ohne das Geheimnis - das zeigt `POST /secret/show` nach frischer Anmeldung."""
    require_admin(request)
    return settings_out(request, InsightsSettings.load())


@settings_router.put("/charts")
def release_charts(request, body: dict = Body(...)):
    """Freigeben, was das Team sieht - nur Diagramme, die in Insights fuer alle frei sind."""
    require_admin(request)
    wanted = body.get("released")
    if not isinstance(wanted, list) or not all(isinstance(n, str) for n in wanted):
        raise HttpError(400, tr("Die Freigabe ist keine Liste von Diagrammen."))
    client = insights(everything=True)
    candidates = {c["name"] for c in guarded(client.candidates)}
    settings = InsightsSettings.load()
    settings.released = sorted({n for n in wanted if n in candidates})[:500]
    settings.save(update_fields=["released"])
    return settings_out(request, settings)


@settings_router.post("/secret/show")
def show_secret(request):
    require_admin(request)
    require_recent_login(request)
    settings = InsightsSettings.load()
    return settings_out(request, settings, secret=settings.webhook_secret)


@settings_router.post("/secret")
def renew_secret(request):
    require_admin(request)
    require_recent_login(request)
    settings = InsightsSettings.load()
    settings.webhook_secret = new_secret()
    settings.save(update_fields=["webhook_secret"])
    return settings_out(request, settings, secret=settings.webhook_secret)


# --- Der Webhook ----------------------------------------------------------------------------


def text(value, limit: int = MAX_TEXT) -> str:
    """Ein Text ohne Auszeichnung - Insights rendert die Nachricht aus Markdown zu HTML."""
    if value is None or isinstance(value, (dict, list)):
        return ""
    cleaned = strip_tags(str(value)).replace("\r", "")
    return re.sub(r"[ \t]+", " ", cleaned).strip()[:limit]


def throttled(request) -> bool:
    key = f"kpi.insights.alert:{ip_key(request)}"
    try:
        count = cache.incr(key)
    except ValueError:
        cache.add(key, 1, 60)
        count = 1
    return count > ALERTS_PER_MINUTE


def failed(settings: InsightsSettings, status: int, message: str):
    InsightsSettings.objects.filter(pk=settings.pk).update(last_error=message[:300])
    raise HttpError(status, message)


@hook_router.post("")
def alert(request):
    settings = InsightsSettings.load()
    # Erst die Bremse, dann das Geheimnis: auch falsche Geheimnisse zaehlen.
    if throttled(request):
        raise HttpError(429, tr("Zu viele Warnungen in kurzer Zeit."))
    header = request.headers.get("Authorization", "")
    token = header[7:].strip() if header[:7].lower() == "bearer " else ""
    if not token or not hmac.compare_digest(token, settings.webhook_secret):
        # Kein Eintrag in `last_error`: wer das Geheimnis nicht hat, soll die Seite nicht beschriften.
        raise HttpError(401, tr("Das Geheimnis fehlt oder passt nicht."))
    body = request.body
    if len(body) > webforms.MAX_BODY:
        failed(settings, 413, tr("Die Warnung ist zu gross."))
    try:
        payload = json.loads(body or b"{}")
    except ValueError:
        failed(settings, 400, tr("Die Warnung ist kein JSON-Objekt."))
    if not isinstance(payload, dict):
        failed(settings, 400, tr("Die Warnung ist kein JSON-Objekt."))
    context = payload.get("context") if isinstance(payload.get("context"), dict) else {}
    title = text(context.get("alert") or payload.get("title") or payload.get("alert"), 200)
    if not title:
        failed(settings, 400, tr("Die Warnung hat keinen Titel."))
    rows = context.get("rows") if isinstance(context.get("rows"), list) else []
    count = context.get("count", payload.get("count"))
    data = {
        "title": title,
        "message": text(payload.get("message")),
        "query": text(context.get("query") or payload.get("query"), 200),
        "count": int(count) if isinstance(count, (int, float)) and not isinstance(count, bool) else None,
        "triggered_at": text(context.get("triggered_at") or payload.get("triggered_at"), 40),
        "rows": [{str(k)[:80]: text(v, 200) for k, v in row.items()} for row in rows[:ALERT_ROWS] if isinstance(row, dict)],
        "truncated": bool(context.get("truncated")) or len(rows) > ALERT_ROWS,
    }
    emit("kpi.insights.alert", data)
    InsightsSettings.objects.filter(pk=settings.pk).update(
        alerts_received=settings.alerts_received + 1, last_alert_at=timezone.now(), last_alert_title=title, last_error="",
    )
    return {"ok": True}
