"""Eigene Daten als ZIP (Kunden-Portal 1.0): nur Eigenes und Sichtbares, nie Internes; frisch, gebremst."""

import io
import json
import zipfile

import pytest
from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from core.backend.accounts.reauth import SESSION_KEY

from .test_attachments import PASSWORD, PNG, hochladen, kunde_anmelden, medien, post, welt  # noqa: F401


def export(client):
    return client.post("/api/portal/export")


def entries(response) -> dict:
    # Gestreamt (FileResponse aus dem Zwischenspeicher) - nie als ein Block im Speicher gebaut.
    assert response.streaming
    archive = zipfile.ZipFile(io.BytesIO(b"".join(response.streaming_content)))
    return {name: archive.read(name) for name in archive.namelist()}


def test_zip_mit_profil_anliegen_und_eigenen_dateien(client, welt):
    TicketEvent = apps.get_model("tickets", "TicketEvent")
    TicketEvent.objects.create(ticket=welt["eigenes"], user=welt["admin"], kind="comment", body="Interne Notiz XYZ")
    TicketEvent.objects.create(ticket=welt["eigenes"], user=welt["admin"], kind="comment", body="Antwort fuer Sie", public=True)
    team = Client()
    assert team.login(username="chefin", password=PASSWORD)
    hochladen(team, f"/api/tickets/{welt['eigenes'].id}/attachments", SimpleUploadedFile("vom-team.png", PNG))

    kunde = kunde_anmelden(client, welt)
    neu = post(kunde, "/api/portal/tickets", {"title": "Bildschirm"}).json()
    hochladen(kunde, f"/api/portal/tickets/{neu['id']}/attachments", SimpleUploadedFile("../../foto.png", PNG))

    response = export(kunde)
    assert response.status_code == 200, response.content
    assert response["Content-Type"] == "application/zip"
    assert response["X-Content-Type-Options"] == "nosniff" and response["Content-Security-Policy"] == "sandbox"
    files = entries(response)
    profil = json.loads(files["profil.json"])
    assert profil["username"] == "kunde" and profil["organization"] == "Acme"
    tickets = [name for name in files if name.startswith("anliegen/")]
    assert len(tickets) == 2
    text = b"".join(files[name] for name in tickets).decode()
    assert "Antwort fuer Sie" in text and "Interne Notiz XYZ" not in text and "Geheim" not in text
    uploads = [name for name in files if name.startswith("dateien/")]
    assert len(uploads) == 1 and uploads[0].endswith("-foto.png") and ".." not in uploads[0]
    # Was das Team hochlud, ist nicht „eigene Daten“ des Kunden.
    assert not any("vom-team" in name for name in files)


def test_nur_frisch_angemeldet(client, welt):
    kunde = kunde_anmelden(client, welt)
    session = kunde.session
    session[SESSION_KEY] = 0
    session.save()
    response = export(kunde)
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"


def test_gebremst(client, welt):
    kunde = kunde_anmelden(client, welt)
    for _ in range(3):
        assert export(kunde).status_code == 200
    assert export(kunde).status_code == 429


def test_nicht_fuer_das_team_und_nicht_ohne_anmeldung(client, welt):
    assert export(Client()).status_code in (401, 403)
    team = Client()
    assert team.login(username="chefin", password=PASSWORD)
    assert export(team).status_code == 403


def test_nicht_in_der_kundenansicht(client, welt):
    team = Client()
    assert team.login(username="chefin", password=PASSWORD)
    assert post(team, "/api/kundenportal/preview", {"organization_id": str(welt["acme"].id)}).status_code == 200
    assert export(team).status_code == 403


def test_grenze_gilt_fuer_alle_teile(client, welt, monkeypatch):
    from . import export as export_module

    kunde = kunde_anmelden(client, welt)
    neu = post(kunde, "/api/portal/tickets", {"title": "Bildschirm"}).json()
    hochladen(kunde, f"/api/portal/tickets/{neu['id']}/attachments", SimpleUploadedFile("foto.png", PNG))
    monkeypatch.setattr(export_module, "MAX_FILE_BYTES", len(PNG) - 1)
    budget = export_module.ExportBudget(5)
    assert budget.take(5) and not budget.take(1)
    files = entries(export(kunde))
    assert not any(name.startswith("dateien/") for name in files)
    assert "foto.png" in files["fehlt.txt"].decode()
