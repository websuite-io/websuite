"""Die URLs des eigenen Dienstes: nur ``/api/v2/`` - und davon nicht alles.

Weggelassen ist, was ohne Anmeldung erreichbar waere oder was modulstack.app selbst
macht: die Anmeldung (``auth/``), der Einrichtungs-Assistent (``setup/``) und
die Marke (``branding/``, die einzige AllowAny-Route).
"""

from django.urls import include, path

from websuite.api import urls as api_urls

#: Routen, die der Dienst nicht anbietet.
LEFT_OUT = ("websuite_auth_", "websuite_setup_", "websuite_branding")

service_patterns = [p for p in api_urls.urlpatterns if not (p.name or "").startswith(LEFT_OUT)]

urlpatterns = [path("api/v2/", include(service_patterns))]
