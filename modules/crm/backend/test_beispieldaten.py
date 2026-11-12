"""
Beispieldaten des CRM im Betrieb (Onboarding, Core `platform/samples.py`): angelegt aus der Demo des CRM, entfernt
genau das - und nichts, solange echte Daten daran haengen.
"""

import time

import pytest
from django.contrib.auth import get_user_model

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.database.companies import first_company
from modules.crm.backend.models import Contact, Organization

URL = "/api/onboarding/samples/crm"


@pytest.fixture
def chefin(client, db):
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    assert client.login(username="chefin", password="geheim123")
    session = client.session
    session[SESSION_KEY] = int(time.time())
    session.save()
    return client


def test_crm_beispiele_anlegen_und_entfernen(chefin):
    user = get_user_model().objects.create_user("berta")
    echt = Organization.objects.create(user=user, company=first_company(), name="Echte GmbH")
    antwort = chefin.post(URL)
    assert antwort.status_code == 200, antwort.content
    assert antwort.json()["created"]["crm"]["count"] > 10
    beispiel = Organization.objects.exclude(pk=echt.pk).first()
    assert beispiel is not None
    # Sie gehoeren dem Dienstkonto „Beispieldaten“ - kein erster Schritt der Chefin ist damit abgehakt.
    assert beispiel.user.username == "dienst-beispieldaten" and beispiel.user.service_account.label == "Beispieldaten"
    assert not {"crm.organisation-anlegen", "crm.kontakt-anlegen"} & set(chefin.get("/api/onboarding").json()["checked"])
    # Sonst keine Konten, kein Abgleich: die Frappe-Erweiterung legt beim Speichern keine Einstellung an.
    assert get_user_model().objects.count() == 3
    # Ueber die Registry von Django - das Modul importiert nie aus seinen Erweiterungen.
    from django.apps import apps

    assert not apps.get_model("crm_frappe_crm", "FrappeCrmSettings").objects.exists()

    # Ein echter Kontakt an einem Beispielkunden: entfernen nimmt ihn nicht mit, sondern laesst alles stehen.
    kontakt = Contact.objects.create(user=user, company=beispiel.company, organization=beispiel, last_name="Echt")
    antwort = chefin.delete(URL)
    assert antwort.status_code == 409
    assert Contact.objects.filter(pk=kontakt.pk).exists()

    # Auch im Papierkorb haengt er noch daran - erst endgueltig geloescht ist der Weg frei.
    from core.backend.database.trash import deleting_for_real

    Contact.objects.filter(pk=kontakt.pk).delete()
    assert chefin.delete(URL).status_code == 409
    with deleting_for_real():
        Contact.all_objects.filter(pk=kontakt.pk).delete()
    # Die Chronik nennt den echten Kontakt noch (`Angelegt`) - auch sie ist echt und bleibt, bis sie weg ist.
    assert chefin.delete(URL).status_code == 409
    from modules.crm.backend.models import Activity

    Activity.objects.filter(organization=beispiel, created_at__gte=kontakt.created_at).delete()
    assert chefin.delete(URL).status_code == 200
    assert list(Organization.all_objects.values_list("name", flat=True)) == ["Echte GmbH"]
