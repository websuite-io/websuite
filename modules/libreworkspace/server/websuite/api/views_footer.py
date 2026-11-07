"""Footer configuration: the support entry and any extra links.

Read by every signed-in user (the footer is part of the shell), written by
system administrators only.
"""

from django.utils.translation import gettext as _
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

import idm.permissions
from websuite import settings_store

from .errors import VALIDATION_FAILED, error_response
from .serializers import FooterSettingsSerializer

STORE_KEY = "footer"

DEFAULTS = {
    "support": {
        "label": "Support",
        "url": "https://docs.libre-workspace.org/",
        "contact": "",
        "email": "",
        "phone": "",
        "hours": "",
    },
    "links": [],
}


def _current() -> dict:
    stored = settings_store.get(STORE_KEY) or {}
    support = {**DEFAULTS["support"], **(stored.get("support") or {})}
    links = stored.get("links")
    return {"support": support, "links": links if isinstance(links, list) else []}


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def footer(request):
    if request.method == "GET":
        return Response({**_current(), "can_edit": idm.permissions.is_system_admin(request.user)})

    if not idm.permissions.is_system_admin(request.user):
        return error_response(
            "permission_denied", _("Only administrators may change the footer."), status=403
        )

    serializer = FooterSettingsSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(VALIDATION_FAILED, fields=serializer.errors)

    data = serializer.validated_data
    settings_store.set_value(
        STORE_KEY,
        {"support": {**DEFAULTS["support"], **data["support"]}, "links": data["links"]},
    )
    return Response({**_current(), "can_edit": True})
