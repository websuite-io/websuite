"""Produkte und Leistungen aus dem NocoDB-Spiegel: Zuordnung, Nummern, zweiter Lauf, Probe, Bericht, aus heisst aus."""

import io
from decimal import Decimal

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

from modules.crm.public import Contact, Organization
from modules.leistungen.public import Product, Service

ExternalRecord = apps.get_model("crm_nocodb", "ExternalRecord")
ExternalLink = apps.get_model("crm_nocodb", "ExternalLink")
Project = apps.get_model("projekte", "Project")


def zeile(table, id_, title="", organization=None, contact=None, **data):
    record = ExternalRecord.objects.create(table=table, external_id=str(id_), title=title,
                                           data={"Id": id_, "CreatedAt": "2026-08-17 20:01:02+00:00", **data})
    if organization is not None:
        # Seit CRM 0.9 ohne Lead: die Organisation, optional die Person der Zeile.
        ExternalLink.objects.create(record=record, organization=organization, contact=contact)
    return record


def befehl(*args) -> str:
    out = io.StringIO()
    call_command("leistungen_nocodb_import", *args, stdout=out)
    return out.getvalue()


def aus(settings, *names):
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset(names)))


@pytest.fixture
def spiegel(db):
    anna = get_user_model().objects.create_user("anna", password="geheim123", first_name="Dennis",
                                                last_name="Dorland")
    ads = Organization.objects.create(user=anna, name="ADS-Dorland", number=10015)
    energy = Organization.objects.create(user=anna, name="Ludwig Energy", number=10017)
    stephan = Contact.objects.create(user=anna, organization=energy, first_name="Stephan", last_name="Ludwig")
    zeile("Produkte", 1, "1001", ProduktID=1001, Produktname="Webseite", ProduktKatekorie="Marketing (1)",
          **{"Vorlagen-Ordner": "https://cloud.example.org/vorlagen"})
    zeile("Produkte", 2, "1002", ProduktID=1002, Produktname="OnlineShops", ProduktKatekorie="IT (2)")
    # Verkauf einmalig, verknuepft, mit Kontakt
    zeile("Sales", 1, "3000", organization=energy, contact=stephan, SalesID=4001, Zahlungsart="Einmalzahlung", Zahlstatus="Bezahlt",
          Kontakt="Stephan Ludwig", **{"Preis (Netto)": 3000, "Anzahl Raten": 1})
    # in Raten, ohne Verknuepfung - die Organisation steht hinter „ - “ in der Bezeichnung
    zeile("Sales", 2, "400", SalesID=4002, Zahlungsart="Ratenzahlung", Zahlstatus="Teilzahlung",
          Bezeichnung="Lexware invoice RE0007 - ADS Dorland", Verkaufsdatum="2026-08-08",
          **{"Preis (Netto)": 400, "Anzahl Raten": 4, "Lexware-Belegnummer": "RE0007"})
    # wiederkehrend - dasselbe wie Abo 3007
    zeile("Sales", 3, "19", organization=ads, SalesID=3007, Zahlungsart="Wiederkehrend", Vertragstatus="Aktive",
          Bezeichnung="DFassembly", Startdatum="2025-01-01", **{"Preis (Netto)": 19})
    zeile("Abos", 10, "DFassembly", AboID=3007, Zahlweise="Jährlich", Status="Aktiv", Domain="https://dfassembly.de",
          **{"Produkt Name": "DFassembly", "Preis": 19, "Setter - Closer": "Dennis Dorland"})
    # ein Abo ohne Verkauf
    zeile("Abos", 11, "Server", AboID=3009, Zahlweise="Monatlich", Status="Inaktiv", Kunden="Ludwig Energy",
          Startdatum="2024-06-01", **{"Produkt Name": "Energy Server", "Preis": 49})
    # ein Angebot und eine Zeile ohne Organisation
    zeile("Sales", 4, "100", SalesID=4004, Zahlungsart="Einmalzahlung",
          Bezeichnung="Lexware quotation AG0001 - ADS Dorland", **{"Preis (Netto)": 100,
                                                                    "Lexware-Belegnummer": "AG0001"})
    zeile("Sales", 5, "50", SalesID=4005, Zahlungsart="Einmalzahlung",
          Bezeichnung="Lexware invoice RE0001 - Niemand GmbH", **{"Preis (Netto)": 50})
    return {"anna": anna, "ads": ads, "energy": energy}


def test_produkte_mit_ihrer_nummer(spiegel):
    befehl("--nur", "produkte")
    webseite = Product.objects.get(external_id="1")
    assert (webseite.display_id, webseite.name, webseite.category) == ("P1001", "Webseite", "Marketing")
    assert webseite.template_url == "https://cloud.example.org/vorlagen"
    assert Product.objects.get(external_id="2").display_id == "P1002"
    assert Service.objects.count() == 0


def test_produktnummer_vergeben_kommt_in_den_bericht(spiegel):
    Product.objects.create(name="Schon da", number=1001)
    text = befehl("--nur", "produkte")
    assert Product.objects.get(external_id="1").display_id == "P1003"
    assert "P1001 ist schon vergeben - bekommt P1003" in text


