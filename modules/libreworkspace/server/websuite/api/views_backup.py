"""Die Sicherung für die Seite „Sicherungen“ der WebSuite - siehe ``backup.py``.

Nur für Administratoren. Die Erweiterung handelt als Administrator von Libre
Workspace; wer was darf, prüft die WebSuite vor jedem Aufruf (Administrator,
frische Anmeldung, Protokoll). Hier wird es trotzdem noch einmal geprüft.
"""

import os
import zipfile
from pathlib import Path

from django.http import FileResponse, StreamingHttpResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

import idm.permissions

from . import backup
from .errors import error_response


def _guard(request):
    if not idm.permissions.is_system_admin(request.user):
        return error_response("permission_denied", "Nur für Administratoren.", status=403)
    return None


def _fail(exc: backup.BackupError):
    return error_response(exc.code, exc.detail, status=exc.status)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def overview(request):
    if (refused := _guard(request)) is not None:
        return refused
    try:
        return Response(backup.overview())
    except backup.BackupError as exc:
        return _fail(exc)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def run(request):
    if (refused := _guard(request)) is not None:
        return refused
    try:
        backup.start_backup()
    except backup.BackupError as exc:
        return _fail(exc)
    return Response({"started": True}, status=202)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def archives(request):
    if (refused := _guard(request)) is not None:
        return refused
    try:
        return Response({"archives": backup.archives(fresh=request.GET.get("fresh") == "1")})
    except backup.BackupError as exc:
        return _fail(exc)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def browse(request):
    if (refused := _guard(request)) is not None:
        return refused
    try:
        return Response(backup.browse(request.GET.get("archive", ""), request.GET.get("path", "")))
    except backup.BackupError as exc:
        return _fail(exc)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def search(request):
    if (refused := _guard(request)) is not None:
        return refused
    try:
        return Response(backup.search(request.GET.get("archive", ""), request.GET.get("q", "")))
    except backup.BackupError as exc:
        return _fail(exc)


class _Sink:
    """Was ``zipfile`` schreibt, sammelt sich hier, bis der Generator es abholt."""

    def __init__(self):
        self.chunks: list[bytes] = []
        self.offset = 0

    def write(self, data):
        self.chunks.append(bytes(data))
        self.offset += len(data)
        return len(data)

    def tell(self):
        return self.offset

    def flush(self):
        pass

    def take(self) -> bytes:
        data, self.chunks = b"".join(self.chunks), []
        return data


def _zip_stream(folder: Path):
    """Ein Ordner als ZIP, Stück für Stück - ohne Zwischendatei, auch für große Ordner."""
    sink = _Sink()
    with zipfile.ZipFile(sink, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
        for root, dirs, files in os.walk(folder, followlinks=False):
            dirs.sort()
            for name in sorted(files):
                path = Path(root) / name
                if path.is_symlink() or not path.is_file():
                    continue
                info = zipfile.ZipInfo.from_file(path, arcname=str(Path(folder.name) / path.relative_to(folder)))
                with path.open("rb") as source, archive.open(info, "w", force_zip64=True) as target:
                    while chunk := source.read(1024 * 1024):
                        target.write(chunk)
                        if data := sink.take():
                            yield data
                if data := sink.take():
                    yield data
    if data := sink.take():
        yield data


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def file(request):
    if (refused := _guard(request)) is not None:
        return refused
    try:
        target = backup.open_file(request.GET.get("archive", ""), request.GET.get("path", ""))
    except backup.BackupError as exc:
        return _fail(exc)
    if target.is_dir():
        response = StreamingHttpResponse(_zip_stream(target), content_type="application/zip")
        response["Content-Disposition"] = f'attachment; filename="{target.name}.zip"'
        return response
    response = FileResponse(target.open("rb"), as_attachment=True, filename=target.name)
    response["X-Content-Type-Options"] = "nosniff"
    return response


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def restore(request):
    if (refused := _guard(request)) is not None:
        return refused
    try:
        return Response(backup.start_restore(request.data.get("archive", ""), request.data.get("path", "")), status=202)
    except backup.BackupError as exc:
        return _fail(exc)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def restore_status(request, job: str):
    if (refused := _guard(request)) is not None:
        return refused
    try:
        return Response(backup.restore_status(job))
    except backup.BackupError as exc:
        return _fail(exc)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def close(request):
    if (refused := _guard(request)) is not None:
        return refused
    return Response({"unmounted": backup.unmount()})
