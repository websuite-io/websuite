"""Mails des Portals: Kunden erfahren von Antworten (ohne Text), das Team von Kunden."""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail

from core.backend.database.actor import acting_as
from core.backend.platform.portal import create_portal_user

PASSWORD = "ein-langes-Passwort-17"


@pytest.fixture
def welt(db, settings):
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    settings.MAIL_CONFIGURED = True
    User = get_user_model()
    chefin = User.objects.create_user("chefin", email="chefin@team.de", password=PASSWORD, is_staff=True)
    ben = User.objects.create_user("ben", email="ben@team.de", password=PASSWORD)
    acme = apps.get_model("crm", "Organization").objects.create(user=chefin, name="Acme")
    kai = create_portal_user(username="kai", email="kai@acme.de", password=PASSWORD, module="kundenportal",
                             subject=str(acme.id), first_name="Kai")
    create_portal_user(username="ohne", email="", password=PASSWORD, module="kundenportal", subject=str(acme.id))
    return {"chefin": chefin, "ben": ben, "acme": acme, "kai": kai}


def post(client, url, body):
    return client.post(url, data=json.dumps(body), content_type="application/json")


def test_neues_anliegen_geht_an_die_admins(client, welt, django_capture_on_commit_callbacks):
    assert client.login(username="kai", password=PASSWORD)
    with django_capture_on_commit_callbacks(execute=True):
        post(client, "/api/portal/tickets", {"title": "Drucker", "description": "Druckt nicht"})
    assert [m.to for m in mail.outbox] == [["chefin@team.de"]]
    assert "Druckt nicht" in mail.outbox[0].body


def test_antwort_des_kunden_an_die_zugeteilte_person(client, welt, django_capture_on_commit_callbacks):
    Ticket = apps.get_model("tickets", "Ticket")
    ticket = Ticket.objects.create(user=welt["ben"], title="VPN", organization=welt["acme"], assigned_to=welt["ben"])
    assert client.login(username="kai", password=PASSWORD)
    with django_capture_on_commit_callbacks(execute=True):
        post(client, f"/api/portal/tickets/{ticket.id}/replies", {"body": "Noch kaputt"})
    assert [m.to for m in mail.outbox] == [["ben@team.de"]]


def test_oeffentliche_antwort_an_den_kunden_ohne_text(client, welt, django_capture_on_commit_callbacks):
    Ticket = apps.get_model("tickets", "Ticket")
    ticket = Ticket.objects.create(user=welt["ben"], title="VPN", organization=welt["acme"])
    assert client.login(username="ben", password=PASSWORD)
    with django_capture_on_commit_callbacks(execute=True):
        post(client, f"/api/tickets/{ticket.id}/comments", {"body": "Geheimer Text", "public": True})
    assert [m.to for m in mail.outbox] == [["kai@acme.de"]]
    assert "Geheimer Text" not in mail.outbox[0].body
    assert f"/kundenportal/ticket/{ticket.id}" in mail.outbox[0].body


def test_interne_notiz_und_aenderungen_schicken_nichts(client, welt, django_capture_on_commit_callbacks):
    Ticket = apps.get_model("tickets", "Ticket")
    with django_capture_on_commit_callbacks(execute=True):
        ticket = Ticket.objects.create(user=welt["ben"], title="VPN", organization=welt["acme"])
    assert client.login(username="ben", password=PASSWORD)
    with django_capture_on_commit_callbacks(execute=True):
        post(client, f"/api/tickets/{ticket.id}/comments", {"body": "intern"})
        with acting_as(welt["ben"]):
            ticket.priority = "high"
            ticket.status = "in_progress"
            ticket.save()
    assert mail.outbox == []


def test_erledigt_benachrichtigt_den_kunden(welt, django_capture_on_commit_callbacks):
    Ticket = apps.get_model("tickets", "Ticket")
    ticket = Ticket.objects.create(user=welt["ben"], title="VPN", organization=welt["acme"])
    with django_capture_on_commit_callbacks(execute=True):
        ticket.status = "done"
        ticket.save()
    assert len(mail.outbox) == 1 and "Erledigt" in mail.outbox[0].body


def test_ohne_smtp_keine_mail(client, welt, settings, django_capture_on_commit_callbacks):
    settings.MAIL_CONFIGURED = False
    assert client.login(username="kai", password=PASSWORD)
    with django_capture_on_commit_callbacks(execute=True):
        post(client, "/api/portal/tickets", {"title": "Drucker"})
    assert mail.outbox == []


def test_einladung_mit_dem_anmeldelink(client, welt):
    """Die Einladung schickt einen neuen Anmeldelink - der alte gilt danach nicht mehr."""
    assert client.login(username="chefin", password=PASSWORD)
    data = post(client, "/api/kundenportal/accounts", {
        "organization_id": str(welt["acme"].id), "username": "neu", "email": "neu@acme.de"}).json()
    assert "password" not in data and "/login/link#" in data["link"]
    user_id = data["account"]["id"]
    assert post(client, f"/api/kundenportal/accounts/{user_id}/invite", {}).status_code == 200
    assert mail.outbox[-1].to == ["neu@acme.de"] and "/login/link#" in mail.outbox[-1].body
    gemailt = mail.outbox[-1].body.split("/login/link#", 1)[1].split()[0]
    client.logout()
    assert post(client, "/api/auth/link", {"secret": data["link"].split("#", 1)[1]}).status_code == 401
    assert post(client, "/api/auth/link", {"secret": gemailt}).status_code == 200


def test_einladung_ohne_smtp(client, welt, settings):
    settings.MAIL_CONFIGURED = False
    assert client.login(username="chefin", password=PASSWORD)
    data = post(client, "/api/kundenportal/accounts", {
        "organization_id": str(welt["acme"].id), "username": "neu", "email": "neu@acme.de"}).json()
    response = post(client, f"/api/kundenportal/accounts/{data['account']['id']}/invite", {})
    assert response.status_code == 400 and data["link"]


def test_jeder_empfaenger_in_seiner_sprache(client, welt, django_capture_on_commit_callbacks):
    """Der Kunde hat Englisch gewaehlt - wer auch immer antwortet, er liest Englisch."""
    from core.backend.platform.models import UserSettings

    UserSettings.objects.create(user=welt["kai"], language="en")
    Ticket = apps.get_model("tickets", "Ticket")
    ticket = Ticket.objects.create(user=welt["ben"], title="VPN", organization=welt["acme"])
    assert client.login(username="ben", password=PASSWORD)
    with django_capture_on_commit_callbacks(execute=True):
        post(client, f"/api/tickets/{ticket.id}/comments", {"body": "x", "public": True})
    assert "there is news on your request" in mail.outbox[0].body
    assert "a reply from the team" in mail.outbox[0].body
