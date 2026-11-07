"""
Helpdesk je Unternehmen (Core 1.3.5, Stufe 6): jedes Unternehmen hat seine eigene Konfiguration
(Verbindung, Kunden, Stand). Tickets landen im Unternehmen ihrer Konfiguration, nur seine gehen hinueber.
"""

import json

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.database.companies import first_company
from core.backend.outbound import client as outbound
from core.backend.platform.models import Company, Connection
from core.backend.registry import SCHEDULES
from modules.tickets.public import upsert_external_ticket

from . import sync
from .models import CustomerMapping, HelpdeskSettings, Outbox
from .test_helpdesk import PASSWORD, FakeHelpdesk, Ticket, helpdesk, welt  # noqa: F401 - Fixtures

__all__ = ["helpdesk", "welt"]


@pytest.fixture
def zwei(welt, helpdesk, monkeypatch):
    """Ein zweites Unternehmen OpenMoto mit eigenem Helpdesk - der kennt auch ein Ticket „1“ von „Acme“."""
    zweiter = FakeHelpdesk()
    zweiter.tickets["1"]["subject"] = "Drucker drüben"

    def handler(request):
        return (zweiter if request.url.host == "hd2.example" else helpdesk).handler(request)

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    om = Company.objects.create(name="OpenMoto", short="OM", position=1)
    verbindung = Connection.objects.create(kind="frappe", label="Helpdesk OM", url="https://hd2.example", secret="geheim",
                                           options={"api_key": "key", "public_url": "https://helpdesk2.example"})
    einstellung = HelpdeskSettings.objects.create(company=om, connection_id=str(verbindung.id))
    return {"om": om, "helpdesk": zweiter, "einstellung": einstellung, "verbindung": verbindung}


def put(client, body, query=""):
    return client.put(f"/api/tickets/helpdesk/settings{query}", data=json.dumps(body), content_type="application/json")


def test_gleicher_name_in_zwei_helpdesks_sind_zwei_tickets(welt, zwei):
    assert zwei["einstellung"].pk == 2
    sync.run()
    erstes, zweites = Ticket.objects.get(external_id="1"), Ticket.objects.get(external_id="2:1")
    assert (erstes.company_id, erstes.title) == (first_company().pk, "Drucker spinnt")
    assert (zweites.company_id, zweites.title) == (zwei["om"].pk, "Drucker drüben")
    # Kunden je Konfiguration - „Acme“ gibt es zweimal.
    assert CustomerMapping.objects.filter(customer="Acme").count() == 2


def test_fehler_eines_helpdesk_haelt_den_anderen_nicht_auf(welt, helpdesk, zwei):
    helpdesk.down = True
    with pytest.raises(Exception):
        sync.run()
    erste, zweite = HelpdeskSettings.objects.order_by("pk")
    assert "nicht erreichbar" in erste.last_error and zweite.last_error == ""
    assert Ticket.objects.filter(external_id="2:1").exists() and not Ticket.objects.filter(external_id="1").exists()


def test_tickets_gehen_in_den_helpdesk_ihres_unternehmens(welt, helpdesk, zwei, django_capture_on_commit_callbacks):
    sync.run()
    with django_capture_on_commit_callbacks(execute=True):
        Ticket.objects.create(title="Hier", organization=welt["acme"])
        drueben = Ticket.objects.create(title="Drüben", organization=welt["acme"], company=zwei["om"])
    assert any(t["subject"] == "Hier" for t in helpdesk.tickets.values())
    assert not any(t["subject"] == "Hier" for t in zwei["helpdesk"].tickets.values())
    angelegt = zwei["helpdesk"].ticket("Drüben")
    assert Ticket.objects.get(pk=drueben.pk).external_id == f"2:{angelegt['name']}"

    # Ein Statuswechsel am Ticket „2:1“ trifft im zweiten Helpdesk das Ticket „1“, nicht das im ersten.
    om_ticket = Ticket.objects.get(external_id="2:1")
    with django_capture_on_commit_callbacks(execute=True):
        om_ticket.status = "done"
        om_ticket.save()
    assert zwei["helpdesk"].tickets["1"]["status"] == "Resolved" and helpdesk.tickets["1"]["status"] == "Open"

    # Liegt er brach, wartet der Eintrag in der Warteschlange seiner Konfiguration.
    zwei["helpdesk"].down = True
    with django_capture_on_commit_callbacks(execute=True):
        Ticket.objects.create(title="Später", organization=welt["acme"], company=zwei["om"])
    assert Outbox.objects.get().settings_id == zwei["einstellung"].pk


def test_ohne_konfiguration_geht_nichts_hinueber(welt, helpdesk, django_capture_on_commit_callbacks):
    om = Company.objects.create(name="OpenMoto", short="OM", position=1)
    with django_capture_on_commit_callbacks(execute=True):
        Ticket.objects.create(title="OM", organization=welt["acme"], company=om)
    assert not Outbox.objects.exists() and not any(t["subject"] == "OM" for t in helpdesk.tickets.values())