def test_leistungen_zuordnung(spiegel):
    text = befehl()
    ads, energy = spiegel["ads"], spiegel["energy"]

    einmal = Service.objects.get(external_id="Sales/1")
    assert (einmal.organization_id, einmal.billing, einmal.price_net) == (energy.pk, "one_time", Decimal("3000.00"))
    assert einmal.payment_status == "paid" and einmal.contact.first_name == "Stephan"
    assert einmal.title == "Verkauf 4001"

    raten = Service.objects.get(external_id="Sales/2")
    assert (raten.organization_id, raten.billing, raten.installments) == (ads.pk, "installments", 4)
    assert raten.external_ref == "RE0007" and raten.sold_on.isoformat() == "2026-08-08"
    assert raten.payment_status == "open" and "Teilzahlung" in raten.notes
    assert "Sales 2 - ADS Dorland → O10015 ADS-Dorland" in text

    # Verkauf 3007 und Abo 3007 sind eine Leistung - mit der Zahlweise und dem Verkaeufer aus dem Abo.
    abo = Service.objects.get(external_id="Sales/3")
    assert (abo.billing, abo.status, abo.start_date.isoformat()) == ("yearly", "active", "2025-01-01")
    assert abo.sold_by == spiegel["anna"] and "dfassembly.de" in abo.notes
    assert not Service.objects.filter(external_id="Abos/10").exists()

    allein = Service.objects.get(external_id="Abos/11")
    assert (allein.organization_id, allein.billing, allein.status, allein.title) == (
        energy.pk, "monthly", "ended", "Energy Server")

    assert not Service.objects.filter(external_id__in=("Sales/4", "Sales/5")).exists()
    assert "Sales 4 (Lexware quotation AG0001 - ADS Dorland) - Angebot, kein Verkauf" in text
    assert "Sales 5 (Lexware invoice RE0001 - Niemand GmbH) - keine Organisation zu Niemand GmbH" in text
    assert Service.objects.count() == 4


def test_angebote_auf_wunsch_als_geplant(spiegel):
    befehl("--mit-angeboten")
    assert Service.objects.get(external_id="Sales/4").status == "planned"


def test_zweiter_lauf_legt_nichts_doppelt_an_und_gleicht_an(spiegel):
    befehl()
    before = Service.objects.count()
    text = befehl()
    assert Service.objects.count() == before and Product.objects.count() == 2
    assert "Neu: 0 · aktualisiert: 0 · unverändert: 4" in text

    record = ExternalRecord.objects.get(table="Sales", external_id="2")
    record.data = {**record.data, "Zahlstatus": "Bezahlt"}
    record.save()
    text = befehl("--nur", "leistungen")
    assert Service.objects.get(external_id="Sales/2").payment_status == "paid"
    assert "aktualisiert: 1" in text


def test_probe_aendert_nichts(spiegel):
    text = befehl("--probe")
    assert "Neu: 2" in text and "Neu: 4" in text and "Probe" in text
    assert Product.objects.count() == 0 and Service.objects.count() == 0


def test_projekt_der_leistung(spiegel):
    zeile("Projekte", 6, "logostics.eu", **{"Projekt Name": "logostics.eu"})
    projekt = Project.objects.create(name="logostics.eu", organization=spiegel["ads"], external_id="6")
    record = ExternalRecord.objects.get(table="Sales", external_id="2")
    record.data = {**record.data, "Projekte": "logostics.eu"}
    record.save()
    befehl()
    assert Service.objects.get(external_id="Sales/2").project_id == projekt.pk


def test_aus_heisst_aus(spiegel, settings):
    aus(settings, "leistungen.nocodb")
    with pytest.raises(CommandError, match="leistungen.nocodb ist aus"):
        befehl()
    assert Product.objects.count() == 0


def test_ohne_spiegel_nichts(spiegel, settings):
    aus(settings, "crm.nocodb")
    with pytest.raises(CommandError, match="crm.nocodb"):
        befehl()
    assert Product.objects.count() == 0 and Service.objects.count() == 0


def test_uebernommene_leistungen_nicht_im_portal(spiegel):
    """Zuordnung teils nur über Namen - freigegeben wird von Hand, nicht durch die Übernahme."""
    from modules.leistungen.public import customer_services

    befehl()
    raten = Service.objects.get(external_id="Sales/2")  # nur über den Namen zugeordnet
    assert raten.organization_id == spiegel["ads"].pk and raten.portal_visible is False
    assert customer_services(spiegel["ads"].pk) == []
    assert not Service.objects.filter(external_id__gt="", portal_visible=True).exists()

    # Von Hand freigegeben - ein zweiter Lauf lässt die Freigabe an.
    Service.objects.filter(pk=raten.pk).update(portal_visible=True)
    record = ExternalRecord.objects.get(table="Sales", external_id="2")
    record.data = {**record.data, "Zahlstatus": "Bezahlt"}
    record.save()
    befehl()
    raten.refresh_from_db()
    assert raten.portal_visible is True and raten.payment_status == "paid"
