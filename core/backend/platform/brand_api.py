"""
`/api/brand` - Logo und Hintergrundbilder in den Einstellungen ändern (Einstellungen →
Darstellung, nur Admins).

Die Marke kommt beim Bauen aus dem Produkt (`core/tools/brand.mjs`). Hier legt ein Admin
für diese Installation ein eigenes Logo darüber - hell, dunkel, das Zeichen. Ohne
eigenes gilt das des Produkts.

- Lesen ohne Anmeldung: auch die Anmeldeseite zeigt das Logo.
- Nur PNG, JPEG, WebP - **kein SVG**: eine SVG-Datei kann Skripte enthalten, und unter
  derselben Adresse wie die App aufgerufen liefen sie mit deren Rechten.
- Abgelegt in `DATA_DIR/brand/`, beschrieben in `DATA_DIR/brand/brand.json`; die Version
  (`v`) wechselt mit jedem Hochladen, damit der Browser kein altes Bild festhält.
"""

import hashlib
import json
import os
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404
from ninja import Body, File, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile
from core.backend.platform.uploads import upload_limit
from core.backend.i18n import tr

router = Router()

#: Was sich setzen lässt: die Logos (wie `logo_light`, `logo_dark`, `icon` im Produkt) und
#: Hintergrundbilder für die Anmeldeseite und das Dashboard.
SLOTS = (
    "logo_light", "logo_dark", "icon",
    "login_background", "login_background_dark", "dashboard_background", "dashboard_background_dark",
)
#: Hintergründe dürfen grösser sein - es sind Fotos. Je eins für hell und dunkel.
LIMITS = {slot: 8 * 1024 * 1024 for slot in SLOTS if "background" in slot}
#: Erkannt am Inhalt, nicht am Dateinamen.
SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "png", "image/png"),
    (b"\xff\xd8\xff", "jpg", "image/jpeg"),
)
MAX_BYTES = 2 * 1024 * 1024


def brand_dir() -> Path:
    return Path(settings.DATA_DIR) / "brand"


