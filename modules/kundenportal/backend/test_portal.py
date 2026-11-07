"""Kunden-Portal: Zugänge nur durch Admins, Kunden sehen nur ihre Organisation und nichts Internes."""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.database.actor import acting_as

PASSWORD = "ein-langes-Passwort-17"


def post(client, url, body=None):
    return client.post(url, data=json.dumps(body or {}), content_type="application/json")


@pytest.fixture
def welt(db):
    """Zwei Firmen, je ein Ticket; das der Acme mit interner Notiz und Antwort."""
    User = get_user_model()
    admin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True, first_name="Clara")
    team = User.objects.create_user("ben", password=PASSWORD, first_name="Ben")
    Organization = apps.get_model("crm", "Organization")
    Ticket = apps.get_model("tickets", "Ticket")
    acme = Organization.objects.create(user=admin, name="Acme")
    fremd = Organization.objects.create(user=admin, name="Fremd GmbH")
    with acting_as(team):
        eigenes = Ticket.objects.create(user=team, title="Drucker", organization=acme)
        fremdes = Ticket.objects.create(user=team, title="Geheim", organization=fremd)
    # Über das Modell, nicht über das Innere der Tickets - die Schichtregel gilt auch für Tests.
    Event = apps.get_model("tickets", "TicketEvent")
    Event.objects.create(ticket=eigenes, user=team, kind="comment", body="Kunde ist schwierig")
    Event.objects.create(ticket=eigenes, user=team, kind="comment", body="Toner ist bestellt", public=True)
    with acting_as(team):
        eigenes.assigned_to = team
        eigenes.save()
    return {"admin": admin, "team": team, "acme": acme, "fremd": fremd, "eigenes": eigenes, "fremdes": fremdes}


