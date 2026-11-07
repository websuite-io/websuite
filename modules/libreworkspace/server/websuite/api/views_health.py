"""Die Seite „Gesundheit“ der App Server (Server 0.1.3) - siehe ``health_detail.py``.

* ``GET /api/v2/health/overview/`` - Apps mit ihren Teilen, Dienste ohne App,
  Werte des Servers. 15 Sekunden im Cache, damit ein Blick je Minute und offene
  Seiten zusammen einen ``docker ps`` kosten.
* ``GET /api/v2/health/apps/<id>/check/?lines=20`` - die Pruefungen und die
  letzten Logzeilen einer App (Voreinstellung 20, hoechstens 200), geschwaerzt.
* ``GET /api/v2/health/system/`` (Server 0.1.5) - SMART, RAID, LVM, Updates, fehlgeschlagene
  Units, Timer, Cockpit und PCP (``system_health.py``). 2 Minuten im Cache.
* ``GET /api/v2/health/history/?range=1h|24h|7d`` (Server 0.1.5) - Verlaeufe aus PCP
  (``pcp_history.py``). 1 Minute im Cache.
* ``GET /api/v2/health/cockpit/`` (Server 0.1.5) - laeuft Cockpit, laeuft PCP. 15 Sekunden.

Alles nur lesend.

Nur fuer Administratoren - wie die uebrigen v2-Endpunkte handelt die Erweiterung
als Administrator; wer in modulstack.app was sehen darf (Sitzung, frische
Anmeldung), entscheidet das Modul. Hier wird es trotzdem noch einmal geprueft.
"""

from django.core.cache import cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

import idm.permissions

from . import app_roots, health_detail, pcp_history, system_health
from .errors import error_response

CACHE_KEY = "websuite_health_overview"
CACHE_SECONDS = 15


def _guard(request):
    if not idm.permissions.is_system_admin(request.user):
        return error_response("permission_denied", "Nur für Administratoren.", status=403)
    return None


def _inputs():
    """(Apps, Compose-Ordner je App, Adresse je App) - von Libre Workspace."""
    import unix.unix_scripts.unix as unix

    from . import app_health
    from .views_app_health import _compose_dirs
    from .views_apps import _collect_apps, _read_conf

    apps, _catalog, _error = _collect_apps(load_catalog=False)
    domain = (unix.get_env_sh_variables() or {}).get("DOMAIN", "")
    urls = {}
    for host, app_id in app_health.host_to_app(domain, _read_conf).items():
        urls.setdefault(app_id, f"https://{host}/")
    return apps, _compose_dirs(apps), urls


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def overview(request):
    if (refused := _guard(request)) is not None:
        return refused
    payload = cache.get(CACHE_KEY)
    if payload is None:
        payload = health_detail.overview(*_inputs())
        cache.set(CACHE_KEY, payload, CACHE_SECONDS)
    return Response(payload)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def app_check(request, app_id):
    if (refused := _guard(request)) is not None:
        return refused
    if not app_roots.APP_ID.match(app_id or ""):
        return error_response("not_found", "Unbekannte App.", status=404)
    apps, compose_dirs, urls = _inputs()
    result = health_detail.check(app_id, apps, compose_dirs, urls,
                                 lines=health_detail.clamp_lines(request.query_params.get("lines")))
    if result is None:
        return error_response("not_found", "Unbekannte App.", status=404)
    return Response(result)



def _cached(key, seconds, build):
    payload = cache.get(key)
    if payload is None:
        payload = build()
        cache.set(key, payload, seconds)
    return payload


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def system(request):
    if (refused := _guard(request)) is not None:
        return refused
    return Response(_cached("websuite_health_system", 120, system_health.system))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def history(request):
    if (refused := _guard(request)) is not None:
        return refused
    name = pcp_history.clamp_range(request.query_params.get("range"))
    return Response(_cached(f"websuite_health_history_{name}", 60, lambda: pcp_history.history(name)))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def cockpit(request):
    if (refused := _guard(request)) is not None:
        return refused
    return Response(_cached("websuite_health_cockpit", 15, system_health.cockpit))
