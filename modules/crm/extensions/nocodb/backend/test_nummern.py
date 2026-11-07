"""Nummern nach dem ID-Schema: der Import vergibt `O{KontaktID}`, der Befehl stellt einmal um."""

import io

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

from modules.crm.public import Activity, Contact, Organization

from .nocodb import contact_number, contact_numbers, import_rows
from .test_nocodb import zeile


def test_kontaktid_als_zahl():
    assert contact_number({"KontaktID": 10012}) == 10012
    assert contact_number({"KontaktID": " 10012 "}) == 10012
    assert contact_number({"KontaktID": ""}) is None
    assert contact_number({"KontaktID": "abc"}) is None
    assert contact_number({"KontaktID": True}) is None
    assert contact_number({}) is None


@pytest.mark.django_db
def test_import_vergibt_die_kleinste_kontaktid():
    report = import_rows([zeile(1, KontaktID=10020), zeile(2, Name="Ben Beispiel", KontaktID=10012),
                          zeile(3, Name="Cem", Organisation="Andere AG")])
    beispiel, andere = Organization.objects.get(name="Beispiel GmbH"), Organization.objects.get(name="Andere AG")
    assert beispiel.display_id == "O10012"
    assert andere.display_id == "O10013"  # ohne KontaktID: hinter der hoechsten
    assert report.numbers_taken == []
    assert sorted(Contact.objects.filter(organization=beispiel).values_list("display_id", flat=True)) == ["O10012M1", "O10012M2"]


@pytest.mark.django_db
def test_import_kollision_kommt_hinten_an_und_in_den_bericht():
    Organization.objects.create(name="Schon da", number=10012)
    report = import_rows([zeile(1, KontaktID=10012)])
    org = Organization.objects.get(name="Beispiel GmbH")
    assert org.display_id == "O10013"
    assert report.numbers_taken == [{"name": "Beispiel GmbH", "wanted": "O10012", "got": "O10013"}]


@pytest.mark.django_db
def test_neue_organisation_ohne_nocodb_zaehlt_hinter_der_hoechsten():
    import_rows([zeile(1, KontaktID=10012)])
    assert Organization.objects.create(name="Von Hand").display_id == "O10013"


@pytest.fixture
def bestand(db):
    """Zwei Organisationen mit alten Nummern, eine mit zwei Zeilen aus NocoDB, eine ohne."""
    anna = get_user_model().objects.create_user("anna", password="geheim123")
    # Seit CRM 0.9 stehen die Zeilen an der Organisation (`external_data.rows`), eine je Person.
    a = Organization.objects.create(user=anna, name="Beispiel GmbH", external_data={"rows": [
        {"Id": 1, "KontaktID": 10020}, {"Id": 2, "KontaktID": 10012}]})  # O1
    b = Organization.objects.create(user=anna, name="Ohne NocoDB")  # O2
    Contact.objects.create(user=anna, organization=a, first_name="Anna")
    Activity.objects.create(user=anna, organization=a, kind=Activity.NOTE, summary="Hallo")
    return a, b


def befehl(*args) -> str:
    out = io.StringIO()
    call_command("crm_nummern_umstellen", *args, stdout=out)
    return out.getvalue()


def test_kleinste_kontaktid_je_organisation(bestand):
    a, b = bestand
    assert contact_numbers() == {str(a.pk): 10012}


def test_probe_aendert_nichts(bestand):
    a, _ = bestand
    text = befehl("--probe")
    assert "O1 → O10012" in text and "O2 → O10013" in text
    assert Organization.objects.get(pk=a.pk).display_id == "O1"
    assert Contact.objects.get().display_id == "O1M1"


def test_befehl_stellt_um_und_bricht_beim_zweiten_mal_ab(bestand):
    a, b = bestand
    befehl()
    a.refresh_from_db(), b.refresh_from_db()
    assert (a.display_id, b.display_id) == ("O10012", "O10013")
    assert Contact.objects.get().display_id == "O10012M1"
    assert Activity.objects.filter(organization=a).exists()
    assert not Activity.objects.filter(organization=a).exclude(display_id__startswith="O10012KH").exists()
    with pytest.raises(CommandError):
        befehl()
    # Mit `--erneut` noch einmal - die Nummern bleiben, wie sie sind.
    assert "unverändert: 2" in befehl("--erneut")
    assert Organization.objects.get(pk=a.pk).display_id == "O10012"


def test_befehl_ohne_kontaktid_bricht_ab(db):
    Organization.objects.create(name="Allein")
    with pytest.raises(CommandError):
        befehl()
