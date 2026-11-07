"""
`/api/webseiten` - was ueber `/api/db` nicht geht.

- `POST /{id}/check`: eine Seite jetzt pruefen (Erreichbarkeit, Zertifikat, Plugin) - fuer
  den Knopf auf der Detailseite und gleich nach dem Anlegen.
- `GET /umami/{verbindung}/websites?url=…`: die Websites in Umami, mit Vorschlag nach Domain.
- `GET /{id}/analytics?days=30` und `GET /{id}/analytics/{gruppe}?days=30`: Kennzahlen aus Umami
  fuer die Detailseite - live, damit jeder Zeitraum geht; die Gruppen einzeln, damit die Seite
  nicht auf siebzehn Abfragen wartet.
- `GET /probe?url=…`: ohne Anmeldung nachsehen, ob dort WordPress laeuft und das Plugin schon
  antwortet - fuer den Knopf „Plugin installieren“, der darauf wartet.
- `GET /plugin.zip`: das Plugin „WebSuite für WordPress“ zum Hochladen in WordPress
  (Plugins → Installieren → Plugin hochladen), aus `modules/webseiten/wordpress/`.
"""

import io
import zipfile
from pathlib import Path

from datetime import timedelta

from django.http import HttpResponse
from django.utils import timezone
from ninja import Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.platform import connections
from core.backend.registry.rights import require_right

from . import checks, umami, wordpress
from .models import Website
from core.backend.i18n import tr

router = Router(auth=django_auth)

PLUGIN_DIR = Path(__file__).resolve().parent.parent / "wordpress" / "websuite"


@router.post("/{website_id}/check")
def check_now(request, website_id: str):
    website = Website.objects.filter(pk=website_id).first()
    if website is None:
        raise HttpError(404, tr("Diese Seite gibt es nicht."))
    checks.apply_reachability(website, checks.check_reachability(website.url), timezone.now())
    checks.check_wordpress(website)
    checks.fetch_umami(website)
    website.refresh_from_db()
    return {"status": website.status, "wordpress_error": website.wordpress_error}


@router.get("/umami/{connection_id}/websites")
def umami_websites(request, connection_id: str, url: str = ""):
    require_right(request.user, "webseiten.connect")
    connection = connections.get(connection_id, "umami")
    if connection is None:
        raise HttpError(404, tr("Diese Verbindung gibt es nicht."))
    try:
        websites = umami.Client.for_connection(connection).websites()
    except umami.UmamiError as error:
        raise HttpError(502, str(error)) from error
    return {"websites": websites, "suggested": umami.suggest(websites, url) if url else ""}


def analytics_site(website_id: str) -> tuple[Website, umami.Client]:
    website = Website.objects.filter(pk=website_id).first()
    if website is None:
        raise HttpError(404, tr("Diese Seite gibt es nicht."))
    client = umami.client_for(website)
    if client is None:
        raise HttpError(409, tr("Diese Seite ist nicht mit Umami verbunden."))
    return website, client


def period(days: int):
    days = max(1, min(int(days or 30), 366))
    end = timezone.now()
    start = timezone.localtime(end).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    return start, end


@router.get("/{website_id}/analytics")
def analytics(request, website_id: str, days: int = 30):
    require_right(request.user, "webseiten.analytics")
    website, client = analytics_site(website_id)
    start, end = period(days)
    try:
        stats = client.stats(website.umami_website_id, start, end)
        series = client.daily(website.umami_website_id, start, end)
    except umami.UmamiError as error:
        raise HttpError(502, str(error)) from error
    return {
        "stats": stats,
        "series": [{"day": day, **values} for day, values in sorted(series.items())],
        "groups": list(umami.METRIC_TYPES),
        "umami_url": f"{client.base}/websites/{website.umami_website_id}",
    }


@router.get("/{website_id}/analytics/{group}")
def analytics_group(request, website_id: str, group: str, days: int = 30, limit: int = 10):
    require_right(request.user, "webseiten.analytics")
    if group not in umami.METRIC_TYPES:
        raise HttpError(404, tr("Unbekannte Gruppe {group}.", group=repr(group)))
    website, client = analytics_site(website_id)
    start, end = period(days)
    try:
        rows = client.metrics(website.umami_website_id, umami.METRIC_TYPES[group], start, end, max(1, min(limit, 100)))
    except umami.UmamiError as error:
        raise HttpError(502, str(error)) from error
    return {"group": group, "rows": rows}


def plugin_zip() -> bytes:
    """Der Ordner als ZIP mit `websuite/` an der Wurzel - so erwartet es WordPress."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(PLUGIN_DIR.rglob("*")):
            if path.is_file():
                archive.write(path, Path("websuite") / path.relative_to(PLUGIN_DIR))
    return buffer.getvalue()


@router.get("/probe")
def probe(request, url: str = ""):
    if not url.strip():
        raise HttpError(400, tr("Die Adresse fehlt."))
    return wordpress.probe(url)


@router.get("/plugin.zip")
def download_plugin(request):
    response = HttpResponse(plugin_zip(), content_type="application/zip")
    response["Content-Disposition"] = 'attachment; filename="websuite-wordpress.zip"'
    return response
