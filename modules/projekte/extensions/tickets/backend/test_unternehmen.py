"""
Projekte und Tickets an Projekten je Unternehmen (Projekt 0.5, Core 1.3.5 Stufe 3).

- „Support“ gibt es je Organisation **und** Unternehmen (gemeinsame Kartei: dieselbe Organisation in
  zwei Unternehmen hat zwei).
- Ein Projekt eines anderen Unternehmens waehlt kein Ticket („gibt es nicht“).
- Projekte, Aufgaben, Meilensteine und Zuordnungen fremder Unternehmen gibt es nicht - `/api/db`, MCP.
- Getrennte Kartei: ein Projekt an einer fremden Organisation geht nicht (400).
- Sicherung im Rundlauf; die Migration.
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.platform.exports import grant_export
from core.backend.platform.models import Company, CompanyMember

from .models import TicketLink

PASSWORD = "Richtig-2026-x"
Organization = apps.get_model("crm", "Organization")
Project = apps.get_model("projekte", "Project")
Task = apps.get_model("projekte", "Task")
Ticket = apps.get_model("tickets", "Ticket")


def send(client, method, path, body=None, **headers):
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json", **headers)


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


def kartei(mode: str) -> None:
    """Die Kundenkartei des CRM umstellen - ueber seinen Endpunkt (nur `crm/public` ist importierbar)."""
    from django.test import Client

    admin = get_user_model().objects.filter(username="kartei-admin").first() or \
        get_user_model().objects.create_user("kartei-admin", password=PASSWORD, is_staff=True)
    client = Client()
    assert client.login(username=admin.username, password=PASSWORD)
    response = client.put("/api/crm/settings", data=json.dumps({"customer_file": mode}), content_type="application/json")
    assert response.status_code == 200, response.content


@pytest.fixture
def welt(db):
    kartei("shared")
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    User = get_user_model()
    anna, bert, cora = (User.objects.create_user(n, password=PASSWORD) for n in ("anna", "bert", "cora"))
    for user, company in ((anna, erste), (bert, erste), (bert, zweite), (cora, zweite)):
        CompanyMember.objects.create(user=user, company=company)
    with acting_as(anna):
        acme = Organization.objects.create(user=anna, name="Acme", company=erste)
        web = Project.objects.create(user=anna, name="Webseite", organization=acme)
        Task.objects.create(user=anna, project=web, title="Entwurf")
    yield {"erste": erste, "zweite": zweite, "anna": anna, "bert": bert, "cora": cora, "acme": acme, "web": web}
    kartei("shared")


def test_support_je_organisation_und_unternehmen(client, welt):
    acme = welt["acme"]
    login(client, welt["anna"])
    a = send(client, "post", "/api/db/tickets_tickets", {"title": "A", "organization_id": str(acme.pk)}).json()[0]
    login(client, welt["cora"])
    b = send(client, "post", "/api/db/tickets_tickets", {"title": "B", "organization_id": str(acme.pk)}).json()[0]
    supports = Project.objects.filter(organization=acme, support=True).order_by("number")
    assert [(p.company_id, p.name) for p in supports] == [(welt["erste"].pk, "Support"), (welt["zweite"].pk, "Support")]
    assert TicketLink.objects.get(ticket_id=a["id"]).project.company_id == welt["erste"].pk
    assert TicketLink.objects.get(ticket_id=b["id"]).project.company_id == welt["zweite"].pk
    assert b["display_id"].startswith(supports[1].display_id)
    # Ein zweites Ticket von OpenMoto: dasselbe „Support“.
    send(client, "post", "/api/db/tickets_tickets", {"title": "C", "organization_id": str(acme.pk)})
    assert Project.objects.filter(organization=acme, support=True).count() == 2


def test_projekt_eines_anderen_unternehmens_gibt_es_nicht(client, welt):
    login(client, welt["cora"])
    response = send(client, "post", "/api/db/tickets_tickets",
                    {"title": "X", "organization_id": str(welt["acme"].pk), "project_id": str(welt["web"].pk)})
    assert response.status_code == 400
    assert not Ticket.objects.filter(title="X").exists()
    # Die Projekte, Aufgaben und Zuordnungen des ersten sieht cora nicht.
    assert client.get("/api/db/projekte_projects").json() == []
    assert client.get("/api/db/projekte_tasks").json() == []
    assert send(client, "post", "/api/db/projekte_tasks", {"project_id": str(welt["web"].pk), "title": "x"}).status_code == 400
    login(client, welt["anna"])
    ticket = send(client, "post", "/api/db/tickets_tickets",
                  {"title": "Y", "organization_id": str(welt["acme"].pk), "project_id": str(welt["web"].pk)}).json()[0]
    assert ticket["display_id"].startswith(welt["web"].display_id)
    login(client, welt["cora"])
    assert client.get(f"/api/db/projekte_ticket_links?ticket_id=eq.{ticket['id']}").json() == []


def test_projekt_anlegen_getrennt_und_unter_alle(client, welt):
    login(client, welt["bert"])
    row = send(client, "post", "/api/db/projekte_projects", {"name": "OM-Projekt", "organization_id": str(welt["acme"].pk),
                                                              "company_id": str(welt["zweite"].pk)}).json()[0]
    assert row["company_id"] == str(welt["zweite"].pk)  # gemeinsame Kartei: jede Organisation
    kartei("separate")
    response = send(client, "post", "/api/db/projekte_projects", {"name": "Nein", "organization_id": str(welt["acme"].pk),
                                                                   "company_id": str(welt["zweite"].pk)})
    assert response.status_code == 400
    assert send(client, "patch", f"/api/db/projekte_projects?id=eq.{welt['web'].pk}",
                {"company_id": str(welt["zweite"].pk)}).status_code == 400


@pytest.fixture
def schluessel(client, welt):
    grant_export("cora")
    login(client, welt["cora"])
    secret = send(client, "post", "/api/api-keys", {"name": "t"}).json()["secret"]
    client.logout()
    return secret


def mcp(client, secret, name, arguments):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
    response = client.post("/mcp", data=json.dumps(body), content_type="application/json",
                           HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code == 200, response.content
    return response.json()["result"]


def test_mcp_projekte_je_unternehmen(client, welt, schluessel):
    assert mcp(client, schluessel, "projekte_list", {})["structuredContent"]["projects"] == []
    assert mcp(client, schluessel, "projekte_get", {"project_id": welt["web"].display_id}).get("isError")
    assert mcp(client, schluessel, "projekte_add_task", {"project_id": str(welt["web"].pk), "title": "x"}).get("isError")
    task = Task.objects.get(project=welt["web"])
    assert mcp(client, schluessel, "projekte_complete_task", {"task_id": str(task.pk)}).get("isError")
    made = mcp(client, schluessel, "projekte_create", {"name": "Neu"})["structuredContent"]
    assert Project.objects.get(pk=made["id"]).company_id == welt["zweite"].pk


def test_sicherung_rundlauf(welt):
    data = {name: [row_to_dict(r, t) for r in q] for name, t, q in export_tables(welt["bert"])}
    assert [r["company_id"] for r in data["projekte_projects"]] == [str(welt["erste"].pk)]
    assert data["projekte_tasks"] and not [r for name, t, q in export_tables(welt["cora"])
                                           if name == "projekte_tasks" for r in q]
    Project.objects.all().delete()
    restore_atomically(welt["bert"], data, lambda path: None)
    assert Project.objects.get(name="Webseite").company_id == welt["erste"].pk
    assert Task.objects.get().title == "Entwurf"


@pytest.mark.django_db(transaction=True)
def test_migration_unternehmen_der_organisation():
    executor = MigrationExecutor(connection)
    executor.migrate([("projekte", "0007_external_id_eindeutig")])
    old = executor.loader.project_state([("projekte", "0007_external_id_eindeutig")]).apps
    OldProject = old.get_model("projekte", "Project")
    erste = companies.first_company()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    org = Organization.objects.create(name="Moto", company=zweite)
    OldProject.objects.create(name="an Moto", organization_id=org.pk, number=1, display_id="PR1", support=True)
    OldProject.objects.create(name="ohne", number=2, display_id="PR2")

    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(executor.loader.graph.leaf_nodes())

    assert Project.objects.get(name="an Moto").company_id == zweite.pk
    assert Project.objects.get(name="ohne").company_id == erste.pk
    # „Support“ jetzt je Organisation und Unternehmen: im ersten kommt eines dazu.
    from modules.projekte.public import support_project

    assert support_project(org.pk, erste.pk).company_id == erste.pk
    assert Project.objects.filter(organization=org, support=True).count() == 2


def test_sicherung_ordnet_nur_in_den_eigenen_unternehmen_zu(welt):
    """
    Eine Zuordnung aus der Datei nur zwischen Ticket und Projekt, die das Konto erreicht, desselben
    Unternehmens und derselben Organisation - wie `TicketLink.save` auf jedem anderen Weg.
    """
    import uuid

    with acting_as(welt["anna"]):
        fremdes = Ticket.objects.create(user=welt["anna"], title="Ohne Organisation", company=welt["erste"])
        anderes = Organization.objects.create(user=welt["anna"], name="Andere", company=welt["erste"])
        bei_anderer = Ticket.objects.create(user=welt["anna"], title="Andere", organization=anderes,
                                            company=welt["erste"])
    TicketLink.objects.filter(ticket=bei_anderer).delete()
    with acting_as(welt["cora"]):
        eigenes = Project.objects.create(user=welt["cora"], name="Moto", company=welt["zweite"])

    def zuordnung(project, ticket):
        return {"id": str(uuid.uuid4()), "project_id": str(project.pk), "ticket_id": str(ticket.pk)}

    restore_atomically(welt["cora"], {"projekte_ticket_links": [zuordnung(eigenes, fremdes)]}, lambda path: None)
    assert not TicketLink.objects.filter(ticket=fremdes).exists()
    restore_atomically(welt["anna"], {"projekte_ticket_links": [zuordnung(welt["web"], bei_anderer)]}, lambda path: None)
    assert not TicketLink.objects.filter(ticket=bei_anderer).exists()
