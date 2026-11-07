"""Die gemeinsamen Daten in der Sicherung: ganz hinaus, nur Fehlendes herein, Ersetzen loescht nichts."""

import pytest
from django.contrib.auth import get_user_model

from core.backend.database.actor import acting_as
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from modules.crm.backend.models import Activity, Contact, Organization
from modules.crm.public import renumber_organizations


@pytest.fixture
def bestand(db):
    User = get_user_model()
    anna = User.objects.create_user("anna")
    ben = User.objects.create_user("ben")
    with acting_as(anna):
        org = Organization.objects.create(user=anna, name="Acme", phone_area="30", phone_number="1234567",
                                          status="kunde")
        kontakt = Contact.objects.create(user=ben, organization=org, last_name="Weiß")
        org.contact = kontakt
        org.save()
    return anna, ben


def sicherung(user):
    data = {}
    for name, table, queryset in export_tables(user):
        data[name] = [row_to_dict(row, table) for row in queryset]
    return data


def test_der_export_enthaelt_auch_was_andere_angelegt_haben(bestand):
    anna, _ = bestand
    data = sicherung(anna)
    assert len(data["crm_contacts"]) == 1
    assert len(data["crm_organizations"]) == 1
    # Seit CRM 0.9 ohne Leads.
    assert "crm_leads" not in data


def test_rundlauf_in_eine_leere_installation(bestand):
    anna, _ = bestand
    data = sicherung(anna)
    kennungen = sorted(Activity.objects.values_list("display_id", flat=True))
    Organization.all_objects.all().hard_delete()  # leer, nicht im Papierkorb (Core 1.3.8)

    written = restore_atomically(anna, data, lambda path: None)

    assert written["Organisationen"] == 1
    org = Organization.objects.get()
    assert (org.status, org.contact.last_name) == ("kunde", "Weiß")
    assert sorted(Activity.objects.values_list("display_id", flat=True)) == kennungen
    # Die Zaehler laufen hinter den eingelesenen Nummern weiter.
    org = Organization.objects.get()
    neu = Contact.objects.create(user=anna, organization=org, last_name="Neu")
    assert neu.display_id == "O1M2"


def test_vorhandenes_bleibt_unberuehrt(bestand):
    anna, _ = bestand
    data = sicherung(anna)
    Organization.objects.update(name="seitdem geändert")
    restore_atomically(anna, data, lambda path: None)
    assert Organization.objects.get().name == "seitdem geändert"


def test_ersetzen_loescht_die_gemeinsamen_daten_nicht(bestand):
    anna, _ = bestand
    restore_atomically(anna, {"crm_organizations": [], "crm_contacts": []}, lambda path: None, replace=True)
    assert (Organization.objects.count(), Contact.objects.count()) == (1, 1)


def test_rundlauf_nach_dem_umstellen_der_nummern(bestand):
    """Eine Sicherung nach `renumber_organizations` bringt die neuen Nummern zurueck - und neue zaehlen dahinter."""
    anna, _ = bestand
    org = Organization.objects.get()
    renumber_organizations({org.pk: 10012})
    data = sicherung(anna)
    Organization.all_objects.all().hard_delete()  # leer, nicht im Papierkorb (Core 1.3.8)

    restore_atomically(anna, data, lambda path: None)

    org = Organization.objects.get()
    assert (org.number, org.display_id) == (10012, "O10012")
    assert Contact.objects.get().display_id == "O10012M1"
    assert Contact.objects.create(user=anna, organization=org, last_name="Neu").display_id == "O10012M2"
    assert Organization.objects.create(user=anna, name="Neu").display_id == "O10013"


def test_merkmale_nur_vom_admin(db):
    """`attributes` ist in `/api/db` nur lesbar - ein Konto ohne Adminrecht setzt es auch nicht über eine Datei."""
    import uuid

    User = get_user_model()
    anna = User.objects.create_user("anna")
    chefin = User.objects.create_user("chefin", is_staff=True)

    def datei():
        return {"crm_organizations": [{"id": str(uuid.uuid4()), "name": "Acme",
                                       "attributes": {"kampagnen": "utm"}}]}

    restore_atomically(anna, datei(), lambda path: None)
    assert Organization.objects.get().attributes == {}
    restore_atomically(chefin, datei(), lambda path: None)
    assert Organization.objects.exclude(attributes={}).get().attributes == {"kampagnen": "utm"}
