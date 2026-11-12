"""
`/api/looks` - eigener Name und eigenes Symbol je App (Einstellungen → Module und Apps).

Gilt fuer Module (`crm`, `tickets` …) und fuer die Apps des Systems (Nextcloud, Bitwarden …,
siehe docs/roadmap/v1-3/apps.md): ein Name statt des mitgelieferten, ein Symbol aus dem Satz des
Core oder ein eigenes Logo. Die Oberflaeche wendet es in der Registry an - App-Menue, Kacheln
und Fenster zeigen danach dasselbe.

Gespeichert wie die Marke (`brand_api.py`): `DATA_DIR/looks/looks.json` und die Bilder daneben;
nur PNG, JPEG, WebP (am Inhalt erkannt), kein SVG. Lesen darf jedes Konto, aendern nur ein Admin.
"""

import json
import os
import re
from pathlib import Path

from django.conf import settings
from django.http import FileResponse
from ninja import Body, File, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile
from core.backend.platform.uploads import upload_limit
from ninja.security import django_auth

from .brand_api import MAX_BYTES, detect
from core.backend.i18n import tr

router = Router(auth=django_auth)

APP_ID = re.compile(r"^[a-z0-9_.-]{1,64}$")
#: Ein Name aus dem Symbolsatz des Core (`core/frontend/shell/icons.ts`) - geprueft wird dort.
ICON = re.compile(r"^[A-Z][A-Za-z0-9]{1,40}$")


def looks_dir() -> Path:
    return Path(settings.DATA_DIR) / "looks"


def read_index() -> dict:
    try:
        data = json.loads((looks_dir() / "looks.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_index(data: dict) -> None:
    folder = looks_dir()
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / "looks.json.tmp"
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, folder / "looks.json")


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Namen und Symbole ändert nur ein Administrator."))


def checked(app_id: str) -> str:
    if not APP_ID.match(app_id):
        raise HttpError(400, tr("Ungültige Kennung."))
    return app_id


def out(index: dict) -> dict:
    return {
        "looks": {
            app_id: {
                "label": entry.get("label", ""),
                "icon": entry.get("icon", ""),
                # Mit Zeitstempel im Pfad, damit der Browser ein neues Logo nicht aus dem Speicher nimmt.
                "image": f"/api/looks/{app_id}/image?v={entry['image_version']}" if entry.get("image") else "",
            }
            for app_id, entry in index.items()
        }
    }


@router.get("")
def list_looks(request):
    return out(read_index())


@router.put("/{app_id}")
def set_look(request, app_id: str, body: dict = Body(...)):
    require_admin(request)
    app_id = checked(app_id)
    index = read_index()
    entry = index.get(app_id, {})
    if "label" in body:
        entry["label"] = str(body.get("label") or "").strip()[:60]
    if "icon" in body:
        icon = str(body.get("icon") or "").strip()
        if icon and not ICON.match(icon):
            raise HttpError(400, tr("Unbekanntes Symbol."))
        entry["icon"] = icon
    index[app_id] = entry
    write_index(index)
    return out(index)


@router.post("/{app_id}/image")
@upload_limit(MAX_BYTES)
def upload_image(request, app_id: str, file: UploadedFile = File(...)):
    require_admin(request)
    app_id = checked(app_id)
    data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HttpError(400, tr("Das Bild ist größer als {mb} MB.", mb=MAX_BYTES // (1024 * 1024)))
    kind = detect(data[:16])
    if kind is None:
        raise HttpError(400, tr("Nur PNG, JPEG oder WebP."))
    ext, mime = kind
    index = read_index()
    entry = index.get(app_id, {})
    folder = looks_dir()
    folder.mkdir(parents=True, exist_ok=True)
    if entry.get("image") and entry["image"] != f"{app_id}.{ext}":
        (folder / entry["image"]).unlink(missing_ok=True)
    (folder / f"{app_id}.{ext}").write_bytes(data)
    entry.update({"image": f"{app_id}.{ext}", "mime": mime, "image_version": int(entry.get("image_version", 0)) + 1})
    index[app_id] = entry
    write_index(index)
    return out(index)


@router.delete("/{app_id}")
def reset_look(request, app_id: str):
    """Zuruecksetzen: der mitgelieferte Name und das mitgelieferte Symbol gelten wieder."""
    require_admin(request)
    app_id = checked(app_id)
    index = read_index()
    entry = index.pop(app_id, None)
    if entry and entry.get("image"):
        (looks_dir() / entry["image"]).unlink(missing_ok=True)
    write_index(index)
    return out(index)


@router.get("/{app_id}/image")
def image(request, app_id: str, v: str = ""):
    entry = read_index().get(checked(app_id)) or {}
    path = looks_dir() / str(entry.get("image") or "")
    if not entry.get("image") or not path.is_file():
        raise HttpError(404, tr("Kein eigenes Logo."))
    response = FileResponse(path.open("rb"), content_type=entry.get("mime") or "application/octet-stream")
    response["Cache-Control"] = "private, max-age=31536000, immutable"
    # Wie `files.serve`: nie als Seite, auch wenn ein Browser den Typ anders deutete.
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox"
    return response
