"""
Die Seite „Sicherungen“: die Borg-Sicherung von Libre Workspace in der WebSuite.

Die Arbeit macht die Erweiterung auf dem Server (``server/websuite/api/backup.py``).
Hier wird entschieden, wer darf - nur Administratoren, und wer in eine Sicherung
hineinsieht, muss sich vorher frisch angemeldet haben (``require_recent_login``,
15 Minuten). Jeder Zugriff steht im Protokoll (``BackupAccess``).

Fehler der Erweiterung kommen mit ihrem ``code`` an (``locked``, ``not_configured``,
``unreachable`` …) - die Seite übersetzt ihn.
"""

from urllib.parse import urlencode

from django.http import JsonResponse, StreamingHttpResponse
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import fresh_until, is_fresh, require_recent_login

from . import client
from .models import BackupAccess
from core.backend.i18n import tr

router = Router(auth=django_auth)

#: Was beim Herunterladen von der Erweiterung an den Browser geht.
PASS_HEADERS = ("Content-Type", "Content-Length", "Content-Disposition")


def _staff(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das darf nur ein Administrator."))


def _content(request) -> None:
    """In eine Sicherung hineinsehen: Administrator und frisch angemeldet."""
    _staff(request)
    require_recent_login(request)


def _log(request, action: str, archive: str = "", path: str = "", detail: str = "") -> None:
    BackupAccess.objects.create(user=request.user, username=request.user.get_username(), action=action,
                                archive=archive[:200], path=path[:1000], detail=detail[:1000])


def _relay(response):
    """Die Antwort der Erweiterung, wie sie ist - Fehler mit ``code`` und ``detail`` obenauf.

    Kein JSON (Absturz, Proxy-Fehlerseite): der Text bleibt draussen, er kann Pfade
    und Ablaufspuren des Servers enthalten.
    """
    try:
        body = response.json()
    except ValueError:
        return JsonResponse({"detail": tr("Libre Workspace hat keine lesbare Antwort geschickt.")}, status=502)
    if response.status_code >= 400 and isinstance(body, dict) and isinstance(body.get("error"), dict):
        error = body["error"]
        body = {"detail": error.get("detail") or error.get("code"), "code": error.get("code", "")}
    return JsonResponse(body, status=response.status_code, safe=False)


def _forward(method: str, path: str, *, query: dict | None = None, body: dict | None = None, timeout: float = 60):
    import json

    try:
        return client.forward(method, f"backups/{path}", query=urlencode(query or {}),
                              body=json.dumps(body).encode() if body is not None else b"",
                              content_type="application/json" if body is not None else "", timeout=timeout)
    except client.ExtensionError as exc:
        raise HttpError(exc.status, str(exc)) from exc


@router.get("")
def overview(request):
    _staff(request)
    response = _forward("GET", "")
    if response.status_code >= 400:
        return _relay(response)
    data = response.json()
    data["fresh"] = is_fresh(request)
    data["fresh_until"] = fresh_until(request)
    return data


@router.post("/run")
def run(request):
    _staff(request)
    response = _forward("POST", "run/")
    if response.status_code < 400:
        _log(request, BackupAccess.RUN)
    return _relay(response)


@router.get("/archives")
def archives(request, fresh: bool = False):
    _staff(request)
    return _relay(_forward("GET", "archives/", query={"fresh": "1"} if fresh else None, timeout=110))


@router.get("/browse")
def browse(request, archive: str, path: str = ""):
    _content(request)
    # Beim ersten Öffnen hängt die Erweiterung die Sicherung ein - das kann dauern.
    response = _forward("GET", "browse/", query={"archive": archive, "path": path}, timeout=110)
    if response.status_code < 400 and not path:
        _log(request, BackupAccess.OPEN, archive)
    return _relay(response)


@router.get("/search")
def search(request, archive: str, q: str):
    _content(request)
    response = _forward("GET", "search/", query={"archive": archive, "q": q}, timeout=110)
    if response.status_code < 400:
        _log(request, BackupAccess.SEARCH, archive, detail=q)
    return _relay(response)


@router.get("/file")
def file(request, archive: str, path: str):
    """Eine Datei (oder ein Ordner als ZIP) - durchgereicht, auch wenn sie gross ist."""
    _content(request)
    try:
        upstream, chunks = client.stream("backups/file/", query=urlencode({"archive": archive, "path": path}))
    except client.ExtensionError as exc:
        raise HttpError(exc.status, str(exc)) from exc
    if upstream.status_code >= 400:
        upstream.read()
        chunks.close()
        return _relay(upstream)
    _log(request, BackupAccess.DOWNLOAD, archive, path)
    response = StreamingHttpResponse(chunks)
    for name in PASS_HEADERS:
        if name in upstream.headers:
            response[name] = upstream.headers[name]
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "no-store"
    return response


@router.post("/restore")
def restore(request, body: dict = Body(...)):
    _content(request)
    archive, path = str(body.get("archive", "")), str(body.get("path", ""))
    response = _forward("POST", "restore/", body={"archive": archive, "path": path})
    if response.status_code < 400:
        _log(request, BackupAccess.RESTORE, archive, path, detail=response.json().get("target", ""))
    return _relay(response)


@router.get("/restore/{job}")
def restore_status(request, job: str):
    _staff(request)
    return _relay(_forward("GET", f"restore/{job}/"))


@router.post("/close")
def close(request):
    _staff(request)
    return _relay(_forward("POST", "close/"))


@router.get("/log")
def log(request):
    _staff(request)
    return {"entries": [
        {"at": e.at.isoformat(), "user": e.username, "action": e.action, "archive": e.archive, "path": e.path,
         "detail": e.detail}
        for e in BackupAccess.objects.all()[:200]
    ]}
