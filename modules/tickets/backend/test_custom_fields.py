"""
Zusatzfelder des Core an Tickets (Core 1.3.4): angemeldet, in `/api/db` als `x_…` mit Filter und
Sortierung, Pflicht auf den Wegen des Teams (`/api/db`, MCP) - nicht auf den Wegen von aussen
(Portal, Formular der Webseite, Abgleich), die die Felder nicht kennen (`custom_fields.py`).
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.platform.models import CustomFieldValue
from core.backend.registry import MCP_TOOLS, McpToolError

from .models import Ticket, TicketForm


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def admin(client, db):
    user = get_user_model().objects.create_user("chefin", password="Richtig-2026-x", is_staff=True)
    assert client.login(username="chefin", password="Richtig-2026-x")
    return user


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


@pytest.fixture
def felder(client, admin):
    for spec in ({"name": "x_vertrag", "kind": "text", "required": True},
                 {"name": "x_aufwand", "kind": "number"},
                 {"name": "x_firma", "kind": "reference", "options": {"target": "crm_organizations"}}):
        response = post(client, "/api/custom-fields", {"table": "tickets_tickets", "label_de": spec["name"], **spec})
        assert response.status_code == 200, response.content
    return admin


@pytest.fixture
def firma(admin):
    return apps.get_model("crm", "Organization").objects.create(user=admin, name="Acme")


def test_tickets_sind_anpassbar(client, admin):
    tables = {t["name"]: t for t in client.get("/api/custom-fields").json()["tables"]}
    assert tables["tickets_tickets"]["row_href"] == "/tickets/ticket/{id}"
    assert tables["tickets_tickets"]["label"] == "tickets.title"
    assert "tickets_events" not in tables


def test_werte_filter_und_pflicht_ueber_die_api(client, felder, firma):
    assert post(client, "/api/db/tickets_tickets", {"title": "Ohne"}).status_code == 400
    eins = post(client, "/api/db/tickets_tickets", {"title": "Eins", "x_vertrag": "V-1", "x_aufwand": 3,
                                                    "x_firma": str(firma.id)}).json()[0]
    post(client, "/api/db/tickets_tickets", {"title": "Zwei", "x_vertrag": "V-2", "x_aufwand": 8})
    assert (eins["x_vertrag"], eins["x_aufwand"], eins["x_firma"]) == ("V-1", 3, str(firma.id))
    titles = lambda query: [t["title"] for t in client.get(f"/api/db/tickets_tickets?{query}").json()]  # noqa: E731
    assert titles("x_aufwand=gt.5") == ["Zwei"]
    assert titles("x_firma=eq.null") == ["Zwei"]
    assert titles("order=x_aufwand.desc") == ["Zwei", "Eins"]
    # Leeren eines Pflichtfelds geht nicht, Aendern schon.
    assert client.patch(f"/api/db/tickets_tickets?id=eq.{eins['id']}", data=json.dumps({"x_vertrag": ""}),
                        content_type="application/json").status_code == 400
    # Das Ticket geht in den Papierkorb, seine Werte bleiben fuer das Wiederherstellen (Core 1.3.8);
    # endgueltig geloescht gehen sie mit.
    client.delete(f"/api/db/tickets_tickets?id=eq.{eins['id']}")
    assert titles("") == ["Zwei"]
    assert CustomFieldValue.objects.filter(row_id=eins["id"]).count() == 3
    Ticket.all_objects.filter(pk=eins["id"]).hard_delete()
    assert CustomFieldValue.objects.filter(row_id=eins["id"]).count() == 0


def test_mcp_mit_custom(felder):
    create, update = MCP_TOOLS["tickets_create"].handler, MCP_TOOLS["tickets_update"].handler
    with pytest.raises(McpToolError, match="x_vertrag"):
        create(felder, {"title": "Ohne"})
    with pytest.raises(McpToolError, match="Zahl"):
        create(felder, {"title": "Falsch", "custom": {"x_vertrag": "V", "x_aufwand": "viel"}})
    assert not Ticket.objects.exists()
    neu = create(felder, {"title": "Mit", "custom": {"x_vertrag": "V-9", "x_aufwand": 2}})
    assert neu["custom"] == {"x_vertrag": "V-9", "x_aufwand": 2, "x_firma": None}
    assert update(felder, {"ticket_id": neu["id"], "custom": {"x_aufwand": 5}})["custom"]["x_aufwand"] == 5
    with pytest.raises(McpToolError, match="Pflichtfeld"):
        update(felder, {"ticket_id": neu["id"], "custom": {"x_vertrag": None}})
    assert MCP_TOOLS["tickets_get"].handler(felder, {"ticket_id": neu["id"]})["custom"]["x_vertrag"] == "V-9"


def test_portal_formular_und_abgleich_kennen_die_pflicht_nicht(client, felder, firma):
    from modules.tickets.public import create_customer_ticket, upsert_external_ticket

    portal = create_customer_ticket(firma.id, felder, "Aus dem Portal", "Hilfe")
    abgleich = upsert_external_ticket("deck", "17", organization_id=firma.id, title="Aus Deck", description="",
                                      status="open")
    form = TicketForm.objects.create(name="Support")
    client.logout()
    antwort = client.post(f"/api/tickets/hook/{form.token}", content_type="application/json", data=json.dumps(
        {"data": {"a": {"name": "E-Mail", "value": "max@neu.de"}, "b": {"name": "Nachricht", "value": "Rückruf"}}}))
    assert antwort.status_code == 200, antwort.content
    assert Ticket.objects.filter(pk__in=[portal["id"], abgleich["id"]]).count() == 2
    assert Ticket.objects.count() == 3
    assert not CustomFieldValue.objects.exists()  # angelegt ohne Wert - das Team traegt ihn nach
