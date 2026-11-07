"""Die Beschreibung der API ist kein oeffentliches Dokument."""

import pytest
from django.contrib.auth import get_user_model


@pytest.mark.parametrize("pfad", ["/api/docs", "/api/openapi.json"])
def test_ohne_anmeldung_gibt_es_keine_api_beschreibung(client, db, pfad):
    response = client.get(pfad)
    # staff_member_required leitet auf die Anmeldung des Admins um.
    assert response.status_code == 302
    assert "/admin/login/" in response["Location"]


@pytest.mark.parametrize("pfad", ["/api/docs", "/api/openapi.json"])
def test_ein_gewoehnliches_konto_bekommt_sie_auch_nicht(client, db, pfad):
    get_user_model().objects.create_user("dustin", password="geheim123")
    assert client.login(username="dustin", password="geheim123")
    assert client.get(pfad).status_code == 302


def test_ein_admin_bekommt_sie(client, db):
    get_user_model().objects.create_user("admin", password="geheim123", is_staff=True)
    assert client.login(username="admin", password="geheim123")
    response = client.get("/api/openapi.json")
    assert response.status_code == 200
    assert response.json()["info"]["title"] == "modulstack.app"
