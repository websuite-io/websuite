"""Der Zugang fuer modulstack.app - und nur fuer modulstack.app.

Die Erweiterung laeuft als eigener Dienst auf 127.0.0.1 und wird nie aus dem
Browser gefragt, sondern nur vom Modul `libreworkspace` in modulstack.app, Server
zu Server. Es meldet sich mit einem eigenen Schluessel an:

    Authorization: Bearer <schluessel>

Gespeichert ist nur dessen SHA-256 (eine Zeile, hex), in der Datei aus
``MODULSTACK_KEY_FILE`` - Vorgabe ``/etc/libre-workspace/modulstack/extension.key``,
nur fuer root lesbar. Die API-Schluessel von Libre Workspace (``idm_apikey``)
gelten hier bewusst nicht: jeder davon waere sonst ein voller Administrator.

Wer den Schluessel hat, handelt als Administrator von Libre Workspace. Welcher
Benutzer was darf, entscheidet modulstack.app vor jedem Aufruf.
"""

import hashlib
import hmac
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed


def expected_digest() -> str | None:
    try:
        line = Path(settings.MODULSTACK_KEY_FILE).read_text().strip()
    except OSError:
        return None
    return line.lower() or None


def acting_user():
    """Das Konto, als das die Erweiterung handelt: der Administrator des Portals.

    Als Superuser gekennzeichnet nur im Speicher - so sagt ``is_system_admin``
    ja, ohne bei jedem Aufruf LDAP zu fragen. Gespeichert wird daran nichts.
    """
    User = get_user_model()
    user = User.objects.filter(username__iexact="Administrator").first()
    if user is None:
        user = User(username="Administrator")
    user.is_superuser = True
    user.is_staff = True
    return user


class ModulstackKeyAuthentication(BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        header = request.META.get("HTTP_AUTHORIZATION", "")
        if not header.startswith(f"{self.keyword} "):
            return None
        expected = expected_digest()
        if expected is None:
            raise AuthenticationFailed("Kein Schlüssel für modulstack.app eingerichtet.")
        given = hashlib.sha256(header[len(self.keyword) + 1:].strip().encode()).hexdigest()
        if not hmac.compare_digest(given, expected):
            raise AuthenticationFailed("Falscher Schlüssel.")
        return acting_user(), None

    def authenticate_header(self, request):
        return self.keyword
