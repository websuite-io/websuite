"""Nummern nach dem ID-Schema (CRM 0.7, Stufe 1): Nummer mitgeben, Plan und einmal umstellen."""

import pytest
from django.contrib.auth import get_user_model
from django.dispatch import receiver

from modules.crm.public import (
    RenumberError,
    organization_number_free,
    organization_renumbered,
    organizations_renumbered_at,
    plan_organization_numbers,
    renumber_organizations,
    replace_number_prefix,
)

from .models import Activity, Contact, Organization


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


def org(user, name, **kw):
    return Organization.objects.create(user=user, name=name, **kw)


def test_neue_organisation_zaehlt_hinter_der_hoechsten(anna):
    org(anna, "Mit KontaktID", number=10012)
    neu = org(anna, "Neu")
    assert neu.number == 10013 and neu.display_id == "O10013"


def test_mitgegebene_nummer_wird_kennung(anna):
    o = org(anna, "Beispiel", number=10012)
    assert o.display_id == "O10012"
    assert not organization_number_free(10012)
    assert organization_number_free("10013")
    assert not organization_number_free("abc")
    assert not organization_number_free(0)


def test_praefix_nur_bis_zur_naechsten_ziffer():
    assert replace_number_prefix("O5T1", "O5", "O10012") == "O10012T1"
    assert replace_number_prefix("O5PR2T1", "O5", "O10012") == "O10012PR2T1"
    assert replace_number_prefix("O5", "O5", "O10012") == "O10012"
    assert replace_number_prefix("O55T1", "O5", "O10012") == "O55T1"
    assert replace_number_prefix("T1", "", "O1") == "T1"


def test_plan_kleinste_kontaktid_ohne_hinten_an_und_kollision(anna):
    a, b, c, d = (org(anna, n) for n in ("A", "B", "C", "D"))  # O1 … O4
    plan = plan_organization_numbers({a.pk: 10012, b.pk: 10012, c.pk: 10001})
    neu = {pk: new for pk, _, _, new in plan.changes}
    assert neu[str(c.pk)] == 10001
    assert neu[str(a.pk)] == 10012  # die kleinere bisherige Nummer gewinnt
    # Ohne KontaktID und die Kollision zaehlen hinter der hoechsten weiter, nach bisheriger Nummer.
    assert (neu[str(b.pk)], neu[str(d.pk)]) == (10013, 10014)
    assert [(name, wanted, got, holder) for _, name, wanted, got, holder in plan.collisions] == [("B", 10012, 10013, "A")]
    assert plan.without == 1 and plan.unchanged == 0
    assert Organization.objects.get(pk=a.pk).number == 1  # der Plan aendert nichts


def test_umstellen_zieht_kontakte_und_chronik_mit_und_sendet_das_signal(anna):
    a, b = org(anna, "A"), org(anna, "B")
    kontakt = Contact.objects.create(user=anna, organization=a, first_name="Anna")
    notiz = Activity.objects.create(user=anna, organization=a, kind=Activity.NOTE, summary="Hallo")
    fremd = Contact.objects.create(user=anna, organization=b, first_name="Ben")
    vorher = Contact.objects.get(pk=kontakt.pk).updated_at
    gehoert = []

    @receiver(organization_renumbered, dispatch_uid="test_numbers")
    def mitschreiben(sender, organization_id, old, new, **kwargs):
        gehoert.append((organization_id, old, new))
        return {"test": 1}

    try:
        result = renumber_organizations({a.pk: 10012})
    finally:
        organization_renumbered.disconnect(dispatch_uid="test_numbers")

    a.refresh_from_db(), b.refresh_from_db()
    assert (a.display_id, b.display_id) == ("O10012", "O10013")
    k = Contact.objects.get(pk=kontakt.pk)
    assert k.display_id == "O10012M1" and k.updated_at == vorher
    assert Activity.objects.get(pk=notiz.pk).display_id == notiz.display_id.replace("O1", "O10012", 1)
    assert not Activity.objects.filter(organization=a).exclude(display_id__startswith="O10012KH").exists()
    assert Contact.objects.get(pk=fremd.pk).display_id == "O10013M1"
    assert sorted(gehoert) == sorted([(str(a.pk), "O1", "O10012"), (str(b.pk), "O2", "O10013")])
    assert result["others"] == {"test": 2}
    assert organizations_renumbered_at()["changed"] == 2
    # Der naechste Kontakt zaehlt unter der neuen Nummer weiter.
    assert Contact.objects.create(user=anna, organization=a, first_name="Neu").display_id == "O10012M2"


def test_probe_aendert_nichts(anna):
    a = org(anna, "A")
    Contact.objects.create(user=anna, organization=a, first_name="Anna")
    result = renumber_organizations({a.pk: 10012}, probe=True)
    assert result["contacts"] == 1 and len(result["plan"].changes) == 1
    assert Organization.objects.get(pk=a.pk).display_id == "O1"
    assert Contact.objects.get().display_id == "O1M1"
    assert organizations_renumbered_at() is None


def test_zweites_umstellen_bricht_ab(anna):
    a = org(anna, "A")
    renumber_organizations({a.pk: 10012})
    with pytest.raises(RenumberError):
        renumber_organizations({a.pk: 10020})
    assert Organization.objects.get(pk=a.pk).number == 10012
    renumber_organizations({a.pk: 10020}, again=True)
    assert Organization.objects.get(pk=a.pk).number == 10020


def test_ring_geht_ueber_eine_freie_nummer(anna):
    a, b = org(anna, "A"), org(anna, "B")
    Contact.objects.create(user=anna, organization=a, first_name="Anna")
    Contact.objects.create(user=anna, organization=b, first_name="Ben")
    result = renumber_organizations({a.pk: 2, b.pk: 1})
    assert result["moves"] == 3
    assert Organization.objects.get(pk=a.pk).display_id == "O2"
    assert Organization.objects.get(pk=b.pk).display_id == "O1"
    assert Contact.objects.get(first_name="Anna").display_id == "O2M1"
    assert Contact.objects.get(first_name="Ben").display_id == "O1M1"
