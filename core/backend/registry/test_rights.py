"""Rechte in Modulen (`registry/rights.py`): angemeldet von Modulen, vergeben je Gruppe und Konto."""

import json

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from core.backend.registry import RIGHTS, RegistryError, register_right
from core.backend.registry.access import write_access
from core.backend.registry.rights import has_right, read_rights, rights_of

PASSWORD = "ein-langes-Passwort-17"


@pytest.fixture(autouse=True)
def rechte(settings):
    """Nur die Rechte dieses Tests - die der Module kommen danach zurueck."""
    vorher = dict(RIGHTS)
    RIGHTS.clear()
    register_right("crm.export", module="crm")
    register_right("crm.delete", module="crm")
    yield RIGHTS
    RIGHTS.clear()
    RIGHTS.update(vorher)
    for name in ("rights.json", "module_access.json"):
        (settings.DATA_DIR / name).unlink(missing_ok=True)


@pytest.fixture
def anna(db):
    user = get_user_model().objects.create_user("anna", password=PASSWORD)
    user.groups.add(Group.objects.create(name="vertrieb"))
    return user


@pytest.fixture
def admin(db, client):
    get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)
    client.login(username="chefin", password=PASSWORD)
    return client


def put(client, url, body):
    return client.put(url, data=json.dumps(body), content_type="application/json")


def test_namen_gehoeren_dem_modul():
    with pytest.raises(RegistryError):
        register_right("erpnext.open", module="crm")
    with pytest.raises(RegistryError):
        register_right("crm.export", module="crm")


def test_ohne_vergabe_keine_rechte_ausser_fuer_administratoren(anna, db):
    assert rights_of(anna) == set()
    chefin = get_user_model().objects.create_user("chefin2", is_staff=True)
    assert rights_of(chefin) == {"crm.export", "crm.delete"}


def test_aus_gruppe_und_konto(admin, anna, settings):
    put(admin, "/api/groups/vertrieb/rights", {"rights": ["crm.export"]})
    assert has_right(anna, "crm.export") and not has_right(anna, "crm.delete")
    body = put(admin, f"/api/groups/accounts/{anna.pk}/rights", {"rights": ["crm.delete"]}).json()
    assert rights_of(anna) == {"crm.export", "crm.delete"}
    assert {g["name"]: g["rights"] for g in body["groups"]}["vertrieb"] == ["crm.export"]
    assert [a["rights"] for a in body["accounts"] if a["username"] == "anna"] == [["crm.delete"]]
    assert {r["name"] for r in body["rights"]} == {"crm.export", "crm.delete"}


def test_unbekannte_rechte_und_normale_konten(admin, anna, client):
    assert put(admin, "/api/groups/vertrieb/rights", {"rights": ["crm.alles"]}).status_code == 400
    client.logout()
    client.login(username="anna", password=PASSWORD)
    assert put(client, "/api/groups/vertrieb/rights", {"rights": ["crm.export"]}).status_code == 403


def test_ohne_freigabe_des_moduls_kein_recht(admin, anna, settings):
    put(admin, "/api/groups/vertrieb/rights", {"rights": ["crm.export"]})
    write_access(settings.DATA_DIR, {"crm": ("@admin",)})
    assert rights_of(anna) == set()


def test_geloeschte_gruppe_nimmt_ihre_rechte_mit(admin, anna, settings):
    put(admin, "/api/groups/vertrieb/rights", {"rights": ["crm.export"]})
    admin.delete("/api/groups/vertrieb")
    assert read_rights(settings.DATA_DIR)["groups"] == {}


def test_me_nennt_die_rechte(admin, anna, client):
    put(admin, "/api/groups/vertrieb/rights", {"rights": ["crm.export"]})
    client.logout()
    client.login(username="anna", password=PASSWORD)
    assert client.get("/api/auth/me").json()["rights"] == ["crm.export"]
