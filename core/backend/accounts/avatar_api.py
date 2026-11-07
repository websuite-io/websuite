"""
Das Profilbild eines Kontos (Core 1.3.2, gewünscht am 25.10.2026) - für jedes Konto, auch im Portal.

Gezeigt im Menü oben rechts, geändert unter Einstellungen → Konto bzw. auf der Kontoseite des
Portals. Nur das eigene Bild: hochladen, ansehen, entfernen. Fremde Bilder zeigt noch niemand.

- **Dateien:** `DATA_DIR/avatars/<id>.<png|jpg|webp>` - nicht unter `MEDIA_ROOT`, also nie über
  einen öffentlichen Pfad; ausgeliefert nur hier, nach der Anmeldung.
- **Prüfung am Inhalt**, nicht an Name oder Kopf (`brand_api.detect`): PNG, JPEG, WebP, kein SVG
  (Skript im Bild). Höchstens 2 MB.
- **Nur mit Sitzung:** `/api/auth/` steht in `SESSION_ONLY` - ein API-Schlüssel ändert kein Bild.
  Portal-Konten erreichen es (`portal_gate.AUTH_PATHS`).
"""

from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404
from ninja import File, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile
from core.backend.platform.uploads import upload_limit
from ninja.security import django_auth

from core.backend.i18n import tr
from core.backend.platform.brand_api import detect

router = Router(auth=django_auth)

MAX_BYTES = 2 * 1024 * 1024
MIME = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}


def avatar_dir() -> Path:
    return Path(settings.DATA_DIR) / "avatars"


def avatar_file(user) -> Path | None:
    """Das Bild des Kontos - oder None."""
    for ext in MIME:
        path = avatar_dir() / f"{int(user.pk)}.{ext}"
        if path.is_file():
            return path
    return None


def avatar_url(user) -> str | None:
    """Die Adresse für `/api/auth/me` - mit Stand, damit ein neues Bild eine neue Adresse hat."""
    path = avatar_file(user)
    return f"/api/auth/avatar?v={int(path.stat().st_mtime)}" if path else None


def remove(user) -> None:
    for ext in MIME:
        (avatar_dir() / f"{int(user.pk)}.{ext}").unlink(missing_ok=True)


@router.get("")
def get_avatar(request):
    path = avatar_file(request.user)
    if path is None:
        raise Http404
    response = FileResponse(path.open("rb"), content_type=MIME[path.suffix[1:]])
    # Privat: das Bild gehoert zum Konto; die Adresse traegt den Stand.
    response["Cache-Control"] = "private, max-age=31536000, immutable"
    response["X-Content-Type-Options"] = "nosniff"
    # Wie die Anhaenge: auch ein Bild, das zugleich HTML ist, laeuft nie als Seite mit Skript.
    response["Content-Security-Policy"] = "sandbox"
    response["Content-Disposition"] = "inline"
    return response


@router.post("")
@upload_limit(MAX_BYTES)
def upload_avatar(request, file: UploadedFile = File(...)):
    too_big = tr("Das Bild ist größer als {mb} MB.", mb=MAX_BYTES // (1024 * 1024))
    if (file.size or 0) > MAX_BYTES:
        raise HttpError(400, too_big)
    data = file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HttpError(400, too_big)
    kind = detect(data[:16])
    if kind is None or kind[0] not in MIME:
        raise HttpError(400, tr("Nur PNG, JPEG oder WebP."))
    folder = avatar_dir()
    folder.mkdir(parents=True, exist_ok=True)
    remove(request.user)
    target = folder / f"{int(request.user.pk)}.{kind[0]}"
    tmp = target.with_suffix(".tmp")
    tmp.write_bytes(data)
    tmp.replace(target)
    return {"avatar": avatar_url(request.user)}


@router.delete("")
def delete_avatar(request):
    remove(request.user)
    return {"avatar": None}


def on_user_deleted(sender, instance, **kwargs):
    """Mit dem Konto geht sein Bild - kein Foto einer geloeschten Person bleibt liegen (DSGVO)."""
    remove(instance)

