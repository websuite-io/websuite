"""
Tickets je Unternehmen (Ticket 0.4, Core 1.3.5 Stufe 3).

- Ein Ticket eines fremden Unternehmens gibt es nicht: `/api/db` (auch Verlauf und Anhaenge), eigene
  Endpunkte (Kommentar, Anhaenge), MCP.
- Angelegt wird im gewaehlten Unternehmen, unter „Alle“ im genannten; das Unternehmen wechselt nicht.
- Getrennte Kartei: eine Organisation eines anderen Unternehmens geht nicht (400); gemeinsam jede.
- Formular der Webseite: das Ticket landet im Unternehmen des Formulars.
- Sicherung im Rundlauf; die Migration fuellt das Unternehmen der Organisation.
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

from .models import Ticket, TicketEvent, TicketForm

PASSWORD = "Richtig-2026-x"
Organization = apps.get_model("crm", "Organization")
Contact = apps.get_model("crm", "Contact")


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


def separate():
    kartei("separate")


@pytest.fixture(autouse=True)
def ohne_projekte(settings, tmp_path):
    """Die Tickets fuer sich - die Projekte pruefen ihre eigenen Tests (`projekte.tickets`)."""
    from core.backend.registry.state import ModuleState, write_state

    settings.DATA_DIR = tmp_path
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"projekte.tickets"})))


@pytest.fixture
def welt(db):
    """Zwei Unternehmen; anna nur im ersten, cora nur in OpenMoto, bert in beiden. Je ein Ticket."""
    kartei("shared")
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    User = get_user_model()
    anna, bert, cora = (User.objects.create_user(n, password=PASSWORD) for n in ("anna", "bert", "cora"))
    for user, company in ((anna, erste), (bert, erste), (bert, zweite), (cora, zweite)):
        CompanyMember.objects.create(user=user, company=company)
    with acting_as(anna):
        acme = Organization.objects.create(user=anna, name="Acme", company=erste)
        eva = Contact.objects.create(user=anna, organization=acme, first_name="Eva", email="eva@acme.de")
        alt = Ticket.objects.create(user=anna, title="Bei A", organization=acme)
    with acting_as(cora):
        moto = Organization.objects.create(user=cora, name="Moto GmbH", company=zweite)
        neu = Ticket.objects.create(user=cora, title="Bei OM", organization=moto)
    yield {"erste": erste, "zweite": zweite, "anna": anna, "bert": bert, "cora": cora, "acme": acme, "eva": eva,
           "moto": moto, "alt": alt, "neu": neu}
    kartei("shared")


def titles(response):
    assert response.status_code == 200, response.content
    return sorted(row["title"] for row in response.json())


def test_ticket_gehoert_dem_unternehmen_seiner_organisation(welt):
    alt, neu = Ticket.objects.get(pk=welt["alt"].pk), Ticket.objects.get(pk=welt["neu"].pk)
    assert alt.company_id == welt["erste"].pk and neu.company_id == welt["zweite"].pk


def test_fremdes_ticket_gibt_es_nicht(client, welt):
    alt = welt["alt"]
    login(client, welt["cora"])
    assert titles(client.get("/api/db/tickets_tickets")) == ["Bei OM"]
    assert client.get(f"/api/db/tickets_tickets?id=eq.{alt.pk}").json() == []
    assert client.get(f"/api/db/tickets_events?ticket_id=eq.{alt.pk}").json() == []
    assert send(client, "patch", f"/api/db/tickets_tickets?id=eq.{alt.pk}", {"title": "x"}).json() == []
    assert send(client, "post", f"/api/tickets/{alt.pk}/comments", {"body": "Hallo"}).status_code == 404
    assert client.get(f"/api/tickets/{alt.pk}/attachments").status_code == 404
    Ticket.objects.get(pk=alt.pk, title="Bei A")
    # Wer in beiden ist, sieht unter „Alle“ beide - mit Spalte Unternehmen; mit Wahl nur eines.
    login(client, welt["bert"])
    rows = client.get("/api/db/tickets_tickets?order=title.asc").json()
    assert [(r["title"], r["company_name"]) for r in rows] == [("Bei A", welt["erste"].name), ("Bei OM", "OpenMoto")]
    assert titles(client.get("/api/db/tickets_tickets", HTTP_X_COMPANY=str(welt["zweite"].pk))) == ["Bei OM"]
    assert len(client.get("/api/db/tickets_events").json()) == 2


def test_anlegen_im_gewaehlten_unternehmen(client, welt):
    login(client, welt["bert"])
    fremd = Company.objects.create(name="Fremd", short="FR")
    assert send(client, "post", "/api/db/tickets_tickets", {"title": "X", "company_id": str(fremd.pk)}).status_code == 404
    row = send(client, "post", "/api/db/tickets_tickets",
               {"title": "Neu OM", "company_id": str(welt["zweite"].pk)}).json()[0]
    assert row["company_id"] == str(welt["zweite"].pk)
    # Gewaehlt: OpenMoto - ohne Angabe dort.
    assert send(client, "put", "/api/companies/active", {"company": str(welt["zweite"].pk)}).status_code == 200
    row = send(client, "post", "/api/db/tickets_tickets", {"title": "Auch OM"}).json()[0]
    assert row["company_id"] == str(welt["zweite"].pk)
    # Das Unternehmen wechselt nicht.
    response = send(client, "patch", f"/api/db/tickets_tickets?id=eq.{row['id']}", {"company_id": str(welt["erste"].pk)},
                    HTTP_X_COMPANY=str(welt["erste"].pk))
    assert response.json() == []  # unter dem ersten gibt es das Ticket gar nicht
    # Ein Unternehmen, das gerade nicht gewaehlt ist, gibt es nicht (404); unter „Alle“ wechselt es nicht (400).
    response = send(client, "patch", f"/api/db/tickets_tickets?id=eq.{row['id']}", {"company_id": str(welt["erste"].pk)})
    assert response.status_code == 404
    assert send(client, "put", "/api/companies/active", {"company": "all"}).status_code == 200
    response = send(client, "patch", f"/api/db/tickets_tickets?id=eq.{row['id']}", {"company_id": str(welt["erste"].pk)})
    assert response.status_code == 400
    assert Ticket.objects.get(pk=row["id"]).company_id == welt["zweite"].pk


def test_organisation_getrennt_nur_des_eigenen_unternehmens(client, welt):
    login(client, welt["cora"])
    # Gemeinsame Kartei: jede Organisation - das Ticket gehoert OpenMoto.
    row = send(client, "post", "/api/db/tickets_tickets", {"title": "Gemeinsam", "organization_id": str(welt["acme"].pk)}).json()[0]
    assert row["company_id"] == str(welt["zweite"].pk) and row["organization_name"] == "Acme"
    separate()
    response = send(client, "post", "/api/db/tickets_tickets", {"title": "Getrennt", "organization_id": str(welt["acme"].pk)})
    assert response.status_code == 400
    assert not Ticket.objects.filter(title="Getrennt").exists()
    # bert unter „Alle“: OpenMoto mit Acme (erstes Unternehmen) geht nicht, im ersten schon.
    login(client, welt["bert"])
    assert send(client, "post", "/api/db/tickets_tickets", {"title": "X", "organization_id": str(welt["acme"].pk),
                                                             "company_id": str(welt["zweite"].pk)}).status_code == 400
    assert send(client, "post", "/api/db/tickets_tickets", {"title": "Y", "organization_id": str(welt["acme"].pk),
                                                             "company_id": str(welt["erste"].pk)}).status_code == 200


def test_formular_der_webseite_landet_im_unternehmen_des_formulars(client, welt):
    chefin = get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)
    login(client, chefin)
    form = send(client, "post", "/api/tickets/webforms/forms", {"name": "OM", "company_id": str(welt["zweite"].pk)}).json()
    assert form["company_id"] == str(welt["zweite"].pk)
    token = TicketForm.objects.get(pk=form["id"]).token
    payload = {"data": {"a": {"name": "E-Mail", "value": "eva@acme.de"}, "b": {"name": "Betreff", "value": "Hilfe"}}}
    client.logout()
    assert client.post(f"/api/tickets/hook/{token}", data=json.dumps(payload), content_type="application/json").status_code == 200
    ticket = Ticket.objects.get(title="Hilfe")
    # Gemeinsame Kartei: im Unternehmen des Formulars, der Kontakt nur als Hinweis (Ticket 1.0).
    assert ticket.company_id == welt["zweite"].pk and ticket.organization_id is None
    assert "Acme" in ticket.description
    separate()
    payload["data"]["b"]["value"] = "Nochmal"
    client.post(f"/api/tickets/hook/{token}", data=json.dumps(payload), content_type="application/json")
    ticket = Ticket.objects.get(title="Nochmal")
    # Getrennte Kartei: eine Organisation eines anderen Unternehmens wird nicht einmal genannt.
    assert ticket.company_id == welt["zweite"].pk and ticket.organization_id is None
    assert "Acme" not in ticket.description
    # Formulare sieht ein Admin je gewaehltem Unternehmen.
    login(client, chefin)
    assert [f["name"] for f in client.get("/api/tickets/webforms/forms", HTTP_X_COMPANY=str(welt["erste"].pk)).json()["forms"]] == []
    assert send(client, "post", f"/api/tickets/webforms/forms/{form['id']}/token",
                HTTP_X_COMPANY=str(welt["erste"].pk)).status_code == 404


@pytest.fixture
def schluessel(client, welt):
    keys = {}
    for name in ("bert", "cora"):
        grant_export(name)
        login(client, welt[name])
        keys[name] = send(client, "post", "/api/api-keys", {"name": "t"}).json()["secret"]
    client.logout()
    return keys


def mcp(client, secret, name, arguments, **headers):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
    response = client.post("/mcp", data=json.dumps(body), content_type="application/json",
                           HTTP_AUTHORIZATION=f"Bearer {secret}", **headers)
    assert response.status_code == 200, response.content
    return response.json()["result"]


def test_mcp_je_unternehmen(client, welt, schluessel):
    cora, bert = schluessel["cora"], schluessel["bert"]
    listed = mcp(client, cora, "tickets_list", {})["structuredContent"]["tickets"]
    assert [t["title"] for t in listed] == ["Bei OM"]
    assert mcp(client, cora, "tickets_get", {"ticket_id": str(welt["alt"].pk)}).get("isError")
    assert mcp(client, cora, "tickets_comment", {"ticket_id": welt["alt"].display_id, "body": "x"}).get("isError")
    # Anlegen: mit X-Company dort, unter „Alle“ mit company_id.
    made = mcp(client, bert, "tickets_create", {"title": "Per MCP"}, HTTP_X_COMPANY=str(welt["zweite"].pk))
    assert Ticket.objects.get(pk=made["structuredContent"]["id"]).company_id == welt["zweite"].pk
    made = mcp(client, bert, "tickets_create", {"title": "Per MCP 2", "company_id": str(welt["erste"].pk)})
    assert Ticket.objects.get(pk=made["structuredContent"]["id"]).company_id == welt["erste"].pk
    assert mcp(client, cora, "tickets_create", {"title": "X", "company_id": str(welt["erste"].pk)}).get("isError")


def test_sicherung_rundlauf(welt):
    bert = welt["bert"]
    data = {name: [row_to_dict(r, t) for r in q] for name, t, q in export_tables(bert)}
    assert {r["company_id"] for r in data["tickets_tickets"]} == {str(welt["erste"].pk), str(welt["zweite"].pk)}
    assert len(data["tickets_events"]) == 2
    # cora sieht nur OpenMoto - ihre Sicherung traegt das erste nicht.
    eigene = {name: [row_to_dict(r, t) for r in q] for name, t, q in export_tables(welt["cora"])}
    assert [r["title"] for r in eigene["tickets_tickets"]] == ["Bei OM"]
    assert len(eigene["tickets_events"]) == 1
    Ticket.objects.all().delete()
    # Den Verlauf spielt nur ein Admin ein (`read_only`, wie `/api/db`).
    chefin = get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)
    restore_atomically(chefin, data, lambda path: None)
    assert Ticket.objects.get(title="Bei A").company_id == welt["erste"].pk
    assert Ticket.objects.get(title="Bei OM").company_id == welt["zweite"].pk
    assert TicketEvent.objects.count() == 2


@pytest.mark.django_db(transaction=True)
def test_migration_unternehmen_der_organisation():
    executor = MigrationExecutor(connection)
    executor.migrate([("tickets", "0008_nummer_mit_parent")])
    old = executor.loader.project_state([("tickets", "0008_nummer_mit_parent")]).apps
    OldTicket = old.get_model("tickets", "Ticket")
    OldForm = old.get_model("tickets", "TicketForm")
    erste = companies.first_company()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    org = Organization.objects.create(name="Moto", company=zweite)
    OldTicket.objects.create(title="an Moto", organization_id=org.pk)
    OldTicket.objects.create(title="ohne")
    OldForm.objects.create(name="F", token="t-1")

    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(executor.loader.graph.leaf_nodes())

    assert Ticket.objects.get(title="an Moto").company_id == zweite.pk
    assert Ticket.objects.get(title="ohne").company_id == erste.pk
    assert TicketForm.objects.get().company_id == erste.pk


def _anhang(ticket, user):
    from django.core.files.uploadedfile import SimpleUploadedFile

    from .attachments import store

    event = ticket.events.filter(kind="created").first()
    return store(ticket, event, SimpleUploadedFile("notiz.txt", b"nur fuer A"), user)


def test_sicherung_nimmt_nur_anhaenge_der_eigenen_unternehmen(welt, settings, tmp_path):
    """Die Dateien in der Sicherung folgen den Zeilen - nie Anhänge eines fremden Unternehmens (Ticket 1.0)."""
    settings.MEDIA_ROOT = tmp_path
    from core.backend.platform.backup import export_files

    from .backup_io import TicketsBackup

    fremd, eigen = _anhang(welt["alt"], welt["anna"]), _anhang(welt["neu"], welt["cora"])
    pfade = [pfad for pfad, _datei in export_files(welt["cora"])]
    assert eigen.file.name in pfade and fremd.file.name not in pfade
    assert TicketsBackup().file_stats(welt["cora"])[0] == 1
    assert {pfad for pfad, _datei in TicketsBackup().files(welt["bert"])} == {fremd.file.name, eigen.file.name}


def test_filter_nach_organisation_mit_denselben_rechten(client, welt):
    """Der Link der Karte im CRM (`/tickets?organisation=…`) filtert ueber `/api/db` - nicht weiter als ohne."""
    acme, moto = welt["acme"], welt["moto"]
    login(client, welt["anna"])
    assert titles(client.get(f"/api/db/tickets_tickets?organization_id=eq.{acme.pk}")) == ["Bei A"]
    assert titles(client.get(f"/api/db/tickets_tickets?organization_id=eq.{moto.pk}")) == []
    # Der Name fuer den Chip: bei getrennter Kartei nur eine eigene Organisation.
    separate()
    assert client.get(f"/api/db/crm_organizations?select=id,name&id=eq.{moto.pk}").json() == []
    assert [o["name"] for o in client.get(f"/api/db/crm_organizations?select=id,name&id=eq.{acme.pk}").json()] == ["Acme"]
    login(client, welt["cora"])
    assert titles(client.get(f"/api/db/tickets_tickets?organization_id=eq.{acme.pk}")) == []
    # Eine Kennung, die keine ist (Link von Hand geaendert): 400 ohne Text der Datenbank.
    response = client.get("/api/db/tickets_tickets?organization_id=eq.kein-schluessel")
    assert response.status_code == 400, response.content
    assert "UUID" not in response.json()["detail"]
