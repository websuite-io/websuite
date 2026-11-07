"""Branding for the portal shell.

Reads the same JSON store the old Django UI reads through
lac/context_processors.py, so filling it once brands both interfaces.

Colours are validated here because base.html:104 interpolates them into an
inline <style> block unescaped -- that hole must not be carried forward.
"""

import re

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

import app_dashboard.settings as branding_store

HEX_COLOR = re.compile(r"^#[0-9a-fA-F]{3,8}$")

DEFAULTS = {
    "portal_title": "WebSuite",
    "primary_color": "#0077ED",
    "secondary_color": "#0059B2",
}


def _safe_color(value, fallback):
    value = (value or "").strip()
    return value if HEX_COLOR.match(value) else fallback


def _logo_url(raw):
    raw = (raw or "").strip()
    if not raw:
        return None
    if raw.startswith(("http://", "https://", "/")):
        return raw
    return f"/media/{raw}"


@api_view(["GET"])
@permission_classes([AllowAny])
def branding(request):
    try:
        values = branding_store.get_all_values() or {}
    except Exception:
        values = {}

    theme = None
    if values.get("force_dark_mode"):
        theme = "dark"
    elif values.get("force_light_mode"):
        theme = "light"

    version = None
    try:
        import unix.unix_scripts.unix as unix

        version = unix.get_libre_workspace_version()
    except Exception:
        pass

    return Response(
        {
            "portal_title": (values.get("portal_branding_title") or "").strip()
            or DEFAULTS["portal_title"],
            "logo_url": _logo_url(values.get("portal_branding_logo")),
            "primary_color": _safe_color(
                values.get("primary_color"), DEFAULTS["primary_color"]
            ),
            "secondary_color": _safe_color(
                values.get("secondary_color"), DEFAULTS["secondary_color"]
            ),
            "forced_theme": theme,
            "hide_about": bool(values.get("hide_about")),
            "version": version,
        }
    )
