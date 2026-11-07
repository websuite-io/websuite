"""Protokoll des Servers (Server 0.1.5, Stufe 3) - siehe ``protocol.py``. Nur lesend.

* ``GET /api/v2/protocol/status/`` - auditd an, Regeln gesperrt, sudo-I/O, Aufbewahrung.
* ``GET /api/v2/protocol/logins/?range=today|yesterday|week|month&user=``
* ``GET /api/v2/protocol/commands/?range=…&user=&kind=user|service|container``
* ``GET /api/v2/protocol/sessions/?user=``
* ``GET /api/v2/protocol/sessions/<tsid>/`` - eine sudo-Sitzung als Text, gekuerzt.
* ``GET /api/v2/protocol/forwarding/`` - Weitergabe an einen anderen Server (Stufe 4): Ziel,
  Warteschlange, letzte Uebergabe (``forwarding.py``).

Nur fuer Administratoren; wer in modulstack.app was sehen darf (Sitzung, frische Anmeldung),
entscheidet das Modul. Alles geschwaerzt.
"""

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from django.core.cache import cache

from . import forwarding, protocol
from .errors import error_response
from .views_health import _guard


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def status(request):
    if (refused := _guard(request)) is not None:
        return refused
    return Response(protocol.status())


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def logins(request):
    if (refused := _guard(request)) is not None:
        return refused
    q = request.query_params
    return Response(protocol.logins(q.get("range"), q.get("user", "")))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def commands(request):
    if (refused := _guard(request)) is not None:
        return refused
    q = request.query_params
    return Response(protocol.commands(q.get("range"), q.get("user", ""), q.get("kind", "")))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def sessions(request):
    if (refused := _guard(request)) is not None:
        return refused
    return Response(protocol.sessions(request.query_params.get("user", "")))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def session(request, tsid):
    if (refused := _guard(request)) is not None:
        return refused
    result = protocol.session(tsid)
    if result is None:
        return error_response("not_found", "Unbekannte Sitzung.", status=404)
    return Response(result)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def forwarding_status(request):
    """Zustand der Weitergabe - 30 Sekunden zwischengespeichert (die Gesundheit fragt jede Minute)."""
    if (refused := _guard(request)) is not None:
        return refused
    payload = cache.get("websuite_protocol_forwarding")
    if payload is None:
        payload = forwarding.status()
        cache.set("websuite_protocol_forwarding", payload, 30)
    return Response(payload)
