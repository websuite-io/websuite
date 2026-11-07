"""Das Profilbild: nur Bilder, nur das eigene, nur mit Sitzung - auch für Portal-Konten."""

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from core.backend.platform.access import digest, new_secret
from core.backend.platform.models import ApiKey

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


def upload(client, data, name="bild.png", **extra):
    return client.post("/api/auth/avatar", {"file": SimpleUploadedFile(name, data)}, **extra)


def test_hochladen_zeigen_entfernen(client, anna):
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/auth/me").json()["avatar"] is None
    response = upload(client, PNG)
    assert response.status_code == 200, response.content
    url = response.json()["avatar"]
    assert url.startswith("/api/auth/avatar?v=") and client.get("/api/auth/me").json()["avatar"] == url
    bild = client.get(url)
    assert bild.status_code == 200 and bild["Content-Type"] == "image/png"
    assert bild["X-Content-Type-Options"] == "nosniff" and b"".join(bild.streaming_content) == PNG
    assert client.delete("/api/auth/avatar").json() == {"avatar": None}
    assert client.get("/api/auth/avatar").status_code == 404


def test_nur_bilder_am_inhalt_erkannt(client, anna):
    """Ein SVG (Skript im Bild) wird abgelehnt, auch wenn es .png heisst."""
    assert client.login(username="anna", password="geheim123")
    assert upload(client, SVG, "bild.png").status_code == 400
    assert upload(client, b"\x89PNG\r\n\x1a\n" + b"\x00" * (2 * 1024 * 1024)).status_code == 400
    assert client.get("/api/auth/avatar").status_code == 404


def test_jeder_sieht_nur_sein_eigenes(client, anna):
    get_user_model().objects.create_user("ben", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    upload(client, PNG)
    client.logout()
    assert client.login(username="ben", password="geheim123")
    assert client.get("/api/auth/avatar").status_code == 404


def test_ohne_anmeldung_und_mit_schluessel_nicht(client, anna):
    assert client.get("/api/auth/avatar").status_code == 401
    assert upload(client, PNG).status_code == 401
    secret = new_secret()
    ApiKey.objects.create(user=anna, name="skript", prefix=secret[:10], key_hash=digest(secret))
    assert upload(client, PNG, HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401


def test_ein_portal_konto_hat_auch_eines(client, db):
    from core.backend.platform.portal import create_portal_user

    create_portal_user(username="kai", email="kai@acme.test", password="ein-langes-Passwort-17",
                       module="kundenportal", subject="o1")
    assert client.login(username="kai", password="ein-langes-Passwort-17")
    assert upload(client, PNG).status_code == 200
    assert client.get("/api/auth/avatar").status_code == 200


def test_als_bild_ausgeliefert_mit_sandbox(client, anna):
    """Sicherheits-Review 25.10.2026: wie die Anhaenge mit `sandbox` - auch ein Bild, das zugleich
    HTML ist (Polyglot), wird nie als Seite mit Skript ausgefuehrt."""
    assert client.login(username="anna", password="geheim123")
    upload(client, PNG + b"<html><script>alert(1)</script></html>")
    assert client.get("/api/auth/avatar")["Content-Security-Policy"] == "sandbox"


def test_mit_dem_konto_geht_das_bild(client, anna):
    """Sicherheits-Review 25.10.2026: ein geloeschtes Konto hinterlaesst kein Foto (DSGVO)."""
    from core.backend.accounts.avatar_api import avatar_file

    assert client.login(username="anna", password="geheim123")
    upload(client, PNG)
    path = avatar_file(anna)
    assert path is not None
    anna.delete()
    assert not path.exists()
