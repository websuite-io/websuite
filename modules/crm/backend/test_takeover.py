"""Was die Übernahmen aus dem Spiegel gemeinsam haben (Nummern Stufe 4): Organisationen nach Namen finden, ohne zu raten."""

import pytest

from modules.crm.public import Contact, Organization, OrganizationFinder, contact_by_name, organization_by_number


@pytest.fixture
def firmen(db):
    ads = Organization.objects.create(name="ADS-Dorland", number=10015)
    flex = Organization.objects.create(name="FlexFinanz")
    Organization.objects.create(name="Doppelt")
    Organization.objects.create(name="Doppelt")
    Contact.objects.create(organization=flex, first_name="Ingo", last_name="Rettgen")
    Contact.objects.create(organization=flex, first_name="Nelli", last_name="Wolf")
    return ads, flex


def test_namen_finden_ohne_zu_raten(firmen):
    ads, flex = firmen
    finder = OrganizationFinder()
    assert finder.find("ADS Dorland") == (str(ads.pk), "organization")
    assert finder.find("ingo  rettgen") == (str(flex.pk), "contact")
    assert finder.find("Wolf, Nelli") == (str(flex.pk), "contact")
    assert finder.find("Doppelt") == (None, "ambiguous")
    assert finder.find("Niemand") == (None, "none")
    assert finder.find("") == (None, "none")
    assert finder.label(ads.pk) == "O10015 ADS-Dorland"
    assert contact_by_name(flex.pk, "Wolf, Nelli") == str(Contact.objects.get(first_name="Nelli").pk)
    assert contact_by_name(ads.pk, "Ingo Rettgen") is None
    assert organization_by_number("10015") == str(ads.pk) and organization_by_number("x") is None