def test_ticket_eines_anderen_unternehmens_wird_uebersprungen(welt, helpdesk, zwei):
    upsert_external_ticket("helpdesk", "1", organization_id=welt["acme"].id, title="Alt", description="",
                           status="waiting", company_id=zwei["om"].pk)
    sync.run()
    alt = Ticket.objects.get(external_id="1")
    assert (alt.title, alt.status, alt.company_id) == ("Alt", "waiting", zwei["om"].pk)
    assert HelpdeskSettings.objects.get(pk=1).last_report["skipped"] == 1


def test_einstellungen_je_unternehmen(client, welt, zwei):
    assert client.login(username="chefin", password=PASSWORD)
    stand = client.get("/api/tickets/helpdesk/settings").json()
    assert stand["company_id"] == str(first_company().pk)
    assert [(c["company_name"], c["ready"]) for c in stand["companies"]] == [(first_company().name, True), ("OpenMoto", True)]
    om = str(zwei["om"].pk)
    assert client.get(f"/api/tickets/helpdesk/settings?company_id={om}").json()["connection_id"] == str(zwei["verbindung"].id)
    assert put(client, {"company_id": om, "interval_minutes": 7}).json()["interval_minutes"] == 7
    assert HelpdeskSettings.objects.get(pk=1).interval_minutes == 2
    assert SCHEDULES["tickets.helpdesk.sync"].interval_minutes() == 2  # der kleinste Abstand
    lauf = client.post(f"/api/tickets/helpdesk/sync?company_id={om}").json()
    assert lauf["run"]["state"] == "done" and lauf["company_id"] == om
    assert Ticket.objects.filter(external_id="2:1").exists() and not Ticket.objects.filter(external_id="1").exists()


def test_fremdes_unternehmen_gibt_es_nicht(client, welt, zwei):
    assert client.login(username="chefin", password=PASSWORD)
    assert client.put("/api/companies/active", data=json.dumps({"company": str(first_company().pk)}),
                      content_type="application/json").status_code == 200
    om = str(zwei["om"].pk)
    assert client.get(f"/api/tickets/helpdesk/settings?company_id={om}").status_code == 404
    assert put(client, {"company_id": om, "interval_minutes": 3}).status_code == 404
    assert client.post(f"/api/tickets/helpdesk/sync?company_id={om}").status_code == 404
    assert HelpdeskSettings.objects.get(company_id=om).interval_minutes == 2


def test_neues_unternehmen_nur_frisch_angemeldet(client, welt):
    from core.backend.accounts.reauth import SESSION_KEY

    om = Company.objects.create(name="OpenMoto", short="OM", position=1)
    assert client.login(username="chefin", password=PASSWORD)
    assert client.get(f"/api/tickets/helpdesk/settings?company_id={om.pk}").json()["connection_id"] == ""
    assert not HelpdeskSettings.objects.filter(company=om).exists()
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    response = put(client, {"company_id": str(om.pk), "connection_id": str(welt["verbindung"].id)})
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    assert not HelpdeskSettings.objects.filter(company=om).exists()


def test_link_in_den_helpdesk_des_unternehmens(client, welt, zwei):
    sync.run()
    assert client.login(username="chefin", password=PASSWORD)
    om_ticket = Ticket.objects.get(external_id="2:1")
    assert client.get(f"/api/tickets/helpdesk/link?ticket_id={om_ticket.id}").json() == {
        "url": "https://helpdesk2.example/helpdesk/tickets/1", "linked": True}


def test_link_nur_zu_tickets_die_das_konto_sieht(client, welt, zwei):
    """Ein Konto des Teams, das nur das erste Unternehmen sieht, erfaehrt nichts ueber Tickets von OpenMoto."""
    sync.run()
    get_user_model().objects.create_user("ben", password=PASSWORD)
    assert client.login(username="ben", password=PASSWORD)
    eigenes = Ticket.objects.get(external_id="1")
    fremdes = Ticket.objects.get(external_id="2:1")
    assert client.get(f"/api/tickets/helpdesk/link?ticket_id={eigenes.id}").json()["linked"] is True
    antwort = client.get(f"/api/tickets/helpdesk/link?ticket_id={fremdes.id}")
    assert antwort.status_code == 404 and "helpdesk2" not in antwort.content.decode()
    assert client.get("/api/tickets/helpdesk/link?ticket_id=kaputt").status_code == 404
    # Die Liste: der Helpdesk des Unternehmens, das das Konto sieht.
    assert client.get("/api/tickets/helpdesk/link").json()["url"] == "https://helpdesk.example/helpdesk/tickets"


def test_herkunft_mit_kurzzeichen_wird_weggelassen():
    for nummer in ("T3", "O3305PR1T2", "OM-T3", "OM-O13418PR1T1", "WS2-T12"):
        assert sync.ORIGIN_RE.sub("", f"Text\n\n— {nummer} aus der WebSuite") == "Text", nummer
    assert sync.ORIGIN_RE.sub("", "Text\n\n— om-T3 aus der WebSuite") != "Text"
