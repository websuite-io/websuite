"""Onboarding der Tickets (Core 1.3.8): ein geuebtes Ticket hinterlaesst nichts, ein echtes hakt den Schritt ab."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.registry import ONBOARDING_CHECKS

from .models import Ticket, TicketEvent

UEBEN = {"HTTP_X_MODULSTACK_PRACTICE": "1"}


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def anna(client, db):
    user = get_user_model().objects.create_user("anna", password="geheim123", is_staff=True)
    assert client.login(username="anna", password="geheim123")
    return user


def anlegen(client, **extra):
    return client.post("/api/db/tickets_tickets", data=json.dumps({"title": "Drucker streikt"}),
                       content_type="application/json", **extra)


def test_geuebt_bleibt_nichts(client, anna):
    antwort = anlegen(client, **UEBEN)
    assert antwort.status_code == 200, antwort.content
    assert antwort["X-Modulstack-Practice"] == "1"
    assert not Ticket.all_objects.exists() and not TicketEvent.objects.exists()
    assert ONBOARDING_CHECKS["tickets.ticket-anlegen"].check(anna) is False


def test_echt_angelegt_ist_der_schritt_erledigt(client, anna):
    assert anlegen(client).status_code == 200
    assert ONBOARDING_CHECKS["tickets.ticket-anlegen"].check(anna) is True
    assert ONBOARDING_CHECKS["tickets.antworten"].check(anna) is False


def test_geuebte_antwort_bleibt_nicht(client, anna):
    ticket = anlegen(client).json()[0]
    vorher = TicketEvent.objects.count()
    antwort = client.post(f"/api/tickets/{ticket['id']}/comments", data=json.dumps({"body": "Geht wieder?", "public": True}),
                          content_type="application/json", **UEBEN)
    assert antwort.status_code == 200, antwort.content
    assert antwort["X-Modulstack-Practice"] == "1"
    assert TicketEvent.objects.count() == vorher
    assert ONBOARDING_CHECKS["tickets.antworten"].check(anna) is False
    # Anhaenge gehen im Uebungsmodus nicht (Dateien).
    assert client.post(f"/api/tickets/{ticket['id']}/attachments", data={}, **UEBEN).status_code == 409
