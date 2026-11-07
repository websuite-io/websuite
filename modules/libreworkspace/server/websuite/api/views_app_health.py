"""GET /api/v2/apps/health/ -- the run state of every installed app.

Open to every signed-in user: the tile grid shows a stopped app to everyone, not
only to administrators. The answer names apps and containers, nothing more.

Kept for HEALTH_CACHE_SECONDS in the shared Django cache, so several open
browsers polling it cost one `docker ps` rather than one each.
"""

import os

from django.core.cache import cache
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from . import app_health
from .views_app_docker import _compose_file
from .views_apps import _collect_apps

HEALTH_CACHE_KEY = "websuite_app_health"
HEALTH_CACHE_SECONDS = 15


def _compose_dirs(apps) -> dict:
    dirs = {}
    for app in apps:
        if not app.get("installed"):
            continue
        _ref, target = _compose_file(app["id"])
        if target:
            dirs[app["id"]] = os.path.dirname(target)
    return dirs


def current_health() -> dict:
    cached = cache.get(HEALTH_CACHE_KEY)
    if cached is not None:
        return cached
    apps, _catalog, _error = _collect_apps(load_catalog=False)
    result = app_health.evaluate(apps, _compose_dirs(apps))
    cache.set(HEALTH_CACHE_KEY, result, HEALTH_CACHE_SECONDS)
    return result


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def apps_health(request):
    return Response({"apps": current_health()})
