"""Demo-Daten des CRM (Core 1.3.7): angelegt, wiederholbar, erfunden - und ohne Demo-Instanz nichts."""

import pytest
from django.contrib.auth import get_user_model

from core.backend.database.companies import first_company
from core.backend.platform import demo
from core.backend.platform.models import Company, EventRecord

from .models import Activity, Organization


@pytest.fixture
def kontext(db, settings):
    settings.DEMO = True
    User = get_user_model()
    second = Company.objects.create(name="Nordlicht", short="NL", groups=["*"])
    return demo.DemoContext(admin=User.objects.create_user("chef", is_staff=True),
                            team=User.objects.create_user("team"), companies=[first_company(), second])


def bestand():
    return sorted(Organization.objects.values_list("name", "status", "company__short", "city"))


def test_dreissig_organisationen_in_zwei_unternehmen(kontext):
    from . import demo as crm_demo

    result = crm_demo.create(kontext)
    assert Organization.objects.count() == 30 and len(result["organizations"]) == 30
    assert Organization.objects.filter(status="kunde").count() == 9
    assert {o.company.short for o in Organization.objects.all()} == {first_company().short, "NL"}
    assert all(o.contact_id for o in Organization.objects.all())
    assert Activity.objects.filter(kind=Activity.STATUS_CHANGE).exists()
    # Wiedervorlagen (CRM 0.8): ueberfaellig, heute und spaeter, fuer beide Konten.
    from .models import FollowUp

    assert FollowUp.objects.count() == 6 and FollowUp.objects.values("assigned_to").distinct().count() == 2
    assert EventRecord.objects.filter(kind="crm.organization.status_changed", properties__status_to="kunde").count() >= 9
    # Erfunden: Mails nur .test/example.org, Nummern aus den Bereichen fuer Film und Fernsehen.
    from .models import Contact

    for email in list(Contact.objects.values_list("email", flat=True)) + list(Organization.objects.values_list("email", flat=True)):
        assert email.endswith(("example.org", "example.com")), email
    for area, number in Organization.objects.values_list("phone_area", "phone_number"):
        assert (area, number[:len(crm_demo.CITIES_BY_AREA[area])]) == (area, crm_demo.CITIES_BY_AREA[area])


def test_zuruecksetzen_ergibt_denselben_bestand(kontext):
    from . import demo as crm_demo

    crm_demo.create(kontext)
    erst = (bestand(), demo.inventory("crm"))
    crm_demo.clear(kontext)
    assert Organization.objects.count() == 0
    crm_demo.create(kontext)
    assert (bestand(), demo.inventory("crm")) == erst
