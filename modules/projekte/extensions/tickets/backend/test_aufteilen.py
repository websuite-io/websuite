"""
Aufteilen (Ticket 0.7) mit `projekte.tickets` (Projekt 1.0): das neue Ticket kommt in das Projekt, in
dem das alte jetzt steht - auch wenn es inzwischen verschoben wurde. Aus heisst aus.
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from .models import TicketLink

Project = apps.get_model("projekte", "Project")
Ticket = apps.get_model("tickets", "Ticket")
TicketEvent = apps.get_model("tickets", "TicketEvent")


@pytest.fixture
def lage(db):
    anna = get_user_model().objects.create_user("anna", password="geheim123")
    firma = apps.get_model("crm", "Organization").objects.create(user=anna, name="Acme")
    a = Project.objects.create(user=anna, name="A", organization=firma)
    b = Project.objects.create(user=anna, name="B", organization=firma)
    ticket = Ticket(user=anna, title="Drucker", organization=firma)
    ticket.project_id = str(a.pk)
    ticket.save()
    zweites = TicketEvent.objects.create(ticket=ticket, kind=TicketEvent.COMMENT, body="Und der Scanner.",
                                         public=True, from_customer=True, author_name="Eva")
    return {"anna": anna, "a": a, "b": b, "ticket": ticket, "zweites": zweites}


def aufteilen(client, lage):
    assert client.login(username="anna", password="geheim123")
    response = client.post("/api/tickets/split", content_type="application/json", data=json.dumps(
        {"ticket_id": str(lage["ticket"].pk), "event_ids": [str(lage["zweites"].pk)], "title": "Scanner"}))
    assert response.status_code == 200, response.content
    return Ticket.objects.get(pk=response.json()["target"])


def test_neues_ticket_im_selben_projekt(client, lage):
    neu = aufteilen(client, lage)
    assert TicketLink.objects.get(ticket=neu).project == lage["a"]
    assert neu.display_id.startswith(lage["a"].display_id)


def test_neues_ticket_folgt_dem_verschobenen(client, lage):
    """Das alte steht inzwischen in B (Nummer bleibt unter A) - das neue kommt nach B, nicht nach A."""
    TicketLink.objects.filter(ticket=lage["ticket"]).update(project=lage["b"])
    neu = aufteilen(client, lage)
    assert TicketLink.objects.get(ticket=neu).project == lage["b"]
    # Die Nummer nennt, woher das Anliegen kam - wie beim alten.
    assert neu.parent == lage["ticket"].parent


def test_aus_heisst_aus(client, lage, settings):
    from core.backend.registry.state import ModuleState, write_state

    TicketLink.objects.filter(ticket=lage["ticket"]).update(project=lage["b"])
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"projekte.tickets"})))
    try:
        neu = aufteilen(client, lage)
        assert not TicketLink.objects.filter(ticket=neu).exists()
    finally:
        write_state(settings.DATA_DIR, ModuleState(modules, frozenset()))
