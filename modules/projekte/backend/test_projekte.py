"""Projekte 0.1: Kennungen, gemeinsame Sicht, Aufgaben, Sicherung, MCP."""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import IntegrityError

from core.backend.database.actor import acting_as
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.registry import MCP_TOOLS, McpToolError

from .models import Milestone, Project, Task


@pytest.fixture
def konten(db):
    User = get_user_model()
    return User.objects.create_user("anna", password="geheim123"), User.objects.create_user("ben", password="geheim123")


@pytest.fixture
def firma(konten):
    # Aus dem CRM nur über die App-Registry - importiert wird aus einem anderen Modul nichts.
    return apps.get_model("crm", "Organization").objects.create(user=konten[0], name="Acme")


def post(client, url, row):
    return client.post(url, data=json.dumps(row), content_type="application/json")


def test_kennung_nach_dem_id_schema(konten, firma):
    """`PR{n}` zaehlt ueber alle Projekte (Nummern Stufe 2), die Organisation steht davor."""
    anna, _ = konten
    eins = Project.objects.create(user=anna, name="Website", organization=firma)
    zwei = Project.objects.create(user=anna, name="Shop", organization=firma)
    andere = apps.get_model("crm", "Organization").objects.create(user=anna, name="Beta")
    drei = Project.objects.create(user=anna, name="App", organization=andere)
    ohne = Project.objects.create(user=anna, name="Intern")
    assert (eins.display_id, zwei.display_id) == (f"{firma.display_id}PR1", f"{firma.display_id}PR2")
    assert drei.display_id == f"{andere.display_id}PR3"
    assert ohne.display_id == "PR4"
    eins.name = "Webseite"
    eins.organization = andere
    eins.save()
    assert Project.objects.get(pk=eins.pk).display_id == f"{firma.display_id}PR1"  # bleibt


def test_alle_sehen_alle_projekte_und_aufgaben(client, konten, firma):
    assert client.login(username="anna", password="geheim123")
    projekt = post(client, "/api/db/projekte_projects", {"name": "Website", "organization_id": str(firma.id)}).json()[0]
    assert projekt["display_id"].endswith("PR1") and projekt["organization_name"] == "Acme"
    post(client, "/api/db/projekte_tasks", {"project_id": projekt["id"], "title": "Texte"})
    client.logout()
    assert client.login(username="ben", password="geheim123")
    assert len(client.get("/api/db/projekte_projects").json()) == 1
    aufgaben = client.get(f"/api/db/projekte_tasks?project_id=eq.{projekt['id']}").json()
    assert [a["title"] for a in aufgaben] == ["Texte"]


def test_abhaken_und_abschliessen_setzen_zeiten(konten, firma):
    anna, _ = konten
    projekt = Project.objects.create(user=anna, name="Website", organization=firma)
    aufgabe = Task.objects.create(user=anna, project=projekt, title="Texte")
    aufgabe.done = True
    aufgabe.save()
    assert aufgabe.done_at is not None
    aufgabe.done = False
    aufgabe.save()
    assert aufgabe.done_at is None
    projekt.status = Project.DONE
    projekt.save()
    assert projekt.closed_at is not None


def test_meilenstein_eines_anderen_projekts_geht_nicht(konten, firma):
    anna, _ = konten
    a = Project.objects.create(user=anna, name="A", organization=firma)
    b = Project.objects.create(user=anna, name="B", organization=firma)
    fremd = Milestone.objects.create(project=b, title="Start")
    with pytest.raises(IntegrityError):
        Task.objects.create(user=anna, project=a, milestone=fremd, title="x")


def test_eine_geloeschte_organisation_nimmt_ihre_projekte_nicht_mit(konten, firma):
    projekt = Project.objects.create(user=konten[0], name="Website", organization=firma)
    # Im Papierkorb (Core 1.3.8) behaelt das Projekt den Verweis - die Organisation kann zurueckkommen.
    firma.delete()
    projekt.refresh_from_db()
    assert projekt.organization_id == firma.pk
    # Endgueltig geloescht: das Projekt bleibt, ohne Organisation (wie vorher).
    firma.hard_delete()
    projekt.refresh_from_db()
    assert projekt.organization_id is None


def test_sicherung_rundlauf(konten, firma):
    anna, _ = konten
    projekt = Project.objects.create(user=anna, name="Website", organization=firma, status=Project.ACTIVE)
    meilenstein = Milestone.objects.create(project=projekt, title="Entwurf")
    Task.objects.create(user=anna, project=projekt, milestone=meilenstein, title="Texte", done=True)
    data = {name: [row_to_dict(r, table) for r in qs] for name, table, qs in export_tables(anna)}
    assert (len(data["projekte_projects"]), len(data["projekte_milestones"]), len(data["projekte_tasks"])) == (1, 1, 1)
    Project.objects.all().delete()
    data = {"format": "modulstack-backup", **data}
    restore_atomically(anna, data, lambda path: None)
    wieder = Project.objects.get()
    assert (wieder.display_id, wieder.status, wieder.organization_id) == (projekt.display_id, "active", firma.id)
    assert Task.objects.get().milestone_id == meilenstein.id
    restore_atomically(anna, data, lambda path: None)
    assert Project.objects.count() == 1


def test_mcp_werkzeuge(konten, firma):
    anna, _ = konten
    run = lambda name, args: MCP_TOOLS[name].handler(anna, args)  # noqa: E731
    with acting_as(anna):
        neu = run("projekte_create", {"name": "Website", "organization_id": str(firma.id), "owner": "ben"})
        assert neu["number"].endswith("PR1") and neu["owner"] == "ben"
        aufgabe = run("projekte_add_task", {"project_id": neu["number"], "title": "Texte"})
        run("projekte_complete_task", {"task_id": aufgabe["id"]})
        gelesen = run("projekte_get", {"project_id": neu["id"]})
    assert gelesen["tasks_done"] == 1 and gelesen["tasks"][0]["done"] is True
    assert len(run("projekte_list", {"organization_id": str(firma.id)})["projects"]) == 1
    with pytest.raises(McpToolError):
        run("projekte_get", {"project_id": "O9PR9"})
    with pytest.raises(McpToolError):
        run("projekte_create", {"name": "x", "status": "fertig"})
