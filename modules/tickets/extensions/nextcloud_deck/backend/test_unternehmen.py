"""
Deck je Unternehmen (Core 1.3.5, Stufe 6): jedes Unternehmen hat seine eigene Konfiguration (Verbindung,
Board, Labels). Karten landen im Unternehmen ihrer Konfiguration, nur seine Tickets gehen auf sein Board.
"""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.database.companies import first_company
from core.backend.platform.models import Company, CompanyMember, Connection
from core.backend.registry import SCHEDULES
from modules.tickets.public import upsert_external_ticket

from . import sync
from .models import CardRef, DeckSettings, LabelMapping, Outbox
from .test_deck import PASSWORD, FakeDeck, Organization, Ticket, deck, welt  # noqa: F401 - Fixtures

__all__ = ["deck", "welt"]


class ZweiDecks:
    """Zwei Nextclouds hinter einer Leitung - unterschieden am Rechner; beide kennen die Karte 100."""

    def __init__(self, erste: FakeDeck, zweite: FakeDeck):
        self.erste, self.zweite = erste, zweite

    def handler(self, request):
        return (self.zweite if request.url.host == "cloud2.example" else self.erste).handler(request)


@pytest.fixture
def zwei(welt, deck, monkeypatch):
    """Ein zweites Unternehmen OpenMoto mit eigener Nextcloud, eigenem Board und dem Label „Acme“."""
    import httpx

    from core.backend.outbound import client as outbound

    zweite_cloud = FakeDeck()
    zweite_cloud.stacks[0]["cards"][0]["title"] = "Drucker drüben"
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(ZweiDecks(deck, zweite_cloud).handler))
    om = Company.objects.create(name="OpenMoto", short="OM", position=1)
    verbindung = Connection.objects.create(kind="nextcloud", label="Cloud OM", url="https://cloud2.example",
                                           secret="app-pass", options={"username": "deck"})
    einstellung = DeckSettings.objects.create(company=om, connection_id=str(verbindung.id), board_id=7, inbox_stack_id=10,
                                              stack_status={"10": "open", "11": "in_progress", "12": "done"})
    LabelMapping.objects.create(settings=einstellung, label_id=1, label_title="Acme", organization=welt["acme"])
    return {"om": om, "cloud": zweite_cloud, "einstellung": einstellung, "verbindung": verbindung}


def put(client, body, query=""):
    return client.put(f"/api/tickets/deck/settings{query}", data=json.dumps(body), content_type="application/json")


def test_gleiche_kartennummer_in_zwei_unternehmen_sind_zwei_tickets(welt, deck, zwei):
    assert zwei["einstellung"].pk == 2 and zwei["einstellung"].prefix == "2:"
    sync.run()
    erstes = Ticket.objects.get(external_id="100")  # die erste Konfiguration wie bisher, ohne Vorsatz
    zweites = Ticket.objects.get(external_id="2:100")
    assert (erstes.company_id, erstes.title) == (first_company().pk, "Drucker spinnt")
    assert (zweites.company_id, zweites.title) == (zwei["om"].pk, "Drucker drüben")
    assert CardRef.objects.filter(card_id=100).count() == 2
    assert all(s.last_error == "" and s.last_sync_at for s in DeckSettings.objects.all())

    # Verschwindet die Karte nur bei OpenMoto, wird nur dessen Ticket erledigt.
    zwei["cloud"].stacks[0]["cards"].clear()
    sync.run()
    erstes.refresh_from_db()
    zweites.refresh_from_db()
    assert (erstes.status, zweites.status) == ("open", "done")


def test_fehler_eines_unternehmens_haelt_das_andere_nicht_auf(welt, deck, zwei):
    zwei["cloud"].down = True
    with pytest.raises(Exception):
        sync.run()
    erste, zweite = DeckSettings.objects.order_by("pk")
    assert erste.last_error == "" and erste.last_report["cards"] == 1
    assert "nicht erreichbar" in zweite.last_error
    assert Ticket.objects.filter(external_id="100").exists() and not Ticket.objects.filter(external_id="2:100").exists()


