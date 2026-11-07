"""
Nummern Stufe 3 (CRM 0.7): jedes neue Ticket mit Organisation kommt an ein Projekt - das gewaehlte
oder „Support“ -, und seine Nummer beginnt mit dem Projekt. Auf jedem Weg gleich; aus heisst wie
bisher `O{org}T{n}`. Dazu das einmalige Umstellen (`projekte_nummern_umstellen`).
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.db.models.query import QuerySet

from core.backend.database.actor import acting_as
from core.backend.database.errors import DataRuleError
from core.backend.registry import MCP_TOOLS
from modules.projekte.public import renumber_projects, support_project

from .models import TicketLink

Project = apps.get_model("projekte", "Project")
Ticket = apps.get_model("tickets", "Ticket")


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


@pytest.fixture
def orgs(anna):
    Organization = apps.get_model("crm", "Organization")
    return Organization.objects.create(user=anna, name="Acme"), Organization.objects.create(user=anna, name="Beta")


def post(client, url, row):
    return client.post(url, data=json.dumps(row), content_type="application/json")


def schalten(settings, *off):
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset(off)))


def projekt_von(ticket):
    return TicketLink.objects.select_related("project").get(ticket_id=ticket.pk).project


# --- Anlegen ------------------------------------------------------------------------


def test_ohne_wahl_ins_projekt_support_einmal_je_organisation(anna, orgs):
    acme, beta = orgs
    a = Ticket.objects.create(user=anna, title="Drucker", organization=acme)
    b = Ticket.objects.create(user=anna, title="Mail", organization=acme)
    c = Ticket.objects.create(user=anna, title="VPN", organization=beta)
    support = Project.objects.get(organization=acme, support=True)
    assert (support.name, support.status) == ("Support", Project.ACTIVE)
    assert [a.display_id, b.display_id] == [f"{support.display_id}T1", f"{support.display_id}T2"]
    assert projekt_von(a) == projekt_von(b) == support
    assert c.display_id == f"{Project.objects.get(organization=beta, support=True).display_id}T1"
    assert Project.objects.filter(support=True).count() == 2


def test_gewaehltes_projekt_zaehlt_je_projekt(anna, orgs):
    acme, _ = orgs
    web = Project.objects.create(user=anna, name="Web", organization=acme)
    shop = Project.objects.create(user=anna, name="Shop", organization=acme)
    eins = Ticket.objects.create(user=anna, title="Logo", organization=acme, project_id=web.id)
    zwei = Ticket.objects.create(user=anna, title="Farben", organization=acme, project_id=web.id)
    drei = Ticket.objects.create(user=anna, title="Kasse", organization=acme, project_id=shop.id)
    assert [t.display_id for t in (eins, zwei, drei)] == [f"{web.display_id}T1", f"{web.display_id}T2", f"{shop.display_id}T1"]
    assert projekt_von(drei) == shop
    assert not Project.objects.filter(support=True).exists()


def test_projekt_einer_anderen_organisation_oder_unbekannt_geht_nicht(anna, orgs):
    acme, beta = orgs
    fremd = Project.objects.create(user=anna, name="Fremd", organization=beta)
    with pytest.raises(DataRuleError):
        Ticket.objects.create(user=anna, title="X", organization=acme, project_id=fremd.id)
    with pytest.raises(DataRuleError):
        Ticket.objects.create(user=anna, title="Y", organization=acme, project_id="00000000-0000-0000-0000-000000000001")
    assert not Ticket.objects.exists() and not Project.objects.filter(support=True).exists()


def test_ohne_organisation(anna, orgs):
    acme, _ = orgs
    frei = Ticket.objects.create(user=anna, title="Intern")
    assert frei.display_id == "T1" and not TicketLink.objects.exists()
    # Mit Projekt bekommt es dessen Organisation.
    web = Project.objects.create(user=anna, name="Web", organization=acme)
    mit = Ticket.objects.create(user=anna, title="Logo", project_id=web.id)
    assert (mit.display_id, mit.organization_id) == (f"{web.display_id}T1", acme.id)


def test_die_nummer_bleibt_beim_umhaengen(client, anna, orgs):
    acme, _ = orgs
    web = Project.objects.create(user=anna, name="Web", organization=acme)
    ticket = Ticket.objects.create(user=anna, title="Drucker", organization=acme)
    nummer = ticket.display_id
    assert client.login(username="anna", password="geheim123")
    antwort = client.patch(f"/api/db/tickets_tickets?id=eq.{ticket.id}", content_type="application/json",
                           data=json.dumps({"project_id": str(web.id)}))
    assert antwort.status_code == 200, antwort.content
    ticket.refresh_from_db()
    assert ticket.display_id == nummer and projekt_von(ticket) == web


def test_aus_wie_bisher(anna, orgs, settings):
    acme, _ = orgs
    web = Project.objects.create(user=anna, name="Web", organization=acme)
    schalten(settings, "projekte.tickets")
    ticket = Ticket.objects.create(user=anna, title="Drucker", organization=acme, project_id=web.id)
    assert ticket.display_id == f"{acme.display_id}T1"
    assert not TicketLink.objects.exists() and not Project.objects.filter(support=True).exists()


def test_support_nur_einmal_auch_wenn_zwei_gleichzeitig_anlegen(anna, orgs, monkeypatch):
    """Zwischen Nachsehen und Anlegen legt eine andere Anfrage „Support“ an - es bleibt bei einem."""
    acme, _ = orgs
    first = QuerySet.first
    andere = {}

    def dazwischen(self):
        found = first(self)
        if self.model is Project and found is None and not andere:
            other = Project(organization=acme, name="Support", status=Project.ACTIVE)
            other.support = True
            other.save()
            andere["projekt"] = other
        return found

    monkeypatch.setattr(QuerySet, "first", dazwischen)
    project = support_project(acme.id)
    monkeypatch.setattr(QuerySet, "first", first)
    assert project.pk == andere["projekt"].pk
    assert Project.objects.filter(organization=acme, support=True).count() == 1
    # Die Datenbank laesst kein zweites zu.
    doppelt = Project(organization=acme, name="Support 2")
    doppelt.support = True
    with pytest.raises(IntegrityError), transaction.atomic():
        doppelt.save()


# --- Jeder Weg ----------------------------------------------------------------------


def test_api_db(client, anna, orgs):
    acme, beta = orgs
    web = Project.objects.create(user=anna, name="Web", organization=acme)
    fremd = Project.objects.create(user=anna, name="Fremd", organization=beta)
    assert client.login(username="anna", password="geheim123")
    mit = post(client, "/api/db/tickets_tickets", {"title": "Logo", "organization_id": str(acme.id),
                                                    "project_id": str(web.id)}).json()[0]
    assert mit["display_id"] == f"{web.display_id}T1"
    ohne = post(client, "/api/db/tickets_tickets", {"title": "Mail", "organization_id": str(acme.id)}).json()[0]
    assert ohne["display_id"] == f"{Project.objects.get(organization=acme, support=True).display_id}T1"
    falsch = post(client, "/api/db/tickets_tickets", {"title": "X", "organization_id": str(acme.id),
                                                       "project_id": str(fremd.id)})
    assert falsch.status_code == 400 and "Organisationen" in falsch.json()["detail"]


def test_mcp(anna, orgs):
    acme, _ = orgs
    web = Project.objects.create(user=anna, name="Web", organization=acme)
    run = lambda args: MCP_TOOLS["tickets_create"].handler(anna, args)  # noqa: E731
    with acting_as(anna):
        assert run({"title": "Logo", "organization_id": str(acme.id), "project_id": str(web.id)})["number"] == f"{web.display_id}T1"
        support = run({"title": "Mail", "organization_id": str(acme.id)})["number"]
    assert support == f"{Project.objects.get(organization=acme, support=True).display_id}T1"


def test_gewaehltes_projekt_nur_mit_freigabe_fuer_projekte(client, anna, orgs, settings):
    """Wer das Modul Projekte nicht sehen darf, wählt auch kein Projekt (API, MCP); „Support“ bleibt."""
    from django.contrib.auth.models import Group

    from core.backend.registry import McpToolError
    from core.backend.registry.access import write_access

    acme, _ = orgs
    web = Project.objects.create(user=anna, name="Web", organization=acme)
    write_access(settings.DATA_DIR, {"projekte": ("projektleute",)})
    assert client.login(username="anna", password="geheim123")

    abgelehnt = post(client, "/api/db/tickets_tickets", {"title": "Logo", "organization_id": str(acme.id),
                                                          "project_id": str(web.id)})
    assert abgelehnt.status_code in (400, 403) and not Ticket.objects.filter(title="Logo").exists()
    ohne = post(client, "/api/db/tickets_tickets", {"title": "Mail", "organization_id": str(acme.id)})
    assert ohne.status_code == 200
    assert ohne.json()[0]["display_id"].startswith(Project.objects.get(organization=acme, support=True).display_id)

    run = lambda args: MCP_TOOLS["tickets_create"].handler(anna, args)  # noqa: E731
    with acting_as(anna), pytest.raises(McpToolError):
        run({"title": "Logo", "organization_id": str(acme.id), "project_id": str(web.id)})

    anna.groups.add(Group.objects.create(name="projektleute"))
    mit = post(client, "/api/db/tickets_tickets", {"title": "Logo", "organization_id": str(acme.id),
                                                    "project_id": str(web.id)})
    assert mit.status_code == 200 and mit.json()[0]["display_id"] == f"{web.display_id}T1"
    with acting_as(anna):
        assert run({"title": "Logo2", "organization_id": str(acme.id),
                    "project_id": str(web.id)})["number"] == f"{web.display_id}T2"


def test_formular_der_webseite(client, anna, orgs):
    acme, _ = orgs
    apps.get_model("crm", "Contact").objects.create(organization=acme, user=anna, first_name="Kim", email="kim@acme.de")
    form = apps.get_model("tickets", "TicketForm").objects.create(user=anna, name="Kontakt")
    data = {"f0": {"name": "E-Mail", "value": "kim@acme.de"}, "f1": {"name": "Nachricht", "value": "Bitte zurückrufen"}}
    antwort = client.post(f"/api/tickets/hook/{form.token}", data=json.dumps({"data": data}),
                          content_type="application/json")
    assert antwort.status_code == 200, antwort.content
    # Die Adresse eines Formulars ordnet nicht zu (Ticket 1.0): ohne Organisation kein Projekt, `T{n}`.
    ticket = apps.get_model("tickets", "Ticket").objects.get()
    assert ticket.organization_id is None and not TicketLink.objects.filter(ticket=ticket).exists()
    assert not Project.objects.filter(organization=acme, support=True).exists()


def test_kunden_portal_und_abgleich(anna, orgs):
    from modules.tickets.public import create_customer_ticket, upsert_external_ticket

    acme, _ = orgs
    web = Project.objects.create(user=anna, name="Web", organization=acme, portal_visible=True)
    gewaehlt = create_customer_ticket(acme.id, anna, "Logo", "", parent=web.display_id)
    ohne = create_customer_ticket(acme.id, anna, "Mail", "")
    support = Project.objects.get(organization=acme, support=True)
    assert (gewaehlt["number"], ohne["number"]) == (f"{web.display_id}T1", f"{support.display_id}T1")
    aus_deck = upsert_external_ticket("nextcloud_deck", "17", organization_id=acme.id, title="Karte",
                                      description="", status="open")
    assert Ticket.objects.get(pk=aus_deck["id"]).display_id == f"{support.display_id}T2"


# --- Umstellen ----------------------------------------------------------------------


def test_umstellen_zieht_die_tickets_mit_und_fuellt_support(anna, orgs, settings):
    acme, beta = orgs
    # Der Stand vor Stufe 3: Tickets ohne Projekt, Projekte je Organisation gezaehlt.
    schalten(settings, "projekte.tickets")
    alt_acme = Ticket.objects.create(user=anna, title="Alt", organization=acme)            # O1T1
    frei = Ticket.objects.create(user=anna, title="Intern")                                # T1
    schalten(settings)
    web = Project.objects.create(user=anna, name="Web", organization=acme)
    shop = Project.objects.create(user=anna, name="Shop", organization=beta)
    Project.objects.filter(pk=web.pk).update(display_id=f"{acme.display_id}PR1", number=1)
    Project.objects.filter(pk=shop.pk).update(display_id=f"{beta.display_id}PR1", number=1)
    schalten(settings, "projekte.tickets")
    im_shop = Ticket(user=anna, title="Kasse", organization=beta)
    im_shop.parent_hint = f"{beta.display_id}PR1"
    im_shop.save()                                                                          # O2PR1T1
    spaet = Ticket.objects.create(user=anna, title="Spät verknüpft", organization=acme)    # O1T2
    schalten(settings)
    TicketLink.objects.create(ticket=im_shop, project=shop)
    TicketLink.objects.create(ticket=spaet, project=web)

    probe = renumber_projects(probe=True)
    assert probe["others"]["tickets_into_support"] == 1
    assert Ticket.objects.get(pk=alt_acme.pk).display_id == f"{acme.display_id}T1"  # nichts gespeichert

    result = renumber_projects()
    web.refresh_from_db(), shop.refresh_from_db()
    support = Project.objects.get(organization=acme, support=True)
    assert (web.display_id, shop.display_id) == (f"{acme.display_id}PR1", f"{beta.display_id}PR2")
    for ticket in (alt_acme, frei, im_shop, spaet):
        ticket.refresh_from_db()
    assert im_shop.display_id == f"{shop.display_id}T1"          # ueber `project_renumbered`
    assert alt_acme.display_id == f"{support.display_id}T1" and projekt_von(alt_acme) == support
    assert spaet.display_id == f"{web.display_id}T1"             # Nummer passt jetzt zum Projekt
    assert frei.display_id == "T1" and not TicketLink.objects.filter(ticket=frei).exists()
    assert result["others"]["tickets"] == 1 and result["others"]["tickets_into_support"] == 1
    assert Project.objects.filter(support=True).count() == 1
