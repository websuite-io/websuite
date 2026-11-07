"""Das Logo in den Einstellungen: nur Admins, nur Rasterbilder, jeder darf es sehen."""

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    return client


def hoch(client, slot, data, name="logo.png"):
    return client.post(f"/api/brand/{slot}", {"file": SimpleUploadedFile(name, data)})


def test_ohne_eigenes_gilt_das_produkt(client, db):
    assert client.get("/api/brand").json() == {
        "logo_light": None, "logo_dark": None, "icon": None,
        "login_background": None, "login_background_dark": None,
        "dashboard_background": None, "dashboard_background_dark": None,
        "options": {"background_everywhere": False, "translucent": False},
        "theme": None,
        # Das Portal eines Unternehmens (Core 1.3.5, Stufe 4) - bei einem Unternehmen keines.
        "portal": None,
    }


def test_hochladen_und_ohne_anmeldung_sehen(admin, client):
    data = hoch(admin, "logo_light", PNG).json()
    assert data["logo_light"].startswith("/api/brand/file/logo_light?v=")
    admin.logout()
    response = client.get(data["logo_light"])
    assert response.status_code == 200 and response["Content-Type"] == "image/png"
    assert b"".join(response.streaming_content) == PNG


def test_kein_svg_auch_nicht_als_png_getarnt(admin):
    assert hoch(admin, "icon", SVG, "logo.png").status_code == 400
    assert hoch(admin, "icon", SVG, "logo.svg").status_code == 400


def test_zuruecksetzen(admin):
    hoch(admin, "logo_dark", PNG)
    assert admin.delete("/api/brand/logo_dark").json()["logo_dark"] is None
    assert admin.get("/api/brand/file/logo_dark").status_code == 404


def test_nur_admins(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    assert hoch(client, "icon", PNG).status_code == 403


def test_unbekannter_platz(admin):
    assert hoch(admin, "favicon", PNG).status_code == 404


def test_hintergrund_darf_groesser_sein(admin):
    gross = PNG + b"\x00" * (3 * 1024 * 1024)
    assert hoch(admin, "icon", gross).status_code == 400
    assert hoch(admin, "dashboard_background", gross).status_code == 200


def test_schalter_fuer_alle(admin, client):
    import json

    response = admin.put("/api/brand/options", data=json.dumps({"translucent": True, "fremd": 1}), content_type="application/json")
    assert response.json()["options"] == {"background_everywhere": False, "translucent": True}
    hoch(admin, "dashboard_background", PNG)  # Hochladen laesst die Schalter stehen
    assert admin.get("/api/brand").json()["options"]["translucent"] is True


def test_schalter_nur_admins(client, db):
    import json

    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    assert client.put("/api/brand/options", data=json.dumps({"translucent": True}), content_type="application/json").status_code == 403


def test_design_fuer_alle(admin):
    import json

    theme = {"base": {"radius": "0.75rem", "surface-opacity": "60%"}, "light": {"card": "oklch(1 0 0)"}, "dark": {}, "css": ""}
    data = admin.put("/api/brand/theme", data=json.dumps({"theme": theme}), content_type="application/json").json()
    assert data["theme"]["base"]["surface-opacity"] == "60%"
    data = admin.put("/api/brand/theme", data=json.dumps({"theme": None}), content_type="application/json").json()
    assert data["theme"] is None
    assert admin.put("/api/brand/theme", data=json.dumps({"theme": {"base": "x"}}), content_type="application/json").status_code == 400


def test_hintergrund_dunkel_eigenes(admin):
    data = hoch(admin, "login_background_dark", PNG).json()
    assert data["login_background_dark"].startswith("/api/brand/file/login_background_dark?v=")
    assert data["login_background"] is None
