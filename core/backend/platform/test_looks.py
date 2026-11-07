"""Eigener Name und eigenes Symbol je App: lesen alle, aendern Admins, nur echte Bilder."""

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture
def admin(client, db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    client.login(username="chefin", password="geheim123")
    return client


def test_name_symbol_und_logo(admin):
    antwort = admin.put("/api/looks/crm", data={"label": "Kunden", "icon": "Users"}, content_type="application/json")
    assert antwort.json()["looks"]["crm"] == {"label": "Kunden", "icon": "Users", "image": ""}
    antwort = admin.post("/api/looks/crm/image", {"file": SimpleUploadedFile("logo.png", PNG, content_type="image/png")})
    bild = antwort.json()["looks"]["crm"]["image"]
    assert bild.startswith("/api/looks/crm/image?v=1")
    geladen = admin.get(bild)
    assert geladen.status_code == 200 and b"".join(geladen.streaming_content) == PNG
    # SVG oder Text wird abgelehnt - nur PNG, JPEG, WebP.
    falsch = admin.post("/api/looks/crm/image", {"file": SimpleUploadedFile("x.svg", b"<svg onload=alert(1)>", content_type="image/svg+xml")})
    assert falsch.status_code == 400
    assert admin.put("/api/looks/crm", data={"icon": "<script>"}, content_type="application/json").status_code == 400
    # Zuruecksetzen nimmt Name, Symbol und Bild weg.
    assert admin.delete("/api/looks/crm").json()["looks"] == {}
    assert admin.get(bild).status_code == 404


def test_lesen_alle_aendern_nur_admins(client, db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    assert client.get("/api/looks").json() == {"looks": {}}
    assert client.put("/api/looks/crm", data={"label": "X"}, content_type="application/json").status_code == 403
    assert client.put("/api/looks/..%2Fetc", data={"label": "X"}, content_type="application/json").status_code in (400, 403, 404)
