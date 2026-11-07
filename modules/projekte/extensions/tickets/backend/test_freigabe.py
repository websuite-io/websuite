"""Die Zuordnungen Ticket -> Projekt tragen Daten der Tickets - nur fuer Konten, die die Tickets sehen duerfen."""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from .models import TicketLink

Project = apps.get_model("projekte", "Project")


@pytest.fixture
def konten(db):
    User = get_user_model()
    return User.objects.create_user("anna", password="geheim123"), User.objects.create_user("ben", password="geheim123")


@pytest.fixture
def firma(konten):
    return apps.get_model("crm", "Organization").objects.create(user=konten[0], name="Acme")


def post(client, url, row):
    return client.post(url, data=json.dumps(row), content_type="application/json")


def test_ohne_freigabe_fuer_tickets_keine_zuordnungen(client, konten, firma, settings, tmp_path):
    """Wer die Projekte sieht, aber nicht die Tickets, liest auch über die Zuordnungen keine Tickets."""
    from core.backend.registry.access import write_access

    settings.DATA_DIR = tmp_path
    Ticket = apps.get_model("tickets", "Ticket")
    ticket = Ticket.objects.create(user=konten[0], title="Vertraulich", organization=firma)
    assert TicketLink.objects.filter(ticket=ticket).exists()
    write_access(settings.DATA_DIR, {"tickets": ("support",)})  # anna ist nicht in „support“
    assert client.login(username="anna", password="geheim123")
    response = client.get("/api/db/projekte_ticket_links")
    assert response.status_code == 404
    assert b"Vertraulich" not in response.content
    projekt = Project.objects.create(user=konten[0], name="B", organization=firma)
    assert post(client, "/api/db/projekte_ticket_links",
                {"project_id": str(projekt.id), "ticket_id": str(ticket.id)}).status_code == 404
    write_access(settings.DATA_DIR, {})
    assert [l["ticket_title"] for l in client.get("/api/db/projekte_ticket_links").json()] == ["Vertraulich"]
