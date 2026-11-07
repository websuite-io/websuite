"""
Grenzen fuer Uploads - an der Laenge der Anfrage, **bevor** Django sie liest.

Ein `File(...)`-Parameter laesst django-ninja das ganze Formular empfangen (und Django es auf die
Platte schreiben), bevor der Endpunkt seine Grenze pruefen kann; auch die CSRF-Pruefung liest das
Formular. Darum prueft `upload_limit` als Huelle um die Operation - vor Anmeldung, CSRF und
Parametern - und antwortet mit 413, ohne einen Byte des Rumpfs zu lesen.

    from core.backend.platform.uploads import upload_limit

    @router.post("/logo")
    @upload_limit(2 * 1024 * 1024)
    def upload_logo(request, file: UploadedFile = File(...)): ...

`max_bytes` ist das, was die Dateien zusammen tragen duerfen; Grenzen und Kopfzeilen des Formulars
(`FORM_OVERHEAD`) kommen dazu. Haengt die Grenze an Einstellungen, nimmt `upload_limit` eine Funktion
(`lambda request: …`). Wer `request.FILES` selbst liest, nimmt `check_request_size`.

Die Grenze des Endpunkts ersetzt nicht die je Datei (Inhalt lesen mit `read(limit + 1)`) - sie
verhindert nur, dass eine viel zu grosse Anfrage ueberhaupt gelesen wird. Darueber steht die Grenze
von Caddy (`request_body`, `MAX_REQUEST_BYTES`).
"""

from __future__ import annotations

from functools import wraps
from typing import Callable

from django.http import JsonResponse
from ninja.decorators import decorate_view
from ninja.errors import HttpError

from core.backend.i18n import tr

MB = 1024 * 1024
#: So viel mehr als die Dateien darf eine Anfrage tragen (Grenzen und Felder des Formulars).
FORM_OVERHEAD = 1 * MB
#: Die groesste Anfrage, die ueberhaupt durchgeht - Caddy schneidet knapp darueber ab
#: (`request_body` in `core/deploy/linux/Caddyfile.snippet` und im Caddyfile des Produkts).
MAX_REQUEST_BYTES = 2048 * MB

Limit = int | Callable[[object], int]


def request_length(request) -> int:
    """Die angekuendigte Laenge des Rumpfs; ohne (oder kaputt) 0 - Django liest dann auch nichts."""
    try:
        return max(int(request.META.get("CONTENT_LENGTH") or 0), 0)
    except (TypeError, ValueError):
        return 0


def too_large_message(max_bytes: int) -> str:
    return tr("Zu gross (höchstens {mb} MB).", mb=max(max_bytes // MB, 1))


def is_too_large(request, max_bytes: int) -> bool:
    return request_length(request) > min(max_bytes, MAX_REQUEST_BYTES) + FORM_OVERHEAD


def check_request_size(request, max_bytes: int) -> None:
    """413, wenn die Anfrage mehr als `max_bytes` (plus Formular) traegt - vor `request.FILES`."""
    if is_too_large(request, max_bytes):
        raise HttpError(413, too_large_message(max_bytes))


def upload_limit(max_bytes: Limit):
    """Huelle fuer einen ninja-Endpunkt mit Dateien: 413 vor dem Einlesen (unter `@router.post`)."""

    def wrap(run):
        @wraps(run)
        def guarded(request, *args, **kwargs):
            limit = max_bytes(request) if callable(max_bytes) else max_bytes
            if is_too_large(request, limit):
                return JsonResponse({"detail": too_large_message(limit)}, status=413)
            return run(request, *args, **kwargs)

        guarded.upload_limit = max_bytes  # fuer den Vertrag: jeder Endpunkt mit Dateien hat eine Grenze
        return guarded

    return decorate_view(wrap)


#: So lange darf eine Datei im Zwischenspeicher der Uploads liegen (`FILE_UPLOAD_TEMP_DIR`).
TEMP_MAX_AGE = 24 * 60 * 60


def cleanup_temp(now: float | None = None) -> str:
    """
    Die Aufgabe `core.uploads.cleanup`: was im Zwischenspeicher der Uploads aelter als einen Tag ist, weg.
    Django loescht seine Dateien selbst, sobald die Anfrage endet - liegen bleibt nur, was ein
    abgebrochener Prozess zuruecklaesst. Nur Dateien direkt im Ordner, keinen Verweisen folgend.
    """
    import os
    import time

    from django.conf import settings

    folder = getattr(settings, "FILE_UPLOAD_TEMP_DIR", None)
    if not folder or not os.path.isdir(folder):
        return "Nichts zu tun."
    limit = (now or time.time()) - TEMP_MAX_AGE
    removed = 0
    with os.scandir(folder) as entries:
        for entry in entries:
            try:
                if entry.is_file(follow_symlinks=False) and entry.stat(follow_symlinks=False).st_mtime < limit:
                    os.unlink(entry.path)
                    removed += 1
            except OSError:
                continue
    return f"Entfernt {removed}" if removed else "Nichts zu tun."
