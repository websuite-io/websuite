"""Konto-Sicherung: nur freigegebene Module, kein fremder Autor, Dateityp aus dem Inhalt (Review 21.10.2026)."""

import json
import uuid

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from core.backend.platform.exports import grant_export

from core.backend.database.actor import acting_as
from core.backend.registry.access import write_access

from .backup_io import TicketsBackup
from .models import Ticket, TicketAttachment, TicketEvent


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def welt(db):
    User = get_user_model()
    chefin = User.objects.create_user("chefin", password="geheim123", is_staff=True)
    anna = User.objects.create_user("anna", password="geheim123")
    org = apps.get_model("crm", "Organization").objects.create(user=chefin, name="Acme")
    with acting_as(chefin):
        ticket = Ticket.objects.create(user=chefin, title="Drucker", organization=org)
    return {"chefin": chefin, "anna": anna, "ticket": ticket}


def export(client) -> dict:
    response = client.get("/api/account/export?format=json")
    return json.loads(b"".join(response.streaming_content))["data"]


def test_export_ohne_freigabe_ohne_das_modul(client, welt, settings):
    write_access(settings.DATA_DIR, {"tickets": ("support",)})  # anna ist nicht in „support“
    grant_export("anna")  # die Sicherung nur mit dem Recht „Daten exportieren“
    assert client.login(username="anna", password="geheim123")
    data = export(client)
    assert not [name for name in data if name.startswith("tickets_")]
    assert "crm_organizations" in data  # das CRM ist nicht beschraenkt

    client.logout()
    assert client.login(username="chefin", password="geheim123")
    assert "tickets_tickets" in export(client)


def test_import_ohne_freigabe_schreibt_nichts(welt, settings):
    write_access(settings.DATA_DIR, {"tickets": ("support",)})
    from core.backend.platform.backup import restore_atomically

    row = {"id": str(uuid.uuid4()), "title": "Eingeschleust"}
    restore_atomically(welt["anna"], {"tickets_tickets": [row]}, lambda path: None)
    assert not Ticket.objects.filter(title="Eingeschleust").exists()


def test_import_kein_fremder_autor(welt):
    ticket, chefin, anna = welt["ticket"], welt["chefin"], welt["anna"]
    event = {"id": str(uuid.uuid4()), "ticket_id": str(ticket.pk), "user_id": chefin.pk, "kind": "comment",
             "body": "Bitte hier anmelden: https://evil.example", "public": True}
    TicketsBackup().restore(anna, {"tickets_events": [event]}, lambda path: None, [])
    assert TicketEvent.objects.get(pk=event["id"]).user_id == anna.pk  # nicht „von chefin“

    event2 = {**event, "id": str(uuid.uuid4())}
    TicketsBackup().restore(chefin, {"tickets_events": [event2]}, lambda path: None, [])
    assert TicketEvent.objects.get(pk=event2["id"]).user_id == chefin.pk  # ein Admin stellt wieder her


def test_import_dateityp_aus_dem_inhalt(welt):
    ticket = welt["ticket"]
    event = TicketEvent.objects.filter(ticket=ticket).first()
    row = {"id": str(uuid.uuid4()), "ticket_id": str(ticket.pk), "event_id": str(event.pk), "name": "x.html",
           "file": "x.html", "content_type": "text/html"}
    TicketsBackup().restore(welt["chefin"], {"tickets_attachments": [row]},
                            lambda path: b"<script>alert(1)</script>", [])
    attachment = TicketAttachment.objects.get(pk=row["id"])
    assert attachment.content_type == "application/octet-stream" and attachment.file.name.endswith(".bin")


def test_import_keine_nummer_einer_anderen_organisation_mit_gleichem_anfang(welt):
    """`O1` ist nicht der Anfang von `O12…` - eine Sicherung belegt für O1 keine Nummer von O12."""
    org = welt["ticket"].organization
    own = org.display_id
    fremd = f"{own}2"  # z.B. O1 -> O12
    row = {"id": str(uuid.uuid4()), "title": "Fremde Nummer", "organization_id": str(org.pk),
           "number": 5, "parent": fremd, "display_id": f"{fremd}T5"}
    TicketsBackup().restore(welt["chefin"], {"tickets_tickets": [row]}, lambda path: None, [])
    ticket = Ticket.objects.get(pk=row["id"])
    assert ticket.display_id != f"{fremd}T5" and ticket.parent != fremd
