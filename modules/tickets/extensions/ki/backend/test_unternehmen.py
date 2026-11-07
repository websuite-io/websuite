"""
KI an Tickets je Unternehmen (Core 1.3.5, Stufe 3): ein Ticket eines Unternehmens, das das Konto
nicht sieht, gibt es auch fuer die KI nicht - weder als Kontext fuer den Knopf „Vorschlag“
(KI 0.2) noch als Entwurf (KI 0.3). Dieselbe Grenze wie `/api/db`.
"""

import json

import httpx
import pytest
from django.apps import apps
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.outbound import client as outbound
from core.backend.platform.models import Company, CompanyMember, Connection
from core.backend.registry.rights import write_rights

from .models import SuggestedReply

PASSWORD = "geheim-2026-x"


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    cache.clear()


@pytest.fixture
def dienst(monkeypatch, db):
    requests: list[dict] = []

    def handler(request: httpx.Request):
        if request.url.path.endswith("/chat/completions"):
            requests.append(json.loads(request.content))
            body = b'data: {"choices":[{"delta":{"content":"Gern"}}]}\n\ndata: [DONE]\n\n'
            return httpx.Response(200, content=body, headers={"content-type": "text/event-stream"})
        return httpx.Response(200, json={"data": [{"id": "llama3"}]})

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    Connection.objects.create(kind="ki", label="KI", url="https://ki.example/v1", secret="sk", options={"model": "llama3"})
    return requests


@pytest.fixture
def welt(db):
    """Zwei Unternehmen: anna nur im ersten, cora nur im zweiten; je eine Organisation mit Ticket und Entwurf."""
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    User = get_user_model()
    anna, cora = (User.objects.create_user(n, password=PASSWORD) for n in ("anna", "cora"))
    CompanyMember.objects.create(user=anna, company=erste)
    CompanyMember.objects.create(user=cora, company=zweite)
    write_rights(django_settings.DATA_DIR, {"users": {"anna": ["ki.chat"], "cora": ["ki.chat"]}})
    Organization = apps.get_model("crm", "Organization")
    Ticket = apps.get_model("tickets", "Ticket")
    with acting_as(anna):
        acme = Organization.objects.create(user=anna, name="Acme", company=erste)
        eigen = Ticket.objects.create(user=anna, title="Drucker bei Acme", organization=acme)
    with acting_as(cora):
        moto = Organization.objects.create(user=cora, name="Moto GmbH", company=zweite)
        fremd = Ticket.objects.create(user=cora, title="Geheimes bei Moto", description="Vertraulich.", organization=moto)
    for ticket in (eigen, fremd):
        SuggestedReply.objects.create(ticket=ticket, status=SuggestedReply.DRAFT, text=f"Entwurf zu {ticket.title}")
    return {"anna": anna, "cora": cora, "eigen": eigen, "fremd": fremd}


def login(username: str) -> Client:
    client = Client()
    assert client.login(username=username, password=PASSWORD)
    return client


def kontext(client, ticket):
    return client.post("/api/ki/suggest/context", content_type="application/json",
                       data=json.dumps({"kind": "tickets.ticket", "id": str(ticket.id), "field": "reply"}))


def test_vorschlag_nur_fuer_tickets_des_eigenen_unternehmens(dienst, welt):
    anna = login("anna")
    assert kontext(anna, welt["eigen"]).status_code == 200
    response = kontext(anna, welt["fremd"])
    assert response.status_code == 404 and "Geheimes" not in response.content.decode()
    vorschlag = anna.post("/api/ki/suggest", content_type="application/json",
                          data=json.dumps({"kind": "tickets.ticket", "id": str(welt["fremd"].id), "field": "reply"}))
    assert vorschlag.status_code == 404
    assert "Vertraulich" not in json.dumps(dienst, ensure_ascii=False)
    # Die andere Seite sieht ihr eigenes.
    assert kontext(login("cora"), welt["fremd"]).status_code == 200


def test_entwurf_nur_fuer_tickets_des_eigenen_unternehmens(dienst, welt):
    anna = login("anna")
    eigen = anna.get(f"/api/tickets-ki/drafts/{welt['eigen'].id}")
    assert eigen.status_code == 200 and eigen.json()["draft"]["text"] == "Entwurf zu Drucker bei Acme"
    fremd = f"/api/tickets-ki/drafts/{welt['fremd'].id}"
    assert anna.get(fremd).status_code == 404
    assert anna.post(f"{fremd}/accept").status_code == 404
    assert anna.post(f"{fremd}/discard").status_code == 404
    assert SuggestedReply.objects.get(ticket=welt["fremd"]).status == SuggestedReply.DRAFT
    assert login("cora").get(fremd).json()["draft"]["status"] == "draft"
