"""Tickets aus dem NocoDB-Spiegel: {Projekt}T{n}, ohne Projekt, Deck, zweiter Lauf, Probe, aus heisst aus."""

import io

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

from modules.crm.public import Organization
from modules.tickets.public import Ticket

ExternalRecord = apps.get_model("crm_nocodb", "ExternalRecord")
Project = apps.get_model("projekte", "Project")
TicketEvent = apps.get_model("tickets", "TicketEvent")


def zeile(table, id_, title="", **data):
    return ExternalRecord.objects.create(table=table, external_id=str(id_), title=title,
                                         data={"Id": id_, "CreatedAt": "2026-08-18 02:22:31+00:00", **data})


def befehl(*args) -> str:
    out = io.StringIO()
    call_command("tickets_nocodb_import", *args, stdout=out)
    return out.getvalue()


def aus(settings, *names):
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset(names)))


@pytest.fixture
def spiegel(db):
    anna = get_user_model().objects.create_user("anna", password="geheim123")
    cardnax = Organization.objects.create(user=anna, name="Cardnax", number=13398)
    projekt = Project.objects.create(user=anna, name="cardnax-protection.com", organization=cardnax, number=2,
                                     external_id="2")
    zeile("Projekte", 2, "cardnax-protection.com", **{"Projekt Name": "cardnax-protection.com"})
    zeile("Tickets", 1, "#1", TicketID="13398-1002-2-1", ProjektID="13398-1002-2", Projekt="cardnax-protection.com")
    zeile("Tickets", 62, "#62", TicketID="13398-1002-2-62", ProjektID="13398-1002-2", Betreff="Shop langsam",
          Inhalt="Seit gestern.", DeckCardId=1900)
    zeile("Tickets", 10, "#10", TicketID="-10", Betreff="Manga Datenbank", DeckCardId=1780)
    zeile("Tickets", 11, "#11", TicketID="-11", Betreff="Schon in Deck", DeckCardId=1781)
    Ticket.objects.create(title="Aus Deck", external_source="nextcloud_deck", external_id="1781")
    return {"cardnax": cardnax, "projekt": projekt}


def test_nummer_im_projekt(spiegel):
    text = befehl()
    prefix = spiegel["projekt"].display_id
    assert prefix == "O13398PR2"
    erstes = Ticket.objects.get(external_source="nocodb", external_id="1")
    assert erstes.display_id == f"{prefix}T1" and erstes.organization_id == spiegel["cardnax"].pk
    assert erstes.title == "Ticket 13398-1002-2-1 aus NocoDB"
    zweites = Ticket.objects.get(external_source="nocodb", external_id="62")
    assert (zweites.display_id, zweites.title, zweites.description) == (f"{prefix}T2", "Shop langsam", "Seit gestern.")
    assert zweites.created_at.isoformat().startswith("2026-08-18")
    # Der Verlauf traegt die Herkunft - Deck und Helpdesk schicken es nicht zurueck.
    assert set(TicketEvent.objects.filter(ticket=zweites).values_list("source", flat=True)) == {"nocodb"}
    assert "Tickets 10 (-10) - ohne Projekt - NocoDB nennt keine Organisation" in text
    assert "Tickets 11 (-11) - schon aus Nextcloud Deck da (Karte 1781)" in text
    assert not Ticket.objects.filter(external_source="nocodb", external_id__in=("10", "11")).exists()


def test_je_projekt_fortlaufend(spiegel):
    """In NocoDB ist das letzte Glied der TicketID die Id ueber alle (…-2-62) - ein Fehler dort;
    uebernommen wird je Projekt fortlaufend in der Reihenfolge der Ids."""
    befehl()
    numbers = Ticket.objects.filter(external_source="nocodb").order_by("number").values_list("display_id", flat=True)
    assert list(numbers) == ["O13398PR2T1", "O13398PR2T2"]


def test_ohne_projekt_auf_wunsch(spiegel):
    befehl("--ohne-projekt")
    ticket = Ticket.objects.get(external_source="nocodb", external_id="10")
    assert ticket.organization_id is None and ticket.display_id.startswith("T")


def test_vorhandene_tickets_im_projekt_zaehlen_mit(spiegel):
    Ticket.objects.create(title="Von Hand", organization=spiegel["cardnax"], project_id=str(spiegel["projekt"].pk))
    befehl()
    numbers = Ticket.objects.filter(external_source="nocodb").order_by("number").values_list("display_id", flat=True)
    assert list(numbers) == ["O13398PR2T2", "O13398PR2T3"]


def test_zweiter_lauf_legt_nichts_doppelt_an(spiegel):
    befehl()
    record = ExternalRecord.objects.get(table="Tickets", external_id="62")
    record.data = {**record.data, "Betreff": "Shop sehr langsam"}
    record.save()
    text = befehl()
    assert Ticket.objects.filter(external_source="nocodb").count() == 2
    assert Ticket.objects.get(external_source="nocodb", external_id="62").title == "Shop sehr langsam"
    assert "Neu: 0 · aktualisiert: 1 · unverändert: 1" in text


def test_probe_aendert_nichts(spiegel):
    text = befehl("--probe")
    assert "Neu: 2" in text and not Ticket.objects.filter(external_source="nocodb").exists()


def test_projekt_nicht_uebernommen(spiegel):
    zeile("Tickets", 3, "#3", TicketID="10012-1001-4-3", ProjektID="10012-1001-4")
    text = befehl()
    assert "Tickets 3 (10012-1001-4-3) - Projekt nicht übernommen" in text


def test_aus_heisst_aus(spiegel, settings):
    aus(settings, "tickets.nocodb")
    with pytest.raises(CommandError, match="tickets.nocodb ist aus"):
        befehl()
    aus(settings, "projekte.tickets")
    with pytest.raises(CommandError, match="projekte.tickets ist aus"):
        befehl()
    aus(settings, "crm.nocodb")
    with pytest.raises(CommandError, match="crm.nocodb"):
        befehl()
    assert not Ticket.objects.filter(external_source="nocodb").exists()
