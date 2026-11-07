"""Anhänge an Tickets (Ticket 0.4, für Kunden-Portal 0.4): hochladen, Typ, Grenzen, Löschen, Sicherung."""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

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


def test_team_laedt_hoch_und_der_typ_kommt_vom_inhalt(team, welt):
    ticket = welt["eigenes"]
    antwort = hochladen(team, f"/api/tickets/{ticket.id}/attachments",
                        SimpleUploadedFile("bild.txt", PNG, content_type="text/plain"),
                        SimpleUploadedFile("seite.html", HTML, content_type="image/png"))
    assert antwort.status_code == 200, antwort.content
    bild, seite = antwort.json()
    # Am Inhalt erkannt - nicht an Name oder Angabe des Browsers.
    assert (bild["content_type"], seite["content_type"]) == ("image/png", "application/octet-stream")
    angezeigt = team.get(bild["url"])
    assert angezeigt["Content-Disposition"].startswith("inline") and b"".join(angezeigt.streaming_content) == PNG
    # HTML nie als Seite: nur als Download, mit nosniff.
    geladen = team.get(seite["url"])
    assert geladen["Content-Disposition"].startswith("attachment") and geladen["X-Content-Type-Options"] == "nosniff"
    assert geladen["Content-Security-Policy"] == "sandbox"
    assert len(team.get(f"/api/tickets/{ticket.id}/attachments").json()) == 2
    # Auf der Platte ohne gefaehrliche Endung - Caddy waehlt den Typ sonst nach ihr (Review 21.10.2026).
    Attachment = apps.get_model("tickets", "TicketAttachment")
    dateien = sorted(a.file.name.rsplit(".", 1)[-1] for a in Attachment.objects.all())
    assert dateien == ["bin", "txt"]  # seite.html → .bin, bild.txt bleibt


def test_x_accel_traegt_die_koepfe(team, welt, settings):
    """Im Betrieb liefert Caddy - die Koepfe muss es uebernehmen (`copy_response_headers`)."""
    settings.USE_X_ACCEL_REDIRECT = True
    ticket = welt["eigenes"]
    [seite] = hochladen(team, f"/api/tickets/{ticket.id}/attachments",
                        SimpleUploadedFile("x.svg", HTML, content_type="image/svg+xml")).json()
    antwort = team.get(seite["url"])
    assert antwort["X-Accel-Redirect"].endswith(".bin")
    assert antwort["Content-Type"] == "application/octet-stream" and antwort["Content-Security-Policy"] == "sandbox"


def test_grenzen(team, welt, monkeypatch):
    from . import attachments

    monkeypatch.setattr(attachments, "MAX_BYTES", 10)
    zu_gross = hochladen(team, f"/api/tickets/{welt['eigenes'].id}/attachments", SimpleUploadedFile("a.png", PNG))
    assert zu_gross.status_code == 400 and "zu gross" in zu_gross.json()["detail"]
    leer = hochladen(team, f"/api/tickets/{welt['eigenes'].id}/attachments", SimpleUploadedFile("a.txt", b""))
    assert leer.status_code == 400


def test_loeschen_raeumt_die_datei_weg(team, welt, django_capture_on_commit_callbacks):
    angehaengt = hochladen(team, f"/api/tickets/{welt['eigenes'].id}/attachments", SimpleUploadedFile("a.png", PNG)).json()[0]
    TicketAttachment = apps.get_model("tickets", "TicketAttachment")
    datei = TicketAttachment.objects.get(pk=angehaengt["id"]).file
    pfad = datei.path
    with django_capture_on_commit_callbacks(execute=True):
        assert team.delete(f"/api/tickets/attachments/{angehaengt['id']}").status_code == 200
    import os
    assert not os.path.exists(pfad)


def test_sicherung_hin_und_zurueck(team, welt):
    from core.backend.platform.backup import restore_atomically

    from .backup_io import TicketsBackup

    angehaengt = hochladen(team, f"/api/tickets/{welt['eigenes'].id}/attachments", SimpleUploadedFile("a.png", PNG)).json()[0]
    TicketAttachment = apps.get_model("tickets", "TicketAttachment")
    beitrag = TicketsBackup()
    dateien = {pfad: feld.read() for pfad, feld in beitrag.files(welt["admin"])}
    assert beitrag.file_stats(welt["admin"]) == (1, len(PNG))
    zeile = {"id": angehaengt["id"], "ticket_id": str(welt["eigenes"].id),
             "event_id": angehaengt["event_id"], "file": TicketAttachment.objects.get().file.name,
             "name": "a.png", "content_type": "image/png"}
    TicketAttachment.objects.all().delete()
    geschrieben: list = []
    ergebnis = beitrag.restore(welt["admin"], {"tickets_attachments": [zeile]}, lambda pfad: dateien.get(pfad), geschrieben)
    assert ergebnis["Anhänge"] == 1 and TicketAttachment.objects.get().file.read() == PNG and geschrieben
    assert restore_atomically  # derselbe Rahmen räumt `geschrieben` weg, wenn etwas scheitert
