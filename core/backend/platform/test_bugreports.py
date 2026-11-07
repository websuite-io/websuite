"""„Fehler melden“: jeder meldet, nur Admins lesen, nur bekannte Angaben, Mail wenn eingestellt."""

import json

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile

from .models import BugReport

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / "media"


def login(client, name, staff=False):
    get_user_model().objects.create_user(name, password="geheim123", is_staff=staff)
    assert client.login(username=name, password="geheim123")
    return client


def melden(client, **extra):
    data = {"what": "Knopf tut nichts", "expected": "Speichern", "context": json.dumps(
        {"page": "/crm", "browser": "Firefox", "token": "geheim", "versions": {"core": "1.0.2"}})}
    data.update(extra)
    return client.post("/api/bugreports", data)


def test_melden_nur_bekannte_angaben(client, db):
    login(client, "anna")
    response = melden(client, screenshot=SimpleUploadedFile("bild.png", PNG))
    assert response.status_code == 200, response.content
    report = BugReport.objects.get()
    assert report.page == "/crm"
    assert "token" not in report.context
    assert report.screenshot
    assert client.get("/api/bugreports/mine").json()["reports"][0]["what"] == "Knopf tut nichts"


def test_nur_admins_lesen(client, db):
    login(client, "anna")
    melden(client)
    assert client.get("/api/bugreports").status_code == 403


def test_admin_liest_und_erledigt(client, db):
    login(client, "anna")
    melden(client)
    client.logout()
    login(client, "chef", staff=True)
    data = client.get("/api/bugreports").json()
    report = data["reports"][0]
    assert report["user"] == "anna"
    done = client.put(f"/api/bugreports/{report['id']}", data=json.dumps({"state": "done"}), content_type="application/json")
    assert done.json()["state"] == "done"


def test_mail_wenn_eingestellt(client, db, settings):
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    settings.MAIL_CONFIGURED = True
    login(client, "chef", staff=True)
    client.put("/api/bugreports/settings", data=json.dumps({"email": "support@example.org"}), content_type="application/json")
    assert melden(client).json()["delivered"] == "mail: ok"
    assert mail.outbox[0].to == ["support@example.org"]


def test_ohne_smtp_bleibt_sie_hier(client, db):
    login(client, "chef", staff=True)
    client.put("/api/bugreports/settings", data=json.dumps({"email": "support@example.org"}), content_type="application/json")
    assert melden(client).json()["delivered"] == "mail: kein SMTP-Server eingestellt"
    assert BugReport.objects.count() == 1


def test_kein_svg_als_bildschirmfoto(client, db):
    login(client, "anna")
    assert melden(client, screenshot=SimpleUploadedFile("x.png", b"<svg></svg>")).status_code == 400
