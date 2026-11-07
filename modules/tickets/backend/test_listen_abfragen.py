"""
Die Ticket-Liste ueber `/api/db` mit gleich vielen Abfragen, egal wie viele Zeilen (Core 1.3.8,
Leistungstest): Organisation und Kontakt am Ticket kommen gebuendelt - mit denselben Werten wie vorher.
"""

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext

from core.backend import registry
from core.backend.database import db_api
from core.backend.database.actor import acting_as

from .models import Ticket

PASSWORD = "Richtig-2026-x"


@pytest.fixture
def anna(db, client):
    user = get_user_model().objects.create_user("anna", password=PASSWORD)
    assert client.login(username="anna", password=PASSWORD)
    return user


def anlegen(user, n, start=0):
    Organization = apps.get_model("crm", "Organization")
    Contact = apps.get_model("crm", "Contact")
    with acting_as(user):
        for i in range(start, start + n):
            org = Organization.objects.create(user=user, name=f"Firma {i:03}")
            kontakt = Contact.objects.create(user=user, organization=org, last_name=f"Name {i:03}")
            Ticket.objects.create(user=user, title=f"Drucker {i:03}", organization=org, contact=kontakt,
                                  priority="high")


@pytest.mark.parametrize("path", [
    "/api/db/tickets_tickets?select=*&count=exact&status=in.(open,in_progress,waiting)&order=updated_at.desc&limit=50",
    "/api/db/tickets_tickets?count=exact&priority=eq.high&status=neq.done&order=created_at.desc&limit=50",
    "/api/db/tickets_tickets?count=exact&q=Drucker&order=updated_at.desc&limit=50",
])
def test_zehnmal_so_viele_tickets_gleich_viele_abfragen(client, anna, path):
    anlegen(anna, 3)
    client.get(path)  # Zwischenspeicher fuellen
    counts = []
    for n, start in ((0, 3), (27, 3)):
        anlegen(anna, n, start)
        with CaptureQueriesContext(connection) as captured:
            response = client.get(path)
        assert response.status_code == 200, response.content
        counts.append(len(captured))
    assert len(response.json()) == 30
    assert counts[0] == counts[1] and counts[1] <= 15, counts


def test_dieselben_werte_wie_je_zeile(client, anna):
    anlegen(anna, 3)
    Organization = apps.get_model("crm", "Organization")
    with acting_as(anna):
        Organization.objects.get(name="Firma 001").delete()
    rows = sorted(client.get("/api/db/tickets_tickets").json(), key=lambda r: r["id"])
    table = registry.TABLES["tickets_tickets"]
    vorher = sorted((db_api.serialize(t, table) for t in db_api.base_queryset(table, anna)), key=lambda r: r["id"])
    assert [{k: r[k] for k in v} for r, v in zip(rows, vorher)] == vorher
    assert {(r["title"], r["organization_name"], r["contact_last_name"]) for r in rows} >= {
        ("Drucker 000", "Firma 000", "Name 000"), ("Drucker 002", "Firma 002", "Name 002")}


def test_liste_findet_die_nummer_mit_strichen(client, anna):
    """Die Liste zeigt `O3305T1` als `O3305-T1` (`RecordNumber`) - wer das in die Suche tippt, findet das Ticket."""
    from core.backend.database.numbers import format_number

    anlegen(anna, 2)
    ticket = Ticket.objects.get(title="Drucker 001")
    kurz = format_number(ticket.display_id)
    assert "-" in kurz, ticket.display_id
    rows = client.get(f"/api/db/tickets_tickets?q={kurz}").json()
    assert [r["display_id"] for r in rows] == [ticket.display_id]