@pytest.fixture
def kunde(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    response = post(client, "/api/kundenportal/accounts",
                    {"organization_id": str(welt["acme"].id), "username": "kunde", "email": "k@acme.de", "first_name": "Kai"})
    assert response.status_code == 200, response.content
    # Seit 25.10.2026 ohne Passwort: der Kunde meldet sich über seinen Anmeldelink an.
    secret = response.json()["link"].split("#", 1)[1]
    client.logout()
    assert post(client, "/api/auth/link", {"secret": secret}).status_code == 200
    return client


def test_nur_admins_legen_zugaenge_an(client, welt):
    assert client.login(username="ben", password=PASSWORD)
    response = post(client, "/api/kundenportal/accounts", {"organization_id": str(welt["acme"].id), "username": "x"})
    assert response.status_code == 403
    assert client.get(f"/api/kundenportal/accounts?organization_id={welt['acme'].id}").status_code == 403


def test_der_kunde_sieht_nur_seine_tickets(kunde, welt):
    titles = [t["title"] for t in kunde.get("/api/portal/tickets").json()["tickets"]]
    assert titles == ["Drucker"]
    assert kunde.get("/api/portal/me").json()["organization"] == {"name": "Acme"}


def test_ein_fremdes_ticket_gibt_es_fuer_ihn_nicht(kunde, welt):
    assert kunde.get(f"/api/portal/tickets/{welt['fremdes'].id}").status_code == 404
    assert post(kunde, f"/api/portal/tickets/{welt['fremdes'].id}/replies", {"body": "hallo"}).status_code == 404
    assert kunde.get("/api/portal/tickets/keine-uuid").status_code == 404


def test_keine_internen_notizen_und_keine_aenderungen(kunde, welt):
    ticket = kunde.get(f"/api/portal/tickets/{welt['eigenes'].id}").json()
    bodies = [e["body"] for e in ticket["history"] if e["kind"] == "comment"]
    assert bodies == ["Toner ist bestellt"]
    assert {e["kind"] for e in ticket["history"]} == {"created", "comment"}
    text = json.dumps(ticket)
    assert "schwierig" not in text and "assigned" not in text and "priority" not in text and "ben" not in text
    assert [e["author"] for e in ticket["history"] if e["kind"] == "comment"] == ["Ben"]


def test_anlegen_und_antworten(kunde, welt):
    Ticket = apps.get_model("tickets", "Ticket")
    neu = post(kunde, "/api/portal/tickets", {"title": "VPN geht nicht", "description": "Seit heute"}).json()
    ticket = Ticket.objects.get(pk=neu["id"])
    assert ticket.organization_id == welt["acme"].id
    assert ticket.events.get(kind="created").from_customer is True
    antwort = post(kunde, f"/api/portal/tickets/{neu['id']}/replies", {"body": "Noch da?"})
    assert antwort.status_code == 200, antwort.content
    event = ticket.events.get(kind="comment")
    assert (event.public, event.from_customer) == (True, True)
    assert post(kunde, "/api/portal/tickets", {"title": " "}).status_code == 400


def test_antwort_oeffnet_ein_erledigtes_ticket(kunde, welt):
    eigenes = welt["eigenes"]
    eigenes.status = "done"
    eigenes.save()
    post(kunde, f"/api/portal/tickets/{eigenes.id}/replies", {"body": "Geht doch nicht"})
    eigenes.refresh_from_db()
    assert eigenes.status == "open"


def test_der_kunde_kommt_nicht_an_die_teamseite(kunde, welt):
    assert kunde.get(f"/api/kundenportal/accounts?organization_id={welt['acme'].id}").status_code == 403
    assert kunde.get("/api/db/tickets_tickets").status_code == 403
    assert post(kunde, f"/api/tickets/{welt['eigenes'].id}/comments", {"body": "x", "public": True}).status_code == 403


def test_das_team_kommt_nicht_ins_portal(client, welt):
    assert client.login(username="ben", password=PASSWORD)
    assert client.get("/api/portal/tickets").status_code == 403


def test_sperren_beendet_die_sitzung(kunde, welt, client):
    User = get_user_model()
    kunde_id = User.objects.get(username="kunde").pk
    from django.test import Client

    admin = Client()
    assert admin.login(username="chefin", password=PASSWORD)
    response = admin.put(f"/api/kundenportal/accounts/{kunde_id}", data=json.dumps({"active": False}),
                         content_type="application/json")
    assert response.status_code == 200
    assert kunde.get("/api/portal/tickets").status_code == 401


def test_neues_passwort_und_loeschen(welt, client):
    assert client.login(username="chefin", password=PASSWORD)
    created = post(client, "/api/kundenportal/accounts", {"organization_id": str(welt["acme"].id), "username": "k2"}).json()
    user_id = created["account"]["id"]
    neu = post(client, f"/api/kundenportal/accounts/{user_id}/link").json()["link"]
    assert neu != created["link"]
    assert post(client, f"/api/kundenportal/accounts/{user_id}/password").json()["password"]
    assert client.delete(f"/api/kundenportal/accounts/{user_id}").status_code == 200
    assert not get_user_model().objects.filter(pk=user_id).exists()
    # Nur Zugänge dieses Portals - ein Konto des Teams lässt sich hier nicht löschen.
    assert client.delete(f"/api/kundenportal/accounts/{welt['team'].pk}").status_code == 404


def test_teamkommentar_an_den_kunden(client, welt):
    assert client.login(username="ben", password=PASSWORD)
    response = post(client, f"/api/tickets/{welt['eigenes'].id}/comments", {"body": "Erledigt bald", "public": True})
    assert response.json()["public"] is True
    response = post(client, f"/api/tickets/{welt['eigenes'].id}/comments", {"body": "intern"})
    assert response.json()["public"] is False




# --- Erledigt und Stornieren (0.3) -------------------------------------------


def test_der_kunde_markiert_erledigt_und_storniert(kunde, welt):
    Ticket = apps.get_model("tickets", "Ticket")
    eigenes = welt["eigenes"]
    antwort = post(kunde, f"/api/portal/tickets/{eigenes.id}/resolve")
    assert antwort.status_code == 200 and antwort.json()["status"] == "done"

    zweites = post(kunde, "/api/portal/tickets", {"title": "Rechnung", "description": "falsch"}).json()
    antwort = post(kunde, f"/api/portal/tickets/{zweites['id']}/cancel")
    assert antwort.status_code == 200
    ticket = Ticket.objects.get(pk=zweites["id"])
    assert ticket.status == "done"
    verlauf = kunde.get(f"/api/portal/tickets/{zweites['id']}").json()["history"]
    assert [e["kind"] for e in verlauf][-2:] == ["cancelled", "status_change"]
    assert post(kunde, f"/api/portal/tickets/{zweites['id']}/cancel").status_code == 400  # schon erledigt
    assert post(kunde, f"/api/portal/tickets/{welt['fremdes'].id}/resolve").status_code == 404


def test_anmeldelinks_stellt_nur_ein_admin_aus(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    created = post(client, "/api/kundenportal/accounts", {"organization_id": str(welt["acme"].id), "username": "k3"}).json()
    user_id = created["account"]["id"]
    assert created["account"]["password_set"] is False and created["account"]["link_active"] is True
    client.logout()
    assert client.login(username="ben", password=PASSWORD)
    assert post(client, f"/api/kundenportal/accounts/{user_id}/link").status_code == 403
    assert client.delete(f"/api/kundenportal/accounts/{user_id}/link").status_code == 403



def test_geheimnisse_nur_mit_frischer_sitzung_und_nie_mit_schluessel(client, welt):
    """Sicherheits-Review 25.10.2026: Anmeldelink, Einladung und Start-Passwort sind Geheimnisse -
    frische Anmeldung, und mit einem API-Schluessel gar nicht."""
    from django.test import Client

    from core.backend.platform.access import digest, new_secret
    from core.backend.platform.models import ApiKey

    assert client.login(username="chefin", password=PASSWORD)
    user_id = post(client, "/api/kundenportal/accounts",
                   {"organization_id": str(welt["acme"].id), "username": "k4"}).json()["account"]["id"]
    secret = new_secret()
    ApiKey.objects.create(user=welt["admin"], name="skript", prefix=secret[:10], key_hash=digest(secret))
    for pfad in (f"/api/kundenportal/accounts/{user_id}/link", f"/api/kundenportal/accounts/{user_id}/password"):
        mit_schluessel = Client().post(pfad, data="{}", content_type="application/json",
                                       HTTP_AUTHORIZATION=f"Bearer {secret}")
        assert mit_schluessel.status_code in (401, 403), (pfad, mit_schluessel.status_code)
    session = client.session
    session["modulstack_auth_at"] = 0  # wie vor Stunden
    session.save()
    for pfad in (f"/api/kundenportal/accounts/{user_id}/link", f"/api/kundenportal/accounts/{user_id}/password",
                 f"/api/kundenportal/accounts/{user_id}/invite"):
        alt = post(client, pfad)
        assert alt.status_code == 403 and alt.json().get("code") == "reauth_required", (pfad, alt.status_code)
    neu = post(client, "/api/kundenportal/accounts", {"organization_id": str(welt["acme"].id), "username": "k5"})
    assert neu.status_code == 403
