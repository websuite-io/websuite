"""
Three things live here: the admin, the API the SPA talks to, and the built docs (`/docs/`).

The frontend itself is static files served by the reverse proxy, so Django
has no page routes at all - which is why there is no catch-all below.
"""

from django.conf import settings
from django.contrib import admin
from django.http import HttpResponseRedirect
from django.urls import path, re_path

from core.backend.platform.api import api
from core.backend.platform.docs_view import serve_docs
from core.backend.platform.url_gate import gated
from core.backend.registry import URLS

urlpatterns = [
    path("api/", api.urls),
    # Die gebaute Doku - fuer die App „Doku“ (`platform/docs_view.py`).
    re_path(r"^docs/(?P<path>.*)$", serve_docs),
    path("docs", lambda request: HttpResponseRedirect("/docs/")),
    # Adressen ausserhalb von `/api`, die Erweiterungen anmelden (`register_urls`) - etwa MCP
    # (`core.mcp`): aus heisst 404.
    *(gated(pattern, contribution.module) for contribution in URLS for pattern in contribution.patterns),
]

# `/admin` nur, wenn eingeschaltet (`MODULSTACK_ADMIN`, im Echtbetrieb aus) - sonst 404.
if settings.ADMIN_ENABLED:
    urlpatterns.insert(0, path("admin/", admin.site.urls))

# 404 und 403 ausserhalb der API-Routen: JSON fuer Programme, sonst eine kleine Seite in der Sprache
# des Fragenden - statt Djangos englischem „Not Found“ (`platform/error_pages.py`).
handler404 = "core.backend.platform.error_pages.not_found"
handler403 = "core.backend.platform.error_pages.forbidden"
