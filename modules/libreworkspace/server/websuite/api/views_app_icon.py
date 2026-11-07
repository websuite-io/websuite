"""Das Symbol einer App - fuer modulstack.app, das das Portal nicht erreicht.

Libre Workspace legt die Symbole an zwei Orte: Addons nach ``MEDIA_ROOT``
(``/media/<id>.ico``, so steht es in ``icon_url``), Module nach
``STATIC_ROOT/lac/icons/<id>.webp|png|svg``. Manche heissen dort anders als
ihre App (Matrix -> ``element``). Hier wird gesucht und ausgeliefert - nur
Bilder, nur aus diesen beiden Ordnern.
"""

import mimetypes
import re
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

APP_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
SUFFIXES = (".webp", ".png", ".svg", ".jpg", ".jpeg", ".ico")
#: Wo das Symbol anders heisst als die App.
ALIASES = {"matrix": "element"}


def find_icon(app_id: str) -> Path | None:
    if not APP_ID.match(app_id):
        return None
    media = Path(settings.MEDIA_ROOT)
    static = Path(settings.STATIC_ROOT) / "lac" / "icons"
    names = [app_id] + ([ALIASES[app_id]] if app_id in ALIASES else [])
    for folder in (media, static):
        for name in names:
            for suffix in SUFFIXES:
                path = folder / f"{name}{suffix}"
                if path.is_file():
                    return path
    return None


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def app_icon(request, app_id: str):
    path = find_icon(app_id)
    if path is None:
        raise Http404("Kein Symbol fuer diese App.")
    content_type = mimetypes.guess_type(path.name)[0] or "image/x-icon"
    response = FileResponse(path.open("rb"), content_type=content_type)
    # Symbole aendern sich selten - einen Tag im Browser behalten.
    response["Cache-Control"] = "private, max-age=86400"
    return response
