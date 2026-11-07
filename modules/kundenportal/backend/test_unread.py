"""Ungelesen im Portal (0.4): neu ist, was das Team tut, nachdem der Zugang das Anliegen zuletzt sah."""

import json
import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.database.actor import acting_as

PASSWORD = "ein-langes-Passwort-17"


def post(client, url, body=None):
    return client.post(url, data=json.dumps(body or {}), content_type="application/json")


@pytest.fixture
def welt(db, client):
    User = get_user_model()
    admin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True)
    team = User.objects.create_user("ben", password=PASSWORD, first_name="Ben")
    acme = apps.get_model("crm", "Organization").objects.create(user=admin, name="Acme")
    assert client.login(username="chefin", password=PASSWORD)
    passwords = {}
    for name in ("kai", "lea"):
        response = post(client, "/api/kundenportal/accounts", {"organization_id": str(acme.id), "username": name})
        passwords[name] = response.json()["link"].split("#", 1)[1]  # der Anmeldelink
    client.logout()
    return {"team": team, "acme": acme, "passwords": passwords}


def login(client, welt, name):
    client.logout()
    assert post(client, "/api/auth/link", {"secret": welt["passwords"][name]}).status_code == 200
    return client


def team_antwortet(welt, ticket, text="Wir sind dran."):
    apps.get_model("tickets", "TicketEvent").objects.create(ticket=ticket, user=welt["team"], kind="comment",
                                                            body=text, public=True)


def liste(client):
    data = client.get("/api/portal/tickets").json()
    return data["unread"], {t["title"]: t["unread"] for t in data["tickets"]}


def test_neu_bis_zum_oeffnen(client, welt):
    kunde = login(client, welt, "kai")
    ticket_id = post(kunde, "/api/portal/tickets", {"title": "Drucker"}).json()["id"]
    assert liste(kunde) == (0, {"Drucker": False})  # selbst geschrieben ist nie neu

    ticket = apps.get_model("tickets", "Ticket").objects.get(pk=ticket_id)
    team_antwortet(welt, ticket)
    assert liste(kunde) == (1, {"Drucker": True})

    assert kunde.get(f"/api/portal/tickets/{ticket_id}").status_code == 200
    assert liste(kunde) == (0, {"Drucker": False})

    # Die eigene Antwort macht nichts neu, ein Statuswechsel des Teams schon.
    post(kunde, f"/api/portal/tickets/{ticket_id}/replies", {"body": "Danke"})
    assert liste(kunde) == (0, {"Drucker": False})
    with acting_as(welt["team"]):
        ticket.refresh_from_db()
        ticket.status = "waiting"
        ticket.save()
    assert liste(kunde)[0] == 1


def test_je_zugang_und_interne_notizen_nicht(client, welt):
    with acting_as(welt["team"]):
        ticket = apps.get_model("tickets", "Ticket").objects.create(user=welt["team"], title="Server", organization=welt["acme"])
    kunde = login(client, welt, "kai")
    assert liste(kunde)[1] == {"Server": True}  # das Team hat es für den Kunden angelegt
    kunde.get(f"/api/portal/tickets/{ticket.id}")
    apps.get_model("tickets", "TicketEvent").objects.create(ticket=ticket, user=welt["team"], kind="comment",
                                                            body="intern", public=False)
    assert liste(kunde)[1] == {"Server": False}  # eine interne Notiz ist nichts Neues für den Kunden

    team_antwortet(welt, ticket)
    assert liste(kunde)[1] == {"Server": True}
    kunde.get(f"/api/portal/tickets/{ticket.id}")
    assert liste(kunde)[1] == {"Server": False}
    # Was Kai gelesen hat, ist für Lea trotzdem neu.
    assert liste(login(client, welt, "lea"))[1] == {"Server": True}


def test_ein_neuer_zugang_beginnt_ohne_neues(client, welt):
    """Was das Team vor dem Anlegen des Zugangs tat, ist für ihn nicht neu."""
    from core.backend.platform.models import PortalAccount

    with acting_as(welt["team"]):
        ticket = apps.get_model("tickets", "Ticket").objects.create(user=welt["team"], title="Alt", organization=welt["acme"])
    team_antwortet(welt, ticket)
    PortalAccount.objects.filter(user__username="kai").update(created_at=timezone.now())
    assert liste(login(client, welt, "kai"))[1] == {"Alt": False}
