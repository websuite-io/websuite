"""Root URLconf for the websuite frontend.

The upstream patterns are appended unchanged, so the old portal keeps working
exactly as before. ``lac.urls`` contains ``path("", include(...))``, which
matches everything, so the websuite routes have to come first.
"""

import os

from django.conf import settings
from django.urls import include, path, re_path
from django.views.generic import RedirectView
from django.views.static import serve
from rest_framework.permissions import IsAuthenticated

from lac.urls import urlpatterns as lac_urlpatterns
from unix.views import SystemStatusViewSet


class GuardedSystemStatusViewSet(SystemStatusViewSet):
    """Keep the legacy /api/status/ closed to anonymous callers.

    Upstream declares it AllowAny, but idm.api_authentication raised on a
    missing API-Key header, so in practice it answered 403 to everyone without
    credentials. Fixing that authenticator would silently open a response that
    carries the server IP, OS version, installed modules and open health issues.
    API-key and session callers are unaffected.

    Remove this route from urlpatterns below to restore upstream's declared
    intent.
    """

    permission_classes = [IsAuthenticated]


urlpatterns = [
    path("api/v2/", include("websuite.api.urls")),
    path(
        "api/status/",
        GuardedSystemStatusViewSet.as_view({"get": "list"}),
        name="websuite_guarded_status",
    ),
]


# --------------------------------------------------------------------------- #
# First-time setup
#
# Before setup, Caddy's only site is ":443 -> gunicorn" (portal/install.sh), so
# the setup wizard has to come out of Django to be reachable at all. Only while
# unconfigured: the flag is read once at start, and setup ends with a reboot.
# The old wizard stays at /welcome/start for the "classic installer" button.
# --------------------------------------------------------------------------- #

SPA_BUILD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "spa_build")


def spa_index(request):
    return serve(request, "index.html", document_root=SPA_BUILD)


if not settings.LINUX_ARBEITSPLATZ_CONFIGURED and os.path.isfile(os.path.join(SPA_BUILD, "index.html")):
    urlpatterns += [
        path("", RedirectView.as_view(url="/setup", permanent=False)),
        re_path(r"^setup/?$", spa_index, name="websuite_setup_page"),
        re_path(r"^_app/(?P<path>.*)$", serve, {"document_root": os.path.join(SPA_BUILD, "_app")}),
        re_path(
            r"^(?P<path>favicon\.svg|websuite-wordmark(-white)?\.png)$",
            serve,
            {"document_root": SPA_BUILD},
        ),
    ]

urlpatterns += lac_urlpatterns
