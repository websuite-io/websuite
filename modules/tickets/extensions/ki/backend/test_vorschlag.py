"""KI-Vorschläge für Tickets: was als Kontext hinausgeht, wer ihn bekommt, aus heisst aus - ohne Netz."""

import json

import httpx
import pytest
from django.apps import apps
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client

from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from core.backend.registry.access import write_access
from core.backend.registry.rights import write_rights
from core.backend.registry.state import ModuleState, write_state

PASSWORD = "geheim-2026-x"
KEY = "sk-tickets-ki"


class Dienst:
    """Ein OpenAI-kompatibler Dienst, der „Gern“ antwortet und sich merkt, was er bekam."""

    def __init__(self):
        self.requests: list[dict] = []

    def handler(self, request: httpx.Request):
        if request.url.path.endswith("/chat/completions"):
            self.requests.append(json.loads(request.content))
            body = b'data: {"choices":[{"delta":{"content":"Gern"}}]}\n\ndata: [DONE]\n\n'
            return httpx.Response(200, content=body, headers={"content-type": "text/event-stream"})
        return httpx.Response(200, json={"data": [{"id": "llama3"}]})


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def dienst(monkeypatch, db):
    cache.clear()
    fake = Dienst()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    Connection.objects.create(kind="ki", label="KI", url="https://ki.example/v1", secret=KEY, options={"model": "llama3"})
    return fake


@pytest.fixture
def ticket(db):
    User = get_user_model()
    ben = User.objects.create_user("ben", first_name="Ben", last_name="Team")
    org = apps.get_model("crm", "Organization").objects.create(user=ben, name="Acme")
    contact = apps.get_model("crm", "Contact").objects.create(user=ben, organization=org, first_name="Anna",
                                                               last_name="Kundin")
    Ticket = apps.get_model("tickets", "Ticket")
    Event = apps.get_model("tickets", "TicketEvent")
    found = Ticket.objects.create(user=ben, title="Drucker streikt", description="Seit Montag kein Druck.",
                                  organization=org, contact=contact)
    Event.objects.create(ticket=found, user=None, kind="comment", body="Bitte schnell!", public=True,
                         from_customer=True, author_name="Anna Kundin")
    Event.objects.create(ticket=found, user=ben, kind="comment", body="Toner bestellt, kommt Freitag.", public=True)
    Event.objects.create(ticket=found, user=ben, kind="comment", body="Kunde zahlt schlecht - intern!", public=False)
    return found


def konto(username, *, staff=False, rights=True) -> Client:
    get_user_model().objects.create_user(username, password=PASSWORD, is_staff=staff)
    if rights:
        write_rights(django_settings.DATA_DIR, {"users": {username: ["ki.chat"]}})
    client = Client()
    assert client.login(username=username, password=PASSWORD)
    return client


def body(ticket, **extra):
    return json.dumps({"kind": "tickets.ticket", "id": str(ticket.id), "field": "reply", **extra})


def kontext(client, ticket, **extra):
    return client.post("/api/ki/suggest/context", data=body(ticket, **extra), content_type="application/json")


def vorschlag(client, ticket, **extra):
    return client.post("/api/ki/suggest", data=body(ticket, **extra), content_type="application/json")


def test_kontext_ohne_interne_notizen(dienst, ticket):
    anna = konto("anna")
    response = kontext(anna, ticket)
    assert response.status_code == 200
    data = response.json()
    text = data["text"]
    assert "Drucker streikt" in text and "Seit Montag kein Druck." in text
    assert "Bitte schnell!" in text and "Kunde Anna Kundin" in text
    assert "Toner bestellt, kommt Freitag." in text and "Team (Ben)" in text
    assert "intern!" not in text
    assert "Ansprechpartner: Anna Kundin" in text and "Organisation: Acme" in text
    assert data["title"].endswith("Drucker streikt")
    assert data["options"][0]["name"] == "internal" and data["options"][0]["value"] is False
    assert not dienst.requests


def test_interne_notizen_nur_per_schalter(dienst, ticket):
    anna = konto("anna")
    data = kontext(anna, ticket, options={"internal": True}).json()
    assert "Kunde zahlt schlecht - intern!" in data["text"] and "interne Notiz" in data["text"]
    assert "zitiere sie nicht" in data["task"]
    assert data["options"][0]["value"] is True


def test_vorschlag_bekommt_genau_den_gezeigten_kontext(dienst, ticket):
    anna = konto("anna")
    shown = kontext(anna, ticket).json()
    response = vorschlag(anna, ticket, instruction="kurz")
    assert response.status_code == 200
    assert b"Gern" in b"".join(response.streaming_content)
    system, frage = dienst.requests[0]["messages"]
    assert system["content"].endswith(shown["task"])
    assert frage["content"] == shown["text"] + "\n\nAnweisung: kurz"
    assert "intern!" not in json.dumps(dienst.requests)


def test_unbekanntes_und_unsichtbares_ticket_404(dienst, ticket):
    anna = konto("anna")
    other = json.dumps({"kind": "tickets.ticket", "id": "00000000-0000-0000-0000-000000000000", "field": "reply"})
    assert anna.post("/api/ki/suggest", data=other, content_type="application/json").status_code == 404
    assert anna.post("/api/ki/suggest", data=json.dumps({"kind": "tickets.ticket", "id": "kaputt", "field": "reply"}),
                     content_type="application/json").status_code == 404
    # Die Tickets nur fuer eine Gruppe, in der Anna nicht ist: das Ticket gibt es fuer sie nicht.
    write_access(django_settings.DATA_DIR, {"tickets": ("support",)})
    assert vorschlag(anna, ticket).status_code == 404
    assert kontext(anna, ticket).status_code == 404
    assert not dienst.requests


def test_ohne_recht_403(dienst, ticket):
    anna = konto("anna", rights=False)
    assert kontext(anna, ticket).status_code == 403
    assert vorschlag(anna, ticket).status_code == 403


def test_portal_konto_kommt_nicht_hin(dienst, ticket):
    from core.backend.platform.portal import create_portal_user

    create_portal_user(username="kunde", email="k@example.org", password=PASSWORD, module="kundenportal",
                       subject=str(ticket.organization_id))
    write_rights(django_settings.DATA_DIR, {"users": {"kunde": ["ki.chat"]}})
    client = Client()
    assert client.login(username="kunde", password=PASSWORD)
    # Die Tuer des Portals laesst ein Portal-Konto gar nicht zur KI; der Kontext gaebe ihm auch nichts.
    assert vorschlag(client, ticket).status_code in (403, 404)
    assert kontext(client, ticket).status_code in (403, 404)
    assert not dienst.requests


def test_aus_heisst_aus(dienst, ticket, settings):
    anna = konto("anna")
    assert kontext(anna, ticket).status_code == 200
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"tickets.ki"})))
    assert kontext(anna, ticket).status_code == 404
    assert vorschlag(anna, ticket).status_code == 404
    assert not dienst.requests
    # Und im Browser gibt es die Erweiterung nicht mehr - ihr Beitrag zum Platz und damit der Knopf fehlen.
    assert "tickets.ki" not in anna.get("/api/modules/enabled").json()["enabled"]
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset()))
    assert "tickets.ki" in anna.get("/api/modules/enabled").json()["enabled"]
