"""
Verlauf je Feld und Papierkorb (Core 1.3.8) an Tickets: ein geloeschtes Ticket kommt zurueck, seine
Nummer bleibt vergeben, Verlauf und Anhaenge gehen mit in den Papierkorb, Abgleiche holen es nicht neu
herein, Zusammenfuehren loescht endgueltig - und der Verlauf kennt MCP.
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.database import trash
from core.backend.database.actor import acting_as
from core.backend.platform.models import FieldChange
from core.backend.registry import MCP_TOOLS

from .models import Ticket, TicketEvent

PASSWORD = "geheim123"


@pytest.fixture(autouse=True)
def ohne_projekte(settings):
    """Wie in `test_tickets.py`: die Nummer haengt an der Organisation (`O1T1`)."""
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"projekte.tickets"})))


@pytest.fixture
def anna(db, client):
    user = get_user_model().objects.create_user("anna", password=PASSWORD)
    assert client.login(username="anna", password=PASSWORD)
    return user


@pytest.fixture
def ticket(anna):
    firma = apps.get_model("crm", "Organization").objects.create(user=anna, name="Acme")
    with acting_as(anna):
        return Ticket.objects.create(user=anna, title="Drucker", organization=firma)


def test_ein_geloeschtes_ticket_kommt_zurueck(client, anna, ticket):
    assert TicketEvent.objects.filter(ticket=ticket).exists()
    assert client.delete(f"/api/db/tickets_tickets?id=eq.{ticket.pk}").json()["deleted"] == 1
    assert client.get("/api/db/tickets_tickets").json() == []
    # Verlauf und Anhaenge des Tickets folgen ihm aus der Sicht (`follows_ticket`).
    assert client.get("/api/db/tickets_events").json() == []
    rows = client.get("/api/trash/tickets_tickets").json()["rows"]
    assert [r["label"] for r in rows] == ["O1T1 Drucker"]
    response = client.post("/api/trash/tickets_tickets/restore", data=json.dumps({"ids": [str(ticket.pk)]}),
                           content_type="application/json")
    assert response.json() == {"restored": 1}
    assert [t["display_id"] for t in client.get("/api/db/tickets_tickets").json()] == ["O1T1"]
    assert len(client.get("/api/db/tickets_events").json()) >= 1
    actions = [e["action"] for e in client.get(f"/api/history/tickets_tickets/{ticket.pk}").json()["entries"]]
    assert actions[:2] == ["restored", "deleted"] and actions[-1] == "created"


def test_die_nummer_bleibt_vergeben(anna, ticket):
    ticket.delete()
    with acting_as(anna):
        neu = Ticket.objects.create(user=anna, title="Zwei", organization=ticket.organization)
    assert neu.display_id == "O1T2"
    trash.restore(Ticket, [ticket.pk])
    assert sorted(Ticket.objects.values_list("display_id", flat=True)) == ["O1T1", "O1T2"]


def test_mcp_aendert_mit_dem_weg_mcp(anna, ticket):
    # Wie `call_tool` im MCP-Server (`acting_as(key.user, via="mcp")`).
    with acting_as(anna, via="mcp"):
        MCP_TOOLS["tickets_update"].handler(anna, {"ticket_id": str(ticket.pk), "priority": "high", "title": "Toner"})
    entries = {e.field: e for e in FieldChange.objects.filter(table="tickets_tickets", row_id=str(ticket.pk),
                                                               action="changed")}
    assert (entries["title"].old, entries["title"].new, entries["title"].via) == ("Drucker", "Toner", "mcp")
    assert entries["priority"].actor_name == "anna"


def test_ein_abgleich_holt_ein_geloeschtes_ticket_nicht_neu_herein(anna, ticket):
    from modules.tickets.public import upsert_external_ticket

    Ticket.objects.filter(pk=ticket.pk).update(external_source="probe", external_id="7")
    ticket.delete()
    result = upsert_external_ticket("probe", "7", organization_id=ticket.organization_id, title="Neu",
                                    description="", status="open")
    assert result["skipped"] and Ticket.all_objects.filter(external_id="7").count() == 1
    assert Ticket.all_objects.get(pk=ticket.pk).title == "Drucker"


def test_zusammenfuehren_loescht_endgueltig(anna, ticket):
    from . import merge

    with acting_as(anna):
        ziel = Ticket.objects.create(user=anna, title="Ziel", organization=ticket.organization)
    merge.merge(ticket.pk, ziel.pk, anna)
    assert not Ticket.all_objects.filter(pk=ticket.pk).exists()


def test_endgueltig_loeschen_nimmt_verlauf_und_ereignisse_mit(anna, ticket):
    ticket.delete()
    assert TicketEvent.objects.filter(ticket_id=ticket.pk).exists()
    trash.purge(Ticket, [ticket.pk])
    assert not Ticket.all_objects.filter(pk=ticket.pk).exists()
    assert not TicketEvent.objects.filter(ticket_id=ticket.pk).exists()
    assert not FieldChange.objects.filter(table="tickets_tickets", row_id=str(ticket.pk)).exists()
