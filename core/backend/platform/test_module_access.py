"""Module je Gruppe freigeben: Datei, Tuer, Modulliste, Gruppen lokaler Konten."""

import json

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from core.backend.platform.models import OidcIdentity
from core.backend.registry import TABLE_OWNERS
from core.backend.registry.access import is_allowed, read_access, with_groups, write_access
from core.backend.registry.activation import ModuleSpec, Product


@pytest.fixture(autouse=True)
def ohne_freigaben(settings):
    """DATA_DIR gilt fuer die ganze Sitzung - keine Freigabe darf liegen bleiben."""
    yield
    (settings.DATA_DIR / "module_access.json").unlink(missing_ok=True)


@pytest.fixture
def produkt(settings):
    settings.PRODUCT = Product(
        name="test",
        modules=(
            ModuleSpec(name="learn", version="1.0.0", requires_core=">=0.1"),
            ModuleSpec(name="crm", version="0.1.0", requires_core=">=0.1"),
        ),
    )
    return settings.PRODUCT


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


@pytest.fixture
def chefin(db):
    return get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)


def login(client, user):
    client.login(username=user.username, password="geheim123")
    return client


def put(client, path, payload):
    return client.put(path, data=json.dumps(payload), content_type="application/json")


# --- Datei und Regel


def test_ohne_eintrag_fuer_alle_mit_eintrag_nur_fuer_die_gruppe(settings, anna, chefin):
    assert is_allowed(anna, "crm")
    write_access(settings.DATA_DIR, {"crm": ("vertrieb",)})
    assert not is_allowed(anna, "crm")
    assert is_allowed(chefin, "crm")  # Administratoren immer
    anna.groups.add(Group.objects.create(name="vertrieb"))
    assert is_allowed(anna, "crm")
    # Eine Erweiterung folgt ihrem Modul; der Core ist immer offen.
    write_access(settings.DATA_DIR, {"dashboard": ("x",)})
    assert not is_allowed(anna, "dashboard.zitat")
    assert is_allowed(anna, "core")


def test_with_groups_entfernt_leere_eintraege(settings):
    access = with_groups({}, "crm", [" vertrieb ", "vertrieb", ""])
    assert access == {"crm": ("vertrieb",)}
    assert with_groups(access, "crm", []) == {}
    write_access(settings.DATA_DIR, access)
    assert read_access(settings.DATA_DIR) == {"crm": ("vertrieb",)}


# --- Tuer


def test_tuer_weist_ohne_gruppe_ab(client, settings, anna, monkeypatch):
    monkeypatch.setitem(TABLE_OWNERS, "user_settings", "probe")
    login(client, anna)
    assert client.get("/api/db/user_settings").status_code == 200
    write_access(settings.DATA_DIR, {"probe": ("vertrieb",)})
    response = client.get("/api/db/user_settings")
    assert response.status_code == 403
    assert response.json()["module"] == "probe"


# --- Modulliste und Freigabe setzen


def test_modulliste_meldet_freigabe_je_konto(client, settings, produkt, anna):
    write_access(settings.DATA_DIR, {"crm": ("vertrieb",)})
    body = login(client, anna).get("/api/modules").json()
    learn, crm = body["modules"]
    assert learn["allowed"] and learn["groups"] == []
    assert crm["allowed"] is False and crm["groups"] == ["vertrieb"]


def test_freigabe_setzen_nur_als_administrator(client, settings, produkt, anna, chefin):
    assert put(login(client, anna), "/api/modules/crm/groups", {"groups": ["vertrieb"]}).status_code == 403
    client.logout()
    response = put(login(client, chefin), "/api/modules/crm/groups", {"groups": ["vertrieb"]})
    assert response.status_code == 200
    assert read_access(settings.DATA_DIR) == {"crm": ("vertrieb",)}
    assert put(client, "/api/modules/gibtsnicht/groups", {"groups": []}).status_code == 404
    assert put(client, "/api/modules/crm/groups", {"groups": "vertrieb"}).status_code == 400
    assert put(client, "/api/modules/crm/groups", {"groups": []}).status_code == 200
    assert read_access(settings.DATA_DIR) == {}


