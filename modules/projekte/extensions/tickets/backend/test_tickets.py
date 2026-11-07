"""Tickets an Projekten: hoechstens ein Projekt je Ticket, nur dieselbe Organisation, aus heisst aus."""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import IntegrityError

from .models import TicketLink


@pytest.fixture
def konten(db):
    User = get_user_model()
    return User.objects.create_user("anna", password="geheim123"), User.objects.create_user("ben", password="geheim123")


@pytest.fixture
def firma(konten):
    return apps.get_model("crm", "Organization").objects.create(user=konten[0], name="Acme")


def post(client, url, row):
    return client.post(url, data=json.dumps(row), content_type="application/json")


Project = apps.get_model("projekte", "Project")


def test_ticket_gehoert_zu_hoechstens_einem_projekt(client, konten, firma):
    Ticket = apps.get_model("tickets", "Ticket")
    assert client.login(username="anna", password="geheim123")
    a = Project.objects.create(user=konten[0], name="A", organization=firma)
    b = Project.objects.create(user=konten[0], name="B", organization=firma)
    ticket = Ticket.objects.create(user=konten[0], title="Drucker", organization=firma)
    post(client, "/api/db/projekte_ticket_links", {"project_id": str(a.id), "ticket_id": str(ticket.id)})
    post(client, "/api/db/projekte_ticket_links", {"project_id": str(b.id), "ticket_id": str(ticket.id)})
    links = client.get(f"/api/db/projekte_ticket_links?ticket_id=eq.{ticket.id}").json()
    assert [(l["project_name"], l["ticket_title"]) for l in links] == [("B", "Drucker")]


def test_ticket_einer_anderen_organisation_geht_nicht(konten, firma):
    Ticket = apps.get_model("tickets", "Ticket")
    andere = apps.get_model("crm", "Organization").objects.create(user=konten[0], name="Andere")
    projekt = Project.objects.create(user=konten[0], name="A", organization=firma)
    ticket = Ticket.objects.create(user=konten[0], title="X", organization=andere)
    with pytest.raises(IntegrityError):
        TicketLink.objects.create(project=projekt, ticket=ticket)


def test_die_tabelle_bleibt_wo_sie_war():
    """Beim Umzug aus dem Modul wurde keine Zeile bewegt - dieselbe Tabelle wie vorher."""
    assert TicketLink._meta.db_table == "projekte_ticketlink"
    assert TicketLink._meta.app_label == "projekte_tickets"


def test_aus_heisst_aus(client, konten, firma, settings):
    """Abgeschaltet: die Tabelle ist zu, das Kunden-Portal ordnet nichts zu und zeigt keine Tickets."""
    from core.backend.registry.state import ModuleState, write_state
    from modules.projekte.public import customer_project, link_customer_ticket

    Ticket = apps.get_model("tickets", "Ticket")
    projekt = Project.objects.create(user=konten[0], name="A", organization=firma, portal_visible=True)
    ticket = Ticket.objects.create(user=konten[0], title="Drucker", organization=firma)
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"projekte.tickets"})))
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/db/projekte_ticket_links").status_code in (403, 404)
    link_customer_ticket(firma.id, projekt.id, ticket.id)
    assert not TicketLink.objects.filter(project=projekt).exists() and customer_project(firma.id, projekt.id)["tickets"] == []
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset()))
    link_customer_ticket(firma.id, projekt.id, ticket.id)
    assert [t["title"] for t in customer_project(firma.id, projekt.id)["tickets"]] == ["Drucker"]


def test_portal_zeigt_keine_tickets_im_papierkorb(konten, firma):
    """Am Projekt im Kunden-Portal nur Tickets, die der Kunde auch in seiner Liste sieht - keines aus dem Papierkorb."""
    from modules.projekte.public import customer_project, link_customer_ticket

    Ticket = apps.get_model("tickets", "Ticket")
    projekt = Project.objects.create(user=konten[0], name="A", organization=firma, portal_visible=True)
    ticket = Ticket.objects.create(user=konten[0], title="Drucker", organization=firma)
    link_customer_ticket(firma.id, projekt.id, ticket.id)
    assert [t["title"] for t in customer_project(firma.id, projekt.id)["tickets"]] == ["Drucker"]
    ticket.delete()
    assert TicketLink.objects.filter(ticket_id=ticket.pk).exists()
    assert customer_project(firma.id, projekt.id)["tickets"] == []

