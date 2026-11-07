"""Anhänge im Portal (Kunden-Portal 0.4): der Kunde sieht und lädt nur, was er darf - nur über HTTP."""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from core.backend.database.actor import acting_as

PASSWORD = "ein-langes-Passwort-17"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
HTML = b"<html><script>alert(1)</script></html>"


@pytest.fixture(autouse=True)
def medien(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.USE_X_ACCEL_REDIRECT = False


def post(client, url, body=None):
    return client.post(url, data=json.dumps(body or {}), content_type="application/json")


@pytest.fixture
def welt(db):
    User = get_user_model()
    admin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True, first_name="Clara")
    Organization = apps.get_model("crm", "Organization")
    Ticket = apps.get_model("tickets", "Ticket")
    acme = Organization.objects.create(user=admin, name="Acme")
    fremd = Organization.objects.create(user=admin, name="Fremd GmbH")
    with acting_as(admin):
        eigenes = Ticket.objects.create(user=admin, title="Drucker", organization=acme)
        fremdes = Ticket.objects.create(user=admin, title="Geheim", organization=fremd)
    return {"admin": admin, "acme": acme, "eigenes": eigenes, "fremdes": fremdes}


@pytest.fixture
def team(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    return client


def kunde_anmelden(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    link = post(client, "/api/kundenportal/accounts", {"organization_id": str(welt["acme"].id),
                                                        "username": "kunde"}).json()["link"]
    client.logout()
    assert post(client, "/api/auth/link", {"secret": link.split("#", 1)[1]}).status_code == 200
    return client


def hochladen(client, url, *dateien, **felder):
    return client.post(url, {"files": list(dateien), **felder})


def test_der_kunde_sieht_nur_was_er_sehen_darf(client, welt):
    TicketEvent = apps.get_model("tickets", "TicketEvent")
    ticket = welt["eigenes"]
    notiz = TicketEvent.objects.create(ticket=ticket, user=welt["admin"], kind="comment", body="intern")
    antwort = TicketEvent.objects.create(ticket=ticket, user=welt["admin"], kind="comment", body="Hier", public=True)
    team = Client()
    assert team.login(username="chefin", password=PASSWORD)
    url = f"/api/tickets/{ticket.id}/attachments"
    geheim = hochladen(team, url, SimpleUploadedFile("intern.png", PNG), event_id=str(notiz.id)).json()[0]
    offen = hochladen(team, url, SimpleUploadedFile("anleitung.pdf", b"%PDF-1.4 x"), event_id=str(antwort.id)).json()[0]
    fremd = hochladen(team, f"/api/tickets/{welt['fremdes'].id}/attachments", SimpleUploadedFile("fremd.png", PNG)).json()[0]

    kunde = kunde_anmelden(client, welt)
    verlauf = kunde.get(f"/api/portal/tickets/{ticket.id}").json()["history"]
    namen = [a["name"] for e in verlauf for a in e["attachments"]]
    assert namen == ["anleitung.pdf"]
    assert kunde.get(f"/api/portal/attachments/{offen["id"]}").status_code == 200
    assert kunde.get(f"/api/portal/attachments/{offen["id"]}?download=true")["Content-Disposition"].startswith("attachment")
    # Interne Notiz und fremde Organisation: als gäbe es sie nicht. Die Team-Adresse ist ohnehin zu.
    assert kunde.get(f"/api/portal/attachments/{geheim["id"]}").status_code == 404
    assert kunde.get(f"/api/portal/attachments/{fremd["id"]}").status_code == 404
    assert kunde.get(f"/api/tickets/attachments/{offen["id"]}").status_code == 403


def test_anhang_eines_tickets_im_papierkorb_gibt_es_nicht(client, welt):
    """Liegt das Ticket im Papierkorb, sind auch seine Anhänge für den Kunden weg (Ticket 1.0)."""
    from modules.tickets.public import customer_uploads

    kunde = kunde_anmelden(client, welt)
    neu = post(kunde, "/api/portal/tickets", {"title": "Mit Foto", "description": "x"}).json()
    datei = hochladen(kunde, f"/api/portal/tickets/{neu['id']}/attachments", SimpleUploadedFile("foto.png", PNG)).json()[0]
    assert kunde.get(f"/api/portal/attachments/{datei['id']}").status_code == 200
    Ticket = apps.get_model("tickets", "Ticket")
    konto = get_user_model().objects.get(username="kunde")
    assert len(customer_uploads(welt["acme"].pk, konto)) == 1
    Ticket.objects.get(pk=neu["id"]).delete()
    assert kunde.get(f"/api/portal/attachments/{datei['id']}").status_code == 404
    assert customer_uploads(welt["acme"].pk, konto) == []


def test_der_kunde_haengt_an_sein_anliegen_und_seine_antwort(client, welt):
    kunde = kunde_anmelden(client, welt)
    neu = post(kunde, "/api/portal/tickets", {"title": "Bildschirm flackert"}).json()
    an_anliegen = hochladen(kunde, f"/api/portal/tickets/{neu['id']}/attachments", SimpleUploadedFile("foto.png", PNG))
    assert an_anliegen.status_code == 200, an_anliegen.content
    antwort = post(kunde, f"/api/portal/tickets/{neu['id']}/replies", {"body": "Noch ein Foto"}).json()
    an_antwort = hochladen(kunde, f"/api/portal/tickets/{neu['id']}/attachments",
                           SimpleUploadedFile("noch.png", PNG), event_id=antwort["id"])
    assert an_antwort.status_code == 200
    verlauf = kunde.get(f"/api/portal/tickets/{neu['id']}").json()["history"]
    assert [[a["name"] for a in e["attachments"]] for e in verlauf if e["attachments"]] == [["foto.png"], ["noch.png"]]
    # An fremde Anliegen und Einträge des Teams nicht.
    assert hochladen(kunde, f"/api/portal/tickets/{welt['fremdes'].id}/attachments",
                     SimpleUploadedFile("x.png", PNG)).status_code == 404


def test_zu_gross_scheitert_vor_dem_einlesen(client, welt):
    from modules.tickets.public import ATTACHMENT_REQUEST_BYTES

    kunde = kunde_anmelden(client, welt)
    neu = post(kunde, "/api/portal/tickets", {"title": "Riesig"}).json()
    huge = str(ATTACHMENT_REQUEST_BYTES + 2 * 1024 * 1024)
    response = kunde.post(f"/api/portal/tickets/{neu['id']}/attachments",
                          {"files": [SimpleUploadedFile("foto.png", PNG)]}, CONTENT_LENGTH=huge)
    assert response.status_code == 413
    team = Client()
    assert team.login(username="chefin", password=PASSWORD)
    response = team.post(f"/api/tickets/{neu['id']}/attachments",
                         {"files": [SimpleUploadedFile("foto.png", PNG)]}, CONTENT_LENGTH=huge)
    assert response.status_code == 413
    assert not apps.get_model("tickets", "TicketAttachment").objects.exists()


def test_anhang_downloads_sind_gebremst(client, welt, monkeypatch):
    from modules.kundenportal.backend import access

    monkeypatch.setattr(access, "DOWNLOADS_PER_HOUR", 2)
    kunde = kunde_anmelden(client, welt)
    for _ in range(2):
        assert kunde.get(f"/api/portal/attachments/{'0' * 32}").status_code == 404
    assert kunde.get(f"/api/portal/attachments/{'0' * 32}").status_code == 429


def test_schreiben_und_hochladen_gebremst(client, welt, monkeypatch):
    """Anliegen, Antworten und Uploads je Zugang gebremst, Dateien mit Grenze je Tag (Ticket 1.0)."""
    from modules.kundenportal.backend import access

    kunde = kunde_anmelden(client, welt)
    neu = post(kunde, "/api/portal/tickets", {"title": "Viel", "description": "x"}).json()
    url = f"/api/portal/tickets/{neu['id']}/attachments"
    monkeypatch.setattr(access, "UPLOAD_BYTES_PER_DAY", len(PNG) + 10)
    assert hochladen(kunde, url, SimpleUploadedFile("a.png", PNG)).status_code == 200
    assert hochladen(kunde, url, SimpleUploadedFile("b.png", PNG)).status_code == 429
    monkeypatch.setattr(access, "WRITES_PER_HOUR", 1)
    antworten = [post(kunde, f"/api/portal/tickets/{neu['id']}/replies", {"body": f"Hallo {i}"}).status_code
                 for i in range(2)]
    assert antworten[-1] == 429
