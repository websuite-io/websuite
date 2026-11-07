"""
Antwortvorschlaege mit Freigabe (KI 0.3): der Entwurf entsteht nur als Aufgabe, das Team uebernimmt
oder verwirft, der Kunde sieht nichts, aus heisst aus - gegen einen nachgebauten Dienst, ohne Netz.
"""

import json

import httpx
import pytest
from django.apps import apps
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client

from core.backend.database.actor import acting_as
from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from core.backend.platform.schedules import due, find
from core.backend.platform.portal import create_portal_user
from core.backend.registry.access import write_access
from core.backend.registry.state import ModuleState, write_state
from modules.tickets.public import create_customer_ticket

from . import drafts
from .models import SuggestedReply, TicketsKiSettings

PASSWORD = "geheim-2026-x"


class Dienst:
    def __init__(self):
        self.requests: list[dict] = []
        self.status = 200

    def handler(self, request: httpx.Request):
        if request.url.path.endswith("/chat/completions"):
            self.requests.append(json.loads(request.content))
            if self.status != 200:
                return httpx.Response(self.status, json={"error": {"message": "intern: /srv/geheim"}})
            body = b'data: {"choices":[{"delta":{"content":"Guten Tag, "}}]}\n\ndata: {"choices":[{"delta":{"content":"wir kuemmern uns."}}]}\n\ndata: [DONE]\n\n'
            return httpx.Response(200, content=body, headers={"content-type": "text/event-stream"})
        return httpx.Response(200, json={"data": [{"id": "llama3"}]})


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    cache.clear()


@pytest.fixture
def dienst(monkeypatch, db):
    fake = Dienst()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    Connection.objects.create(kind="ki", label="KI", url="https://ki.example/v1", secret="sk-x", options={"model": "llama3"})
    return fake


@pytest.fixture
def welt(db):
    User = get_user_model()
    admin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True)
    ben = User.objects.create_user("ben", password=PASSWORD, first_name="Ben")
    acme = apps.get_model("crm", "Organization").objects.create(user=admin, name="Acme")
    kunde = create_portal_user(username="kunde", email="k@acme.example", password=PASSWORD, module="kundenportal",
                               subject=str(acme.id), first_name="Kai", last_name="Kunde")
    TicketsKiSettings.objects.update_or_create(pk=1, defaults={"auto_suggest": True})
    return {"admin": admin, "ben": ben, "acme": acme, "kunde": kunde}


def anliegen(welt, title="Drucker streikt", description="Seit Montag kein Druck."):
    """Ein Anliegen so, wie das Portal es anlegt (`create_customer_ticket` im Namen des Kunden)."""
    with acting_as(welt["kunde"]):
        return create_customer_ticket(str(welt["acme"].id), welt["kunde"], title, description)


def team(username="ben") -> Client:
    client = Client()
    assert client.login(username=username, password=PASSWORD)
    return client


def test_entwurf_entsteht_nur_als_aufgabe(dienst, welt):
    ticket = anliegen(welt)
    reply = SuggestedReply.objects.get(ticket_id=ticket["id"])
    assert reply.status == SuggestedReply.PENDING and reply.text == ""
    assert not dienst.requests  # in der Anfrage geht nichts an den Dienst
    Event = apps.get_model("tickets", "TicketEvent")
    Event.objects.create(ticket_id=ticket["id"], user=welt["ben"], kind="comment", body="Kunde nervt - intern", public=False)
    assert drafts.generate_pending() == "1 Vorschläge geschrieben"
    reply.refresh_from_db()
    assert reply.status == SuggestedReply.DRAFT and reply.text == "Guten Tag, wir kuemmern uns."
    sent = json.dumps(dienst.requests, ensure_ascii=False)
    assert "Drucker streikt" in sent and "Seit Montag kein Druck." in sent
    assert "intern" not in sent  # nie interne Notizen - der Entwurf entsteht ohne Schalter
    assert dienst.requests[0]["messages"][0]["role"] == "system"
    assert drafts.generate_pending() == "Nichts zu tun"


