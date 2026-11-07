"""Projekte aus dem NocoDB-Spiegel: PR{Id}, Organisation O{KontaktID}, Produkt, zweiter Lauf, Probe, aus heisst aus."""

import io

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

from modules.crm.public import Organization
from modules.projekte.public import Project

ExternalRecord = apps.get_model("crm_nocodb", "ExternalRecord")
ExternalLink = apps.get_model("crm_nocodb", "ExternalLink")
Product = apps.get_model("leistungen", "Product")


def zeile(table, id_, title="", organization=None, **data):
    record = ExternalRecord.objects.create(table=table, external_id=str(id_), title=title,
                                           data={"Id": id_, "CreatedAt": "2026-08-18 02:45:07+00:00", **data})
    if organization is not None:
        # Seit CRM 0.9 ohne Lead: verknuepft wird die Organisation.
        ExternalLink.objects.create(record=record, organization=organization)
    return record


def befehl(*args) -> str:
    out = io.StringIO()
    call_command("projekte_nocodb_import", *args, stdout=out)
    return out.getvalue()


def aus(settings, *names):
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset(names)))


@pytest.fixture
def spiegel(db):
    anna = get_user_model().objects.create_user("anna", password="geheim123", first_name="Dustin", last_name="Ludwig")
    bittag = Organization.objects.create(user=anna, name="BIT-TAG e.K", number=10012)
    logostics = Organization.objects.create(user=anna, name="logostics", number=13408)
    zeile("Produkte", 1, "1001", ProduktID=1001, Produktname="Webseite")
    Product.objects.create(name="Webseite", number=1001, external_id="1")
    zeile("Projekte", 4, "bit-tag.com", KontaktID=10012, ProduktID=1001, Produkt="1001", ProjektID="10012-1001-4",
          Verantwortlicher="Dustin Ludwig", Doamins="bit-tag.com, bit-tag.org",
          **{"Projekt Name": "bit-tag.com", "GIT-URL": "https://git.example.org/bit-tag"})
    zeile("Projekte", 6, "logostics.eu", organization=logostics, ProjektID="-1001-6", ProduktID=1001,
          **{"Projekt Name": "logostics.eu"})
    zeile("Projekte", 7, "verloren", KontaktID=99999, **{"Projekt Name": "verloren"})
    return {"anna": anna, "bittag": bittag, "logostics": logostics}


def test_nummer_organisation_und_produkt(spiegel):
    text = befehl()
    bittag = Project.objects.get(external_id="4")
    assert bittag.display_id == "O10012P1001PR4" and bittag.number == 4
    assert bittag.organization_id == spiegel["bittag"].pk and bittag.owner == spiegel["anna"]
    assert bittag.status == Project.ACTIVE and "bit-tag.org" in bittag.description and "git.example.org" in bittag.description
    assert bittag.created_at.isoformat().startswith("2026-08-18")
    # ohne KontaktID: die verknuepfte Organisation
    assert Project.objects.get(external_id="6").display_id == "O13408P1001PR6"
    assert not Project.objects.filter(external_id="7").exists()
    assert "Projekte 7 (verloren) - keine Organisation O99999" in text


def test_vergebene_nummer_und_es_zaehlt_dahinter_weiter(spiegel):
    Project.objects.create(name="Schon da", number=4)  # PR4
    text = befehl()
    assert Project.objects.get(external_id="6").display_id == "O13408P1001PR6"  # bekam seine zuerst
    assert Project.objects.get(external_id="4").display_id == "O10012P1001PR7"
    assert "bit-tag.com: PR4 ist schon vergeben - bekommt PR7." in text
    assert Project.objects.create(name="Neu").display_id == "PR8"


def test_zweiter_lauf_legt_nichts_doppelt_an(spiegel):
    befehl()
    record = ExternalRecord.objects.get(table="Projekte", external_id="4")
    record.data = {**record.data, "Projekt Name": "bit-tag.de"}
    record.save()
    text = befehl()
    assert Project.objects.count() == 2
    project = Project.objects.get(external_id="4")
    assert (project.name, project.display_id) == ("bit-tag.de", "O10012P1001PR4")  # die Nummer bleibt
    assert "Neu: 0 · aktualisiert: 1 · unverändert: 1" in text


def test_probe_aendert_nichts(spiegel):
    text = befehl("--probe")
    assert "Neu: 2" in text and Project.objects.count() == 0


def test_ohne_produkte_an_projekten_kein_produkt(spiegel, settings):
    aus(settings, "projekte.leistungen")
    text = befehl()
    assert Project.objects.get(external_id="4").display_id == "O10012PR4"
    assert "projekte.leistungen ist aus - ohne Produkt" in text


def test_aus_heisst_aus(spiegel, settings):
    aus(settings, "projekte.nocodb")
    with pytest.raises(CommandError, match="projekte.nocodb ist aus"):
        befehl()
    aus(settings, "crm.nocodb")
    with pytest.raises(CommandError, match="crm.nocodb"):
        befehl()
    assert Project.objects.count() == 0


def test_zugangsdaten_in_adressen_kommen_nicht_mit():
    """`https://user:token@host` - der Zugang bleibt drüben, die Adresse kommt mit."""
    from .importer import description

    out = description({"GIT-URL": "https://deploy:ghp_GEHEIM123@git.example.org/bit-tag.git",
                       "Doamins": "https://admin:pw@a.example.org ftp://nur-token@b.example.org/x c.example.org"})
    assert "GEHEIM123" not in out and "deploy" not in out and "admin:pw" not in out and "nur-token" not in out
    assert "https://git.example.org/bit-tag.git" in out
    assert "https://a.example.org" in out and "ftp://b.example.org/x" in out and "c.example.org" in out
    # Ohne Zugang bleibt alles, wie es ist - auch eine E-Mail-Adresse.
    assert description({"GIT-URL": "https://git.example.org/x", "Doamins": "info@example.org"}) == (
        "Domains: info@example.org\nGit: https://git.example.org/x")


def test_unternehmen_der_uebernahme(spiegel, settings):
    """`--unternehmen OM` (Core 1.3.5): neue Projekte kommen dorthin; ein unbekanntes bricht ab."""
    from core.backend.platform.models import Company

    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    with pytest.raises(CommandError):
        befehl("--unternehmen", "XX")
    befehl("--unternehmen", "om")
    assert set(Project.objects.values_list("company_id", flat=True)) == {zweite.pk}