def test_tickets_gehen_an_die_konfiguration_ihres_unternehmens(welt, deck, zwei, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        hier = Ticket.objects.create(title="Hier", organization=welt["acme"])
        drueben = Ticket.objects.create(title="Drüben", organization=welt["acme"], company=zwei["om"])
    assert any(c["title"] == "Hier" for c in deck.stacks[0]["cards"])
    assert not any(c["title"] == "Hier" for c in zwei["cloud"].stacks[0]["cards"])
    karte = next(c for c in zwei["cloud"].stacks[0]["cards"] if c["title"] == "Drüben")
    assert Ticket.objects.get(pk=drueben.pk).external_id == f"2:{karte['id']}"
    assert CardRef.objects.get(ticket_id=drueben.pk).settings_id == zwei["einstellung"].pk
    assert CardRef.objects.get(ticket_id=hier.pk).settings_id == 1

    # Liegt Deck brach, wartet der Eintrag in der Warteschlange seiner Konfiguration.
    zwei["cloud"].down = True
    with django_capture_on_commit_callbacks(execute=True):
        Ticket.objects.create(title="Später", organization=welt["acme"], company=zwei["om"])
    assert Outbox.objects.get().settings_id == zwei["einstellung"].pk


def test_ohne_konfiguration_geht_nichts_hinueber(welt, deck, django_capture_on_commit_callbacks):
    om = Company.objects.create(name="OpenMoto", short="OM", position=1)
    with django_capture_on_commit_callbacks(execute=True):
        Ticket.objects.create(title="OM", organization=welt["acme"], company=om)
    assert not Outbox.objects.exists() and not any(c["title"] == "OM" for c in deck.stacks[0]["cards"])


def test_upsert_schreibt_nie_in_ein_fremdes_unternehmen(welt):
    om = Company.objects.create(name="OpenMoto", short="OM", position=1)
    angelegt = upsert_external_ticket("nextcloud_deck", "555", organization_id=welt["acme"].id, title="Erst",
                                      description="", status="open", company_id=first_company().pk)
    assert angelegt["created"] and not angelegt["skipped"]
    fremd = upsert_external_ticket("nextcloud_deck", "555", organization_id=welt["acme"].id, title="Überschrieben",
                                   description="", status="done", company_id=om.pk)
    assert fremd == {"id": None, "created": False, "changed": False, "skipped": True}
    ticket = Ticket.objects.get(external_id="555")
    assert (ticket.title, ticket.status, ticket.company_id) == ("Erst", "open", first_company().pk)


def test_karte_eines_ticktes_eines_anderen_unternehmens_wird_uebersprungen(welt, deck, zwei):
    """Die erste Konfiguration gehoerte frueher OpenMoto (Stufe 3) - dessen Tickets bleiben, wie sie sind."""
    upsert_external_ticket("nextcloud_deck", "100", organization_id=welt["acme"].id, title="Alt", description="",
                           status="waiting", company_id=zwei["om"].pk)
    sync.run()
    alt = Ticket.objects.get(external_id="100")
    assert (alt.title, alt.status, alt.company_id) == ("Alt", "waiting", zwei["om"].pk)
    assert DeckSettings.objects.get(pk=1).last_report["skipped"] == 1


def test_einstellungen_je_unternehmen(client, welt, deck, zwei):
    assert client.login(username="chefin", password=PASSWORD)
    stand = client.get("/api/tickets/deck/settings").json()  # unter „Alle“: das erste Unternehmen
    assert stand["company_id"] == str(first_company().pk)
    assert [(c["company_name"], c["ready"]) for c in stand["companies"]] == [(first_company().name, True), ("OpenMoto", True)]
    om = client.get(f"/api/tickets/deck/settings?company_id={zwei['om'].pk}").json()
    assert om["company_id"] == str(zwei["om"].pk) and om["connection_id"] == str(zwei["verbindung"].id)

    # Schreiben trifft nur die Konfiguration des genannten Unternehmens.
    assert put(client, {"company_id": str(zwei["om"].pk), "interval_minutes": 2}).json()["interval_minutes"] == 2
    assert put(client, {"interval_minutes": 7}, f"?company_id={zwei['om'].pk}").json()["interval_minutes"] == 7
    assert DeckSettings.objects.get(pk=1).interval_minutes == 5
    # Der Zeitplan laeuft im kleinsten Abstand der bereiten Konfigurationen.
    assert SCHEDULES["tickets.nextcloud_deck.sync"].interval_minutes() == 5
    DeckSettings.objects.filter(pk=zwei["einstellung"].pk).update(interval_minutes=1)
    assert SCHEDULES["tickets.nextcloud_deck.sync"].interval_minutes() == 1

    # Jetzt abgleichen nur fuer OpenMoto.
    lauf = client.post(f"/api/tickets/deck/sync?company_id={zwei['om'].pk}").json()
    assert lauf["run"]["state"] == "done" and lauf["company_id"] == str(zwei["om"].pk)
    assert Ticket.objects.filter(external_id="2:100").exists() and not Ticket.objects.filter(external_id="100").exists()
    client.post("/api/tickets/deck/sync")
    assert Ticket.objects.filter(external_id="100").exists()


def test_neues_unternehmen_bekommt_seine_konfiguration_frisch_angemeldet(client, welt):
    from core.backend.accounts.reauth import SESSION_KEY

    om = Company.objects.create(name="OpenMoto", short="OM", position=1)
    assert client.login(username="chefin", password=PASSWORD)
    leer = client.get(f"/api/tickets/deck/settings?company_id={om.pk}").json()
    assert (leer["connection_id"], leer["labels"], leer["pending"]) == ("", [], 0)
    assert not DeckSettings.objects.filter(company=om).exists()  # lesen legt nichts an
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    response = put(client, {"company_id": str(om.pk), "connection_id": str(welt["verbindung"].id)})
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    assert not DeckSettings.objects.filter(company=om).exists()
    # Ohne neue Verbindung geht das Speichern ohne frische Anmeldung.
    assert put(client, {"company_id": str(om.pk), "interval_minutes": 10}).status_code == 200
    angelegt = DeckSettings.objects.get(company=om)
    assert angelegt.pk == 2 and not angelegt.ready


def test_fremdes_unternehmen_gibt_es_nicht(client, welt, zwei):
    """Ein Admin, der nur das erste Unternehmen sieht (gewaehlt), liest und schreibt OpenMoto nicht."""
    assert client.login(username="chefin", password=PASSWORD)
    assert client.put("/api/companies/active", data=json.dumps({"company": str(first_company().pk)}),
                       content_type="application/json").status_code == 200
    om = str(zwei["om"].pk)
    assert client.get(f"/api/tickets/deck/settings?company_id={om}").status_code == 404
    assert put(client, {"company_id": om, "interval_minutes": 3}).status_code == 404
    assert put(client, {"interval_minutes": 3}, f"?company_id={om}").status_code == 404
    assert client.post(f"/api/tickets/deck/sync?company_id={om}").status_code == 404
    assert client.get(f"/api/tickets/deck/board?connection_id={zwei['verbindung'].id}&board_id=7&company_id={om}").status_code == 404
    assert put(client, {"company_id": "kaputt"}).status_code == 404
    assert DeckSettings.objects.get(company_id=om).interval_minutes == 5
    stand = client.get("/api/tickets/deck/settings").json()
    assert [c["company_id"] for c in stand["companies"]] == [str(first_company().pk)]


def test_label_nur_mit_passender_organisation(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    antwort = put(client, {"labels": [{"label_id": 2, "organization_id": "00000000-0000-0000-0000-000000000000"}]})
    assert antwort.status_code == 400