def test_kein_entwurf_ohne_einstellung_oder_vom_team(dienst, welt):
    TicketsKiSettings.objects.filter(pk=1).update(auto_suggest=False)
    anliegen(welt)
    assert not SuggestedReply.objects.exists()
    TicketsKiSettings.objects.filter(pk=1).update(auto_suggest=True)
    Ticket = apps.get_model("tickets", "Ticket")
    with acting_as(welt["ben"]):
        Ticket.objects.create(user=welt["ben"], title="Vom Team", organization=welt["acme"])
    assert not SuggestedReply.objects.exists()
    # Zweimal dasselbe Anliegen (etwa ein erneutes Signal): nur ein wartender Entwurf.
    ticket = anliegen(welt)
    anliegen(welt, title="Zweites")
    assert SuggestedReply.objects.filter(ticket_id=ticket["id"]).count() == 1


def test_uebernehmen_und_verwerfen(dienst, welt):
    ticket = anliegen(welt)
    ben = team()
    assert ben.get(f"/api/tickets-ki/drafts/{ticket['id']}").json()["draft"]["status"] == "pending"
    # Uebernehmen geht erst, wenn der Text da ist.
    assert ben.post(f"/api/tickets-ki/drafts/{ticket['id']}/accept").status_code == 404
    drafts.generate_pending()
    draft = ben.get(f"/api/tickets-ki/drafts/{ticket['id']}").json()["draft"]
    assert draft["status"] == "draft" and draft["text"].startswith("Guten Tag")
    tid = ticket["id"]
    response = ben.post(f"/api/tickets-ki/drafts/{tid}/accept")
    assert response.status_code == 200 and response.json() == {"text": "Guten Tag, wir kuemmern uns."}
    assert ben.get(f"/api/tickets-ki/drafts/{ticket['id']}").json() == {"draft": None}
    assert SuggestedReply.objects.get(ticket_id=ticket["id"]).status == SuggestedReply.ACCEPTED
    # Nichts ging an den Kunden: der Verlauf hat nur das Anlegen.
    Event = apps.get_model("tickets", "TicketEvent")
    assert list(Event.objects.filter(ticket_id=ticket["id"]).values_list("kind", flat=True)) == ["created"]
    # Verwerfen
    zweites = anliegen(welt, title="Zweites")
    zid = zweites["id"]
    assert ben.post(f"/api/tickets-ki/drafts/{zid}/discard").status_code == 200
    assert SuggestedReply.objects.get(ticket_id=zweites["id"]).status == SuggestedReply.DISCARDED
    assert ben.post(f"/api/tickets-ki/drafts/{zweites['id']}/discard").status_code == 404


def test_der_kunde_sieht_nichts_vom_entwurf(dienst, welt):
    ticket = anliegen(welt)
    drafts.generate_pending()
    kunde = Client()
    assert kunde.login(username="kunde", password=PASSWORD)
    seite = kunde.get(f"/api/portal/tickets/{ticket['id']}")
    assert seite.status_code == 200 and "Guten Tag" not in seite.content.decode()
    assert kunde.get(f"/api/tickets-ki/drafts/{ticket['id']}").status_code == 403
    assert kunde.post(f"/api/tickets-ki/drafts/{ticket['id']}/accept").status_code == 403


def test_unbekannt_404_und_ohne_zugang_zu_den_tickets_abgewiesen(dienst, welt):
    ticket = anliegen(welt)
    assert team().get("/api/tickets-ki/drafts/00000000-0000-0000-0000-000000000000").status_code == 404
    assert team().get("/api/tickets-ki/drafts/kaputt").status_code == 404
    # Ohne Zugang zu den Tickets weist schon die Freigabe des Moduls ab (403), sonst `_ticket` (404).
    write_access(django_settings.DATA_DIR, {"tickets": ("support",)})
    for response in (team().get(f"/api/tickets-ki/drafts/{ticket['id']}"),
                     team().post(f"/api/tickets-ki/drafts/{ticket['id']}/accept")):
        assert response.status_code in (403, 404) and "Guten Tag" not in response.content.decode()
    assert SuggestedReply.objects.get(ticket_id=ticket["id"]).status == SuggestedReply.PENDING


