"""Die Erweiterung als eigener Dienst - neben dem Portal von Libre Workspace.

Bis WebSuite 0.7 lief sie **im** Portal: ``portal.conf`` stellte es auf
``websuite.settings`` um. Hier laeuft sie als eigener Prozess (gunicorn auf
127.0.0.1:11124), und das Portal bleibt, wie Libre Workspace es ausliefert.

Was sich gegenueber ``websuite.settings`` aendert:

- nur ``/api/v2/`` und davon nur, was modulstack.app braucht (``urls_service``) -
  kein Portal, keine Anmeldung, kein Einrichtungs-Assistent;
- angemeldet wird nur mit dem Schluessel fuer modulstack.app (``modulstack_key``),
  keine Sitzung, also auch kein CSRF;
- nur ueber 127.0.0.1 erreichbar.

Datenbank, Cache und Warteschlange sind die von Libre Workspace. Der Dienst
fuehrt nie ``migrate`` aus - die Erweiterung hat keine eigenen Tabellen.
"""

import os

from .settings import *  # noqa: F401,F403

ROOT_URLCONF = "websuite.urls_service"
ALLOWED_HOSTS = ["127.0.0.1", "localhost"]
# WebSuite in Docker: die Adresse der Docker-Bruecke und host.docker.internal (gesetzt vom Startskript,
# nur wenn MODULSTACK_EXT_BIND_DOCKER gilt).
ALLOWED_HOSTS += [h.strip() for h in os.environ.get("MODULSTACK_EXT_ALLOWED_HOSTS", "").split(",") if h.strip()]

REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_AUTHENTICATION_CLASSES": ["websuite.api.modulstack_key.ModulstackKeyAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
}

MODULSTACK_KEY_FILE = os.environ.get(
    "MODULSTACK_KEY_FILE", "/etc/libre-workspace/modulstack/extension.key"
)
