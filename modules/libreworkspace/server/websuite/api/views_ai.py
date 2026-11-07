"""Der Zugang zum KI-Gateway von Libre Workspace - fuer ein Konto, nur fuer modulstack.app.

``GET /api/v2/ai/credentials/?sub=<sub>`` gibt Adresse, Schluessel und Stufe des Gateways fuer
den Benutzer heraus, den modulstack.app ueber OIDC kennt. Gefragt wird mit dem ``sub`` aus der
Anmeldung (``OidcIdentity`` dort), nicht mit dem Namen: ``django-oidc-provider`` vergibt ohne
eigenen Generator ``str(user.id)`` - die feste Kennung des Django-Kontos hier. Daraus kommt der
Benutzername, und mit dem fragt ``services.ai_service.get_user_ai_credentials`` die Stufe.

Ohne Zugang - Stufe ``none``, Gateway nicht eingerichtet, unbekanntes Konto, ein Libre Workspace
ohne KI-Gateway - ist die Antwort 404, ohne zu sagen, woran es liegt (``no_ai_access``).

Nur mit dem Schluessel fuer modulstack.app (``ModulstackKeyAuthentication``): der Schluessel des
Gateways ist ein Geheimnis von Libre Workspace. Weder eine Sitzung des Portals noch ein
API-Schluessel von Libre Workspace kommen hier an, auch nicht unter ``websuite.settings``.
"""

import logging

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .errors import error_response
from .modulstack_key import ModulstackKeyAuthentication

log = logging.getLogger(__name__)

NO_ACCESS = "no_ai_access"
#: Laenger ist keine Kennung von ``django-oidc-provider``.
MAX_SUB = 64


def _no_access():
    return error_response(NO_ACCESS, status=404)


def _from_modulstack(request) -> bool:
    return isinstance(getattr(request, "successful_authenticator", None), ModulstackKeyAuthentication)


def _credentials(username: str) -> dict | None:
    try:
        from services import ai_service
    except ImportError:  # ein Libre Workspace ohne KI-Gateway
        return None
    try:
        return ai_service.get_user_ai_credentials(username)
    except (PermissionDenied, ValueError):
        return None


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def credentials(request):
    if not _from_modulstack(request):
        return error_response("permission_denied", status=403)
    sub = str(request.query_params.get("sub") or "").strip()
    if not sub or len(sub) > MAX_SUB or not sub.isdigit():
        return _no_access()
    user = get_user_model().objects.filter(pk=int(sub), is_active=True).first()
    if user is None:
        return _no_access()
    found = _credentials(user.get_username())
    if not found or not str(found.get("gateway_url") or "").strip():
        return _no_access()
    base = str(found["gateway_url"]).strip().rstrip("/")
    if base.endswith("/v1"):
        base = base[:-3].rstrip("/")
    log.info("KI-Zugang fuer %s an modulstack.app (Stufe %s)", user.get_username(), found.get("tier"))
    response = Response({
        # OpenAI-kompatibel: ``…/v1`` - darunter ``/models`` und ``/chat/completions``.
        "base_url": f"{base}/v1",
        "api_key": str(found.get("master_key") or ""),
        "tier": str(found.get("tier") or ""),
        "user": str(found.get("user_identifier") or user.get_username()),
    })
    response["Cache-Control"] = "no-store"
    return response
