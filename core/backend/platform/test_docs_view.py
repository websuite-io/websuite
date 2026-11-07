"""Die Doku unter /docs/: nur für Angemeldete, nur Dateien der Doku, einbettbar in die App."""

import pytest
from django.contrib.auth import get_user_model


@pytest.fixture
def doku(settings, tmp_path):
    root = tmp_path / "docs"
    (root / "module" / "crm").mkdir(parents=True)
    (root / "index.html").write_text("<h1>Start</h1>")
    (root / "module" / "crm" / "index.html").write_text("<h1>CRM</h1>")
    (tmp_path / "geheim.txt").write_text("nein")
    settings.DOCS_DIR = root
    return root


@pytest.fixture
def angemeldet(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    return client


def test_ohne_anmeldung_zur_anmeldung(client, db, doku):
    response = client.get("/docs/module/crm/")
    assert response.status_code == 302
    assert response["Location"].startswith("/login?next=")


def test_seite_und_ordner(angemeldet, doku):
    response = angemeldet.get("/docs/module/crm/")
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == b"<h1>CRM</h1>"
    assert response["X-Frame-Options"] == "SAMEORIGIN"
    assert angemeldet.get("/docs/module/crm")["Location"] == "/docs/module/crm/"
    assert angemeldet.get("/docs/").status_code == 200


def test_nichts_ausserhalb(angemeldet, doku):
    assert angemeldet.get("/docs/../geheim.txt").status_code == 404
    assert angemeldet.get("/docs/%2e%2e/geheim.txt").status_code == 404
    assert angemeldet.get("/docs/gibtsnicht.html").status_code == 404
