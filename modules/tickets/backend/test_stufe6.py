"""
Tickets je Unternehmen, Stufe 6 (Core 1.3.5): Kurzzeichen vor der Nummer und Fristen je Unternehmen.

- Mit „Kurzzeichen vor die Nummer“ beginnen neue Tickets eines Unternehmens mit `OM-` und zaehlen je
  Unternehmen - auch an einer Organisation der gemeinsamen Kartei; bestehende Nummern bleiben.
- Fristen: gemeinsam und je Unternehmen; die Ampel rechnet mit denen des Tickets; fremde Fristen
  weder lesbar noch schreibbar.
"""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.database.actor import acting_as

from . import sla
from .models import Ticket, TicketSla
from .renumber import replace_parent_prefix
from .test_unternehmen import PASSWORD, login, ohne_projekte, send, welt  # noqa: F401 - Fixtures

__all__ = ["ohne_projekte", "welt"]


@pytest.fixture
def mit_kurzzeichen(welt):
    zweite = welt["zweite"]
    zweite.number_prefix = True
    zweite.save()
    return welt


def test_neue_nummern_mit_kurzzeichen_und_eigenem_zaehler(mit_kurzzeichen):
    w = mit_kurzzeichen
    acme, moto = w["acme"], w["moto"]
    # Bestehende Nummern bleiben.
    assert Ticket.objects.get(pk=w["neu"].pk).display_id == f"{moto.display_id}T1"
    with acting_as(w["cora"]):
        an_moto = Ticket.objects.create(title="Neu bei OM", organization=moto)
        # Gemeinsame Kartei: dieselbe Organisation, eigener Zaehler je Unternehmen.
        an_acme = Ticket.objects.create(title="OM an Acme", organization=acme, company=w["zweite"])
        ohne = Ticket.objects.create(title="Ohne Organisation", company=w["zweite"])
    with acting_as(w["anna"]):
        erste = Ticket.objects.create(title="A an Acme", organization=acme)
    assert an_moto.display_id == f"OM-{moto.display_id}T1"
    assert an_acme.display_id == f"OM-{acme.display_id}T1"
    assert ohne.display_id == "OM-T1"
    # Das erste Unternehmen zaehlt wie bisher - sein Zaehler sieht OpenMoto nicht.
    assert erste.display_id == f"{acme.display_id}T2"


def test_umnummerieren_der_organisation_nimmt_das_kurzzeichen_mit(mit_kurzzeichen):
    w = mit_kurzzeichen
    with acting_as(w["cora"]):
        ticket = Ticket.objects.create(title="OM", organization=w["moto"])
    old = w["moto"].display_id
    assert replace_parent_prefix(old, "O99999") == 2
    ticket.refresh_from_db()
    assert ticket.display_id == "OM-O99999T1"
    assert Ticket.objects.get(pk=w["neu"].pk).display_id == "O99999T1"


@pytest.fixture
def chefin(welt):
    return get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)


def test_fristen_je_unternehmen(client, welt, chefin):
    erste, zweite = welt["erste"], welt["zweite"]
    login(client, chefin)
    gemeinsam = {"enabled": True, "targets": {"normal": {"response": 600}}}
    assert send(client, "put", "/api/tickets/sla", gemeinsam).json()["own"] is False
    om = send(client, "put", "/api/tickets/sla", {"enabled": True, "targets": {"normal": {"response": 30}},
                                                  "company_id": str(zweite.pk)})
    assert om.status_code == 200 and om.json()["own"] is True
    settings = client.get(f"/api/tickets/sla/settings?company_id={erste.pk}").json()
    assert settings["own"] is False and settings["targets"] == {"normal": {"response": 600}}
    assert settings["own_companies"] == [str(zweite.pk)]
    # Die Ampel: cora sieht nur OpenMoto (mit dessen Fristen), anna nur die gemeinsamen.
    login(client, welt["cora"])
    assert client.get("/api/tickets/sla").json()["companies"] == {str(zweite.pk): {"enabled": True, "targets": {"normal": {"response": 30}}, "hours": {}}}
    login(client, welt["anna"])
    assert client.get("/api/tickets/sla").json() == {**gemeinsam, "hours": {}, "companies": {}}
    # Zurueck zu den gemeinsamen.
    login(client, chefin)
    assert client.delete(f"/api/tickets/sla?company_id={zweite.pk}").json()["own"] is False
    assert not TicketSla.objects.exclude(pk=1).exists()
    assert client.delete("/api/tickets/sla").status_code == 400


def test_fristen_fremder_unternehmen_weder_lesbar_noch_schreibbar(client, welt, chefin):
    erste, zweite = welt["erste"], welt["zweite"]
    # Wer kein Admin ist, stellt keine Fristen ein - auch nicht die seines Unternehmens.
    login(client, welt["cora"])
    assert send(client, "put", "/api/tickets/sla", {"enabled": True, "targets": {}, "company_id": str(zweite.pk)}).status_code == 403
    assert client.get(f"/api/tickets/sla/settings?company_id={zweite.pk}").status_code == 403
    # Eine Admin, die gerade OpenMoto gewaehlt hat (`X-Company`), meint kein anderes Unternehmen.
    login(client, chefin)
    head = {"HTTP_X_COMPANY": str(zweite.pk)}
    assert client.get(f"/api/tickets/sla/settings?company_id={erste.pk}", **head).status_code == 404
    assert send(client, "put", "/api/tickets/sla", {"enabled": True, "targets": {}, "company_id": str(erste.pk)},
                **head).status_code == 404
    assert client.delete(f"/api/tickets/sla?company_id={erste.pk}", **head).status_code == 404
    assert send(client, "put", "/api/tickets/sla", {"enabled": True, "targets": {}, "company_id": "kaputt"}).status_code == 404
    assert not TicketSla.objects.exclude(pk=1).exists()


def test_verstrichene_fristen_nach_den_fristen_des_unternehmens(welt):
    TicketSla.objects.update_or_create(pk=1, defaults={"enabled": False, "targets": {}})
    TicketSla.objects.create(company=welt["zweite"], enabled=True, targets={"normal": {"response": 30}})
    vorhin = timezone.now() - timedelta(hours=2)
    Ticket.objects.filter(pk__in=[welt["alt"].pk, welt["neu"].pk]).update(created_at=vorhin)
    assert sla.check() == "1 Fristen verstrichen"
    assert Ticket.objects.get(pk=welt["neu"].pk).response_breached_at is not None
    assert Ticket.objects.get(pk=welt["alt"].pk).response_breached_at is None