def read_index() -> dict:
    try:
        data = json.loads((brand_dir() / "brand.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_index(data: dict) -> None:
    folder = brand_dir()
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / "brand.json.tmp"
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, folder / "brand.json")


def detect(head: bytes) -> tuple[str, str] | None:
    for signature, ext, mime in SIGNATURES:
        if head.startswith(signature):
            return ext, mime
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp", "image/webp"
    return None


#: Schalter zum Hintergrund - gelten fuer alle: das Dashboard-Bild hinter jeder App,
#: Flaechen (Karten, Tabellen) leicht durchsichtig.
OPTIONS = {"background_everywhere": False, "translucent": False}


def overview() -> dict:
    index = read_index()
    stored = index.get("options") if isinstance(index.get("options"), dict) else {}
    return {
        **{slot: (f"/api/brand/file/{slot}?v={index[slot]['version']}" if slot in index else None) for slot in SLOTS},
        "options": {key: bool(stored.get(key, default)) for key, default in OPTIONS.items()},
        # Das Design fuer alle (Farben, Rahmen, Rundung, Deckkraft) - ein eigenes je Konto geht vor.
        "theme": index.get("theme") if isinstance(index.get("theme"), dict) else None,
    }


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das Logo ändern darf nur ein Administrator."))


@router.get("", auth=None)
def get_brand(request):
    """
    Eigene Logos dieser Installation - `null`, wo das des Produkts gilt. Dazu `portal`: das Aussehen
    des Unternehmens (Core 1.3.5, Stufe 4) - fuer ein Portal-Konto das seines Zugangs, ohne Anmeldung
    das der Portal-Adresse, sonst `null` (`portal_brand.request_look`). Nur Name, Farbe, Logo.
    """
    from .portal_brand import request_look

    return {**overview(), "portal": request_look(request)}


@router.get("/company/{company_id}", auth=None)
def company_logo(request, company_id: str):
    """Das Logo eines Unternehmens fuers Portal - ein Bild, das nie als Seite laeuft (`nosniff`, `sandbox`)."""
    import uuid

    from .models import Company
    from .portal_brand import MIME, logo_path

    try:
        company = Company.objects.filter(pk=uuid.UUID(str(company_id))).first()
    except ValueError:
        company = None
    path = logo_path(company) if company is not None else None
    if path is None or path.suffix[1:] not in MIME:
        raise Http404
    response = FileResponse(path.open("rb"), content_type=MIME[path.suffix[1:]])
    # Die Adresse traegt den Stand (`?v=`) - ein neues Logo hat einen neuen Dateinamen.
    response["Cache-Control"] = "public, max-age=31536000, immutable"
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox"
    response["Content-Disposition"] = "inline"
    return response


@router.get("/file/{slot}", auth=None)
def brand_file(request, slot: str):
    index = read_index()
    if slot not in SLOTS or slot not in index:
        raise Http404
    path = brand_dir() / index[slot]["file"]
    if not path.is_file():
        raise Http404
    response = FileResponse(path.open("rb"), content_type=index[slot]["mime"])
    # Die Adresse traegt die Version - ein neues Bild hat eine neue Adresse.
    response["Cache-Control"] = "public, max-age=31536000, immutable"
    response["X-Content-Type-Options"] = "nosniff"
    return response


@router.put("/options")
def set_options(request, body: dict = Body(...)):
    require_admin(request)
    index = read_index()
    options = index.get("options") if isinstance(index.get("options"), dict) else {}
    for key in OPTIONS:
        if key in body:
            options[key] = bool(body[key])
    index["options"] = options
    write_index(index)
    return overview()


@router.put("/theme")
def set_theme(request, body: dict = Body(...)):
    """Das Design eines Admins als Vorgabe fuer alle - `{"theme": null}` entfernt sie."""
    require_admin(request)
    theme = body.get("theme")
    index = read_index()
    if theme is None:
        index.pop("theme", None)
    else:
        if not isinstance(theme, dict) or len(json.dumps(theme)) > 64 * 1024:
            raise HttpError(400, tr("Das Design ist kein Objekt oder zu gross."))
        clean = {}
        for part in ("base", "light", "dark"):
            tokens = theme.get(part) or {}
            if not isinstance(tokens, dict):
                raise HttpError(400, tr("'{part}' muss ein Objekt sein.", part=part))
            clean[part] = {str(k): str(v) for k, v in tokens.items()}
        clean["css"] = str(theme.get("css") or "")
        index["theme"] = clean
    write_index(index)
    return overview()


@router.post("/{slot}")
@upload_limit(max([MAX_BYTES, *LIMITS.values()]))
def upload_brand(request, slot: str, file: UploadedFile = File(...)):
    require_admin(request)
    if slot not in SLOTS:
        raise HttpError(404, tr("Unbekannter Platz für ein Logo."))
    limit = LIMITS.get(slot, MAX_BYTES)
    too_big = tr("Das Bild ist größer als {mb} MB.", mb=limit // (1024 * 1024))
    if (file.size or 0) > limit:
        raise HttpError(400, too_big)
    data = file.read(limit + 1)
    if len(data) > limit:
        raise HttpError(400, too_big)
    kind = detect(data[:16])
    if kind is None:
        raise HttpError(400, tr("Nur PNG, JPEG oder WebP."))
    ext, mime = kind
    folder = brand_dir()
    folder.mkdir(parents=True, exist_ok=True)
    index = read_index()
    old = index.get(slot)
    name = f"{slot}.{ext}"
    (folder / name).write_bytes(data)
    if old and old.get("file") != name:
        (folder / old["file"]).unlink(missing_ok=True)
    index[slot] = {"file": name, "mime": mime, "version": hashlib.sha256(data).hexdigest()[:10]}
    write_index(index)
    return overview()


@router.delete("/{slot}")
def reset_brand(request, slot: str):
    """Zurück auf das Logo des Produkts."""
    require_admin(request)
    if slot not in SLOTS:
        raise HttpError(404, tr("Unbekannter Platz für ein Logo."))
    index = read_index()
    entry = index.pop(slot, None)
    if entry:
        (brand_dir() / entry["file"]).unlink(missing_ok=True)
        write_index(index)
    return overview()
