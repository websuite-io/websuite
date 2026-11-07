from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from modules.crm.backend.models import Activity, Contact, Organization


@pytest.mark.django_db
def test_demo_daten_einmal_und_nicht_doppelt():
    user = get_user_model().objects.create_user("dustin")
    call_command("crm_demo", "--user", "dustin", stdout=StringIO())
    zahlen = (Organization.objects.count(), Contact.objects.count(), Activity.objects.count())
    assert zahlen[:2] == (3, 5)
    # Seit CRM 0.9 steht der Status an der Organisation (kein Lead mehr).
    assert set(Organization.objects.values_list("status", flat=True)) == {"quali_call", "closing_call", "kunde"}
    assert Activity.objects.filter(kind="call").count() == 5
    assert Activity.objects.filter(kind="status_change").exists()

    call_command("crm_demo", "--user", "dustin", stdout=StringIO())
    assert (Organization.objects.count(), Contact.objects.count(), Activity.objects.count()) == zahlen

    # Seit CRM 0.8 legt das CRM kein Skript mehr an - es haengt nicht vom Modul Skript ab.
    assert not Activity.objects.exclude(script_id=None).exists()
    assert user.is_active
