"""
Zusatzfelder des Core an Projekten (Core 1.3.4): angemeldet, in `/api/db` als `x_…` mit Filter,
Pflicht auf den Wegen des Teams (`/api/db`, MCP) - nicht beim Projekt „Support“, das ein Ticket
von selbst anlegt (`support_project`), und nicht bei Uebernahmen.
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.platform.models import CustomFieldValue
from core.backend.registry import MCP_TOOLS, McpToolError

from .models import Project, support_project


@pytest.fixture
def admin(client, db):
    user = get_user_model().objects.create_user("chefin", password="Richtig-2026-x", is_staff=True)
    assert client.login(username="chefin", password="Richtig-2026-x")
    return user


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


@pytest.fixture
def felder(client, admin):
    for spec in ({"name": "x_budget", "kind": "number", "required": True},
                 {"name": "x_art", "kind": "choice", "options": {"choices": [{"value": "web", "label_de": "Web"},
                                                                            {"value": "app", "label_de": "App"}]}}):
        response = post(client, "/api/custom-fields", {"table": "projekte_projects", "label_de": spec["name"], **spec})
        assert response.status_code == 200, response.content
    return admin


def test_projekte_sind_anpassbar(client, admin):
    tables = {t["name"]: t for t in client.get("/api/custom-fields").json()["tables"]}
    assert tables["projekte_projects"]["row_href"] == "/projekte/projekt/{id}"
    assert "projekte_tasks" not in tables


def test_werte_filter_und_pflicht_ueber_die_api(client, felder):
    assert post(client, "/api/db/projekte_projects", {"name": "Ohne"}).status_code == 400
    assert post(client, "/api/db/projekte_projects", {"name": "Falsch", "x_budget": 1, "x_art": "print"}
                ).status_code == 400
    shop = post(client, "/api/db/projekte_projects", {"name": "Shop", "x_budget": 5000, "x_art": "web"}).json()[0]
    post(client, "/api/db/projekte_projects", {"name": "App", "x_budget": 9000, "x_art": "app"})
    assert (shop["x_budget"], shop["x_art"]) == (5000, "web")
    names = lambda query: [p["name"] for p in client.get(f"/api/db/projekte_projects?{query}").json()]  # noqa: E731
    assert names("x_art=in.(web)") == ["Shop"]
    assert names("x_budget=gte.6000") == ["App"]


def test_mcp_mit_custom(felder):
    create = MCP_TOOLS["projekte_create"].handler
    with pytest.raises(McpToolError, match="x_budget"):
        create(felder, {"name": "Ohne"})
    assert not Project.objects.exists()
    neu = create(felder, {"name": "Mit", "custom": {"x_budget": "1200,50", "x_art": "app"}})
    assert neu["custom"] == {"x_budget": 1200.5, "x_art": "app"}
    assert MCP_TOOLS["projekte_get"].handler(felder, {"project_id": neu["id"]})["custom"]["x_art"] == "app"


def test_support_projekt_entsteht_ohne_pflichtfeld(felder):
    """Ein Ticket legt das Projekt „Support“ von selbst an - das darf kein Pflichtfeld aufhalten."""
    firma = apps.get_model("crm", "Organization").objects.create(user=felder, name="Acme")
    project = support_project(firma.id)
    assert project.support and not CustomFieldValue.objects.exists()