def test_me_nennt_die_gruppen(client, anna):
    anna.groups.add(Group.objects.create(name="vertrieb"))
    assert login(client, anna).get("/api/auth/me").json()["groups"] == ["vertrieb"]


# --- Gruppen lokaler Konten


def test_gruppen_verwalten(client, settings, anna, chefin):
    assert login(client, anna).get("/api/groups").status_code == 403
    client.logout()
    login(client, chefin)
    created = client.post("/api/groups", data=json.dumps({"name": "vertrieb"}), content_type="application/json")
    assert created.status_code == 200
    assert [g["name"] for g in created.json()["groups"]] == ["vertrieb"]
    assert client.post("/api/groups", data=json.dumps({"name": "Vertrieb"}), content_type="application/json").status_code == 409

    response = put(client, f"/api/groups/accounts/{anna.pk}", {"groups": ["vertrieb"]})
    accounts = {a["username"]: a for a in response.json()["accounts"]}
    assert accounts["anna"]["groups"] == ["vertrieb"]
    assert put(client, f"/api/groups/accounts/{anna.pk}", {"groups": ["gibtsnicht"]}).status_code == 400

    # Loeschen nimmt die Gruppe auch aus den Freigaben - sonst waere das Modul fuer alle zu.
    write_access(settings.DATA_DIR, {"crm": ("vertrieb",)})
    assert client.delete("/api/groups/vertrieb").status_code == 200
    assert read_access(settings.DATA_DIR) == {}


def test_gruppen_aus_libre_workspace_bleiben_unberuehrt(client, chefin, anna):
    OidcIdentity.objects.create(user=anna, issuer="https://lw", subject="1")
    Group.objects.create(name="vertrieb")
    login(client, chefin)
    assert put(client, f"/api/groups/accounts/{anna.pk}", {"groups": ["vertrieb"]}).status_code == 409
    accounts = {a["username"]: a for a in client.get("/api/groups").json()["accounts"]}
    assert accounts["anna"]["oidc"] is True


@pytest.fixture
def mit_server(settings):
    """Ein Modul mit `"access": "admin"` - wie der Server."""
    settings.PRODUCT = Product(
        name="test",
        modules=(
            ModuleSpec(name="crm", version="0.1.0", requires_core=">=0.1"),
            ModuleSpec(name="server", version="0.1.0", requires_core=">=0.1", access="admin"),
        ),
    )
    return settings.PRODUCT


def test_nur_administratoren_ohne_eintrag(mit_server, anna, chefin):
    assert not is_allowed(anna, "server")
    assert not is_allowed(anna, "server.erweiterung")
    assert is_allowed(chefin, "server")
    assert is_allowed(anna, "crm")


def test_die_merker_ueberschreiben_die_vorgabe(settings, mit_server, anna, chefin):
    write_access(settings.DATA_DIR, with_groups({}, "server", ["*"]))
    assert is_allowed(anna, "server")
    write_access(settings.DATA_DIR, with_groups({}, "crm", ["@admin", "vertrieb"]))
    assert read_access(settings.DATA_DIR)["crm"] == ("@admin",)
    assert not is_allowed(anna, "crm")
    assert is_allowed(chefin, "crm")


def test_falsche_stufe_im_modul_wird_abgelehnt():
    from core.backend.registry.activation import ActivationError, parse_module

    daten = {"name": "kaputt", "version": "0.1.0", "requires_core": ">=0.1", "access": "gaeste"}
    with pytest.raises(ActivationError, match="access"):
        parse_module(daten, "modules/kaputt/module.json", "kaputt")
    assert parse_module({**daten, "access": "admin"}, "modules/kaputt/module.json", "kaputt").access == "admin"
