"""The portal tile grid.

Per planung/portal.md:
  Stufe 1 -- show the programs already installed and configured in the Libre
            Workspace, plus manually added links (name, URL, icon).
  Stufe 2 -- an app catalogue that installs on the server. Not built here;
            addon_center already provides the machinery for it.

The read path ports the filter from app_dashboard/views.py:26-60 and returns
DashboardEntry.to_dict() instead of the HTML strings app_dashboard/cards.py
builds.
"""

import time
from urllib.parse import urlparse

from django.utils.translation import gettext as _
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

import idm.idm
import idm.ldap
import idm.permissions
from app_dashboard.models import DashboardEntry

from . import app_health
from .errors import VALIDATION_FAILED, error_response
from .serializers import (
    CardOrderSerializer,
    DashboardEntryCreateSerializer,
    DashboardEntryUpdateSerializer,
)

# ensure_all_cards_exist_in_database() opens /etc/caddy/Caddyfile unguarded and
# DELETES system cards it cannot find there. Calling it on every GET would be
# destructive by design, so rate-limit it and never let it break the response.
_REFRESH_INTERVAL_SECONDS = 60
_last_refresh = 0.0


def _maybe_refresh_system_cards(force=False):
    global _last_refresh
    if not force and (time.monotonic() - _last_refresh) < _REFRESH_INTERVAL_SECONDS:
        return
    try:
        from app_dashboard.cards import ensure_all_cards_exist_in_database

        ensure_all_cards_exist_in_database()
    except Exception:
        pass
    finally:
        _last_refresh = time.monotonic()


def _in_any_group(user_information, groups):
    """idm.ldap.is_user_in_group() indexes user_information["groups"], which
    idm.idm.get_user_information() only fills on the LDAP path. Without LDAP it
    raises KeyError, so a group-restricted tile would break the whole grid.
    Failing closed here means such a tile stays hidden rather than crashing."""
    for group in groups:
        try:
            if idm.ldap.is_user_in_group(user_information, group):
                return True
        except (KeyError, TypeError):
            return False
    return False


def _visible_entries(request, include_hidden=False):
    """The group ACL from app_dashboard/views.py:41-56, unchanged in behaviour.

    include_hidden is for the admin edit mode, where deactivated tiles must be
    visible so they can be switched back on.
    """
    entries = sorted(DashboardEntry.objects.all(), key=lambda e: abs(e.order))
    user_information = None
    visible = []

    for entry in entries:
        if not entry.is_active and not include_hidden:
            continue

        # Upstream refreshes the certificate card's texts on every render.
        if "cert." in entry.link and not entry.overwrite_automatic_generation:
            entry.title = _("Certificates")
            entry.description = _("For secure access")

        if entry.groups and not request.user.is_superuser:
            if not request.user.is_authenticated:
                continue
            if user_information is None:
                try:
                    user_information = idm.idm.get_user_information(request.user)
                except Exception:
                    user_information = {}
            groups = [g.strip() for g in entry.groups.split(",") if g.strip()]
            if not _in_any_group(user_information, groups):
                continue

        visible.append(entry)

    # Negative order means "before the fixed icons".
    return sorted(visible, key=lambda e: (0 if e.order < 0 else 1, abs(e.order)))


def _with_app_ids(entries) -> list:
    """Each card as a dict, plus the app it opens -- so a tile can show its app's state.

    Matched by host: a system card links to https://<label>.<domain>, and the
    module's conf names that label. A hand-made link tile gets None.
    """
    try:
        import unix.unix_scripts.unix as unix

        from .views_apps import _read_conf

        domain = (unix.get_env_sh_variables() or {}).get("DOMAIN", "")
        hosts = app_health.host_to_app(domain, _read_conf)
    except Exception:  # noqa: BLE001 - the tiles must load even without this
        hosts = {}
    out = []
    for entry in entries:
        card = entry.to_dict()
        host = (urlparse(card.get("link") or "").hostname or "").lower()
        card["app_id"] = hosts.get(host)
        out.append(card)
    return out


@api_view(["GET", "POST"])
@permission_classes([AllowAny])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def cards(request):
    if request.method == "POST":
        return _create_card(request)

    _maybe_refresh_system_cards(force=request.query_params.get("refresh") == "1")

    is_admin = idm.permissions.is_system_admin(request.user)
    include_hidden = is_admin and request.query_params.get("include_hidden") == "1"

    return Response(
        {
            "cards": _with_app_ids(_visible_entries(request, include_hidden)),
            # Drives whether the frontend offers the plus button and edit mode.
            "can_add": is_admin,
        }
    )


