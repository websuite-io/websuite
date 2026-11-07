"""Grenzen fuer Uploads: an der Laenge der Anfrage, bevor Django sie liest - und an jedem Endpunkt mit Dateien."""

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory
from ninja.errors import HttpError
from ninja.params.models import FileModel

from core.backend.platform import uploads

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


def _file_operations():
    from core.backend.platform.api import api

    for prefix, router in api._routers:
        for path, view in router.path_operations.items():
            for operation in view.operations:
                if any(issubclass(model, FileModel) for model in operation.models):
                    yield ("/api" + prefix + path).replace("//", "/"), operation


def test_jeder_endpunkt_mit_dateien_hat_eine_grenze(db):
    found = list(_file_operations())
    assert len(found) >= 8, found
    ohne = sorted(route for route, operation in found if not hasattr(operation.run, "upload_limit"))
    assert not ohne, f"Diese Endpunkte nehmen Dateien ohne upload_limit (core/backend/platform/uploads.py): {ohne}"


def test_laenge_der_anfrage():
    factory = RequestFactory()
    request = factory.post("/x", data=b"", content_type="application/octet-stream")
    request.META["CONTENT_LENGTH"] = str(5 * uploads.MB)
    with pytest.raises(HttpError) as error:
        uploads.check_request_size(request, 2 * uploads.MB)
    assert error.value.status_code == 413
    uploads.check_request_size(request, 4 * uploads.MB)  # plus Formular
    request.META["CONTENT_LENGTH"] = "kaputt"
    assert uploads.request_length(request) == 0
    # Mehr als die Grenze von Caddy geht nie, auch wenn ein Endpunkt mehr sagt.
    request.META["CONTENT_LENGTH"] = str(uploads.MAX_REQUEST_BYTES + 2 * uploads.MB)
    assert uploads.is_too_large(request, 10 * uploads.MAX_REQUEST_BYTES)


def test_zu_gross_scheitert_bevor_django_liest(client, db, settings):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    # Der Rumpf ist klein, die Laenge behauptet 3 GB: ohne Grenze liest Django - und scheitert anders.
    response = client.post("/api/auth/avatar", {"file": SimpleUploadedFile("bild.png", PNG)},
                           CONTENT_LENGTH=str(3 * 1024 * uploads.MB))
    assert response.status_code == 413
    assert "MB" in response.json()["detail"]
    assert not (settings.DATA_DIR / "avatars").exists()
    ok = client.post("/api/auth/avatar", {"file": SimpleUploadedFile("bild.png", PNG)})
    assert ok.status_code == 200, ok.content


def test_ohne_anmeldung_ebenso_413(client, db):
    response = client.post("/api/modules/install", {"file": SimpleUploadedFile("p.zip", b"PK")},
                           CONTENT_LENGTH=str(500 * uploads.MB))
    assert response.status_code == 413


def test_caddy_begrenzt_den_rumpf():
    from pathlib import Path

    text = (Path(uploads.__file__).resolve().parents[2] / "deploy" / "linux" / "Caddyfile.snippet").read_text()
    block = text.split("request_body {", 1)[1].split("}", 1)[0]
    size = int(block.split("max_size", 1)[1].split("MiB", 1)[0])
    assert uploads.MAX_REQUEST_BYTES + uploads.FORM_OVERHEAD <= size * uploads.MB <= 2200 * uploads.MB


def test_zwischenspeicher_unter_data_dir():
    from django.conf import settings as django_settings
    from pathlib import Path

    folder = Path(django_settings.FILE_UPLOAD_TEMP_DIR)
    assert folder.is_dir() and folder.parent.parent == Path(django_settings.MEDIA_ROOT).parent


def test_zwischenspeicher_wird_nach_einem_tag_geleert(settings, tmp_path):
    import os
    import time

    settings.FILE_UPLOAD_TEMP_DIR = str(tmp_path / "uploads")
    os.makedirs(settings.FILE_UPLOAD_TEMP_DIR)
    old, new = tmp_path / "uploads" / "alt.upload", tmp_path / "uploads" / "neu.upload"
    old.write_bytes(b"x")
    new.write_bytes(b"y")
    outside = tmp_path / "draussen.txt"
    outside.write_bytes(b"z")
    (tmp_path / "uploads" / "link").symlink_to(outside)
    day_ago = time.time() - uploads.TEMP_MAX_AGE - 60
    os.utime(old, (day_ago, day_ago))
    os.utime(outside, (day_ago, day_ago))
    assert uploads.cleanup_temp() == "Entfernt 1"
    assert not old.exists() and new.exists() and outside.exists()