def test_erledigtes_anliegen_und_fehler_des_dienstes(dienst, welt):
    ticket = anliegen(welt)
    Ticket = apps.get_model("tickets", "Ticket")
    Ticket.objects.filter(pk=ticket["id"]).update(status="done")
    drafts.generate_pending()
    assert SuggestedReply.objects.get(ticket_id=ticket["id"]).status == SuggestedReply.DISCARDED
    zweites = anliegen(welt, title="Zweites")
    dienst.status = 500
    drafts.generate_pending()
    reply = SuggestedReply.objects.get(ticket_id=zweites["id"])
    assert reply.status == SuggestedReply.FAILED and "geheim" not in reply.error and reply.error
    assert team().get(f"/api/tickets-ki/drafts/{zweites['id']}").json() == {"draft": None}
    # Ohne Verbindung: ebenso ein Fehler, ohne Absturz der Aufgabe.
    Connection.objects.all().delete()
    drittes = anliegen(welt, title="Drittes")
    drafts.generate_pending()
    assert SuggestedReply.objects.get(ticket_id=drittes["id"]).status == SuggestedReply.FAILED


def test_hoechstens_fuenf_je_lauf(dienst, welt):
    for i in range(7):
        anliegen(welt, title=f"Anliegen {i}")
    assert drafts.generate_pending() == "5 Vorschläge geschrieben"
    assert SuggestedReply.objects.filter(status=SuggestedReply.PENDING).count() == 2


def test_einstellung_nur_admins(dienst, welt):
    assert team().get("/api/tickets-ki/settings").status_code == 403
    admin = team("chefin")
    assert admin.get("/api/tickets-ki/settings").json()["auto_suggest"] is True
    assert admin.put("/api/tickets-ki/settings", data=json.dumps({"auto_suggest": False}), content_type="application/json").json()["auto_suggest"] is False
    assert admin.put("/api/tickets-ki/settings", data=json.dumps({"auto_suggest": "nein"}), content_type="application/json").status_code == 400


def test_einstellung_je_unternehmen(dienst, welt):
    """Ticket 0.7: ein Unternehmen kann die Entwuerfe fuer sich abschalten - die anderen behalten die gemeinsame."""
    from core.backend.database import companies
    from core.backend.platform.models import Company

    erste = companies.first_company()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    admin = team("chefin")
    body = {"company_id": str(erste.pk), "auto_suggest": False}
    put = admin.put("/api/tickets-ki/settings", data=json.dumps(body), content_type="application/json")
    assert put.status_code == 200 and put.json()["own"] is True
    found = admin.get(f"/api/tickets-ki/settings?company_id={erste.pk}").json()
    assert found["auto_suggest"] is False and found["own"] is True and str(erste.pk) in found["own_companies"]
    assert admin.get(f"/api/tickets-ki/settings?company_id={zweite.pk}").json()["auto_suggest"] is True
    anliegen(welt)  # Acme gehoert dem ersten Unternehmen
    assert not SuggestedReply.objects.exists()
    deleted = admin.delete(f"/api/tickets-ki/settings?company_id={erste.pk}")
    assert deleted.status_code == 200 and deleted.json()["own"] is False
    anliegen(welt, title="Zweites")
    assert SuggestedReply.objects.count() == 1
    assert admin.delete("/api/tickets-ki/settings").status_code == 400


def test_aus_heisst_aus(dienst, welt, settings):
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"tickets.ki"})))
    ticket = anliegen(welt)
    assert not SuggestedReply.objects.exists()  # der Empfaenger ruht
    assert team().get(f"/api/tickets-ki/drafts/{ticket['id']}").status_code in (403, 404)
    assert team("chefin").get("/api/tickets-ki/settings").status_code in (403, 404)
    assert not due(find("tickets.ki.drafts"))  # die Aufgabe ruht
    assert "tickets.ki" not in team().get("/api/modules/enabled").json()["enabled"]
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset()))
    assert team().get(f"/api/tickets-ki/drafts/{ticket['id']}").status_code == 200
    assert due(find("tickets.ki.drafts"))