def _create_card(request):
    """Stufe 1: "Link hinzufuegen" -- a plain link tile, no installation.

    DashboardEntry is a global, admin-managed model with an optional group ACL;
    there is no per-user tile storage. Creation is therefore restricted to
    system admins, matching @staff_member_required on
    app_dashboard.views.new_app_dashboard_entry.
    """
    if not idm.permissions.is_system_admin(request.user):
        return error_response(
            "permission_denied",
            _("Only administrators may add tiles."),
            status=403,
        )

    serializer = DashboardEntryCreateSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(VALIDATION_FAILED, fields=serializer.errors)

    data = serializer.validated_data
    if DashboardEntry.objects.filter(title=data["title"]).exists():
        return error_response(
            "duplicate_title",
            _("A dashboard with this name already exists."),
            fields={"title": [_("A dashboard with this name already exists.")]},
        )

    entry = DashboardEntry(
        title=data["title"],
        description=data.get("description", ""),
        link=data["link"],
        icon_url=data.get("icon_url", ""),
        order=data.get("order", 10),
        groups=data.get("groups", ""),
        disable_iframe=data.get("disable_iframe", False),
        is_active=True,
        is_system=False,
        # Keep the sweep in ensure_all_cards_exist_in_database() away from it.
        overwrite_automatic_generation=True,
    )

    icon = request.FILES.get("icon")
    if icon:
        entry.icon = icon

    entry.save()
    return Response(entry.to_dict(), status=201)


def _require_admin(request):
    if idm.permissions.is_system_admin(request.user):
        return None
    return error_response(
        "permission_denied", _("Only administrators may manage tiles."), status=403
    )


@api_view(["PATCH", "DELETE"])
@permission_classes([AllowAny])
@parser_classes([MultiPartParser, FormParser, JSONParser])
def card_detail(request, card_id):
    denied = _require_admin(request)
    if denied:
        return denied

    entry = DashboardEntry.objects.filter(id=card_id).first()
    if entry is None:
        return error_response("not_found", _("This tile does not exist."), status=404)

    if request.method == "DELETE":
        return _delete_card(entry)
    return _update_card(request, entry)


def _update_card(request, entry):
    serializer = DashboardEntryUpdateSerializer(data=request.data, partial=True)
    if not serializer.is_valid():
        return error_response(VALIDATION_FAILED, fields=serializer.errors)

    data = serializer.validated_data

    if "title" in data and DashboardEntry.objects.filter(title=data["title"]).exclude(
        id=entry.id
    ).exists():
        return error_response(
            "duplicate_title",
            _("A dashboard with this name already exists."),
            fields={"title": [_("A dashboard with this name already exists.")]},
        )

    for field in ("title", "link", "description", "icon_url", "groups", "is_active", "disable_iframe"):
        if field in data:
            setattr(entry, field, data[field])

    icon = request.FILES.get("icon")
    if icon:
        if entry.icon:
            entry.icon.delete(save=False)
        entry.icon = icon

    # System tiles are regenerated from the Caddyfile by
    # app_dashboard.cards.ensure_all_cards_exist_in_database(), which resets
    # is_active and disable_iframe and can delete the row outright. This flag is
    # the documented opt-out, so any edit has to set it or it would be undone.
    if entry.is_system:
        entry.overwrite_automatic_generation = True

    entry.save()
    return Response(entry.to_dict())


def _delete_card(entry):
    if entry.is_system:
        return error_response(
            "system_card_undeletable",
            _(
                "This tile belongs to an installed service and would be recreated. "
                "Hide it instead."
            ),
        )

    # app_dashboard/views.py:138-139 does the same: without this the uploaded
    # file stays behind in MEDIA_ROOT.
    if entry.icon:
        entry.icon.delete(save=False)
    entry.delete()
    return Response(status=204)


@api_view(["POST"])
@permission_classes([AllowAny])
def card_order(request):
    """Assign a total order 1..n from the sequence the frontend sends.

    Upstream's "negative order sorts before the fixed icons" convention is
    dropped on purpose: once the order is dragged by hand, a second ordering
    concept only gets in the way. Both UIs sort ascending, so the result looks
    the same in the old portal.
    """
    denied = _require_admin(request)
    if denied:
        return denied

    serializer = CardOrderSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(VALIDATION_FAILED, fields=serializer.errors)

    remaining = {entry.id: entry for entry in DashboardEntry.objects.all()}
    ordered = []

    for card_id in serializer.validated_data["ids"]:
        entry = remaining.pop(card_id, None)
        if entry is not None:  # unknown ids are ignored rather than fatal
            ordered.append(entry)

    # Anything the frontend did not know about keeps its relative order at the end.
    ordered.extend(sorted(remaining.values(), key=lambda e: e.order))

    for position, entry in enumerate(ordered, start=1):
        entry.order = position

    DashboardEntry.objects.bulk_update(ordered, ["order"])
    return Response({"ids": [entry.id for entry in ordered]})
