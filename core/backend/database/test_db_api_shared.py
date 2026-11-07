"""Gemeinsame Tabellen (`scope="shared"`): jedes angemeldete Konto sieht alles.

Geprueft an `module_settings`, das fuer den Test zusaetzlich unter einem zweiten
Namen als gemeinsame Tabelle angemeldet wird - der Core hat selbst keine
gemeinsame Tabelle mit Schreibrecht, und Modelle aus `modules/` darf er nicht
importieren.
"""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend import registry
from core.backend.database.tables import Table
from core.backend.platform.models import ModuleSettings

COLUMNS = ("id", "user_id", "module", "values", "created_at", "updated_at")


@pytest.fixture
def gemeinsam(monkeypatch):
    tables = dict(registry.TABLES)
    tables["gemeinsam"] = Table(
        ModuleSettings, COLUMNS, readonly=("id", "user_id", "created_at", "updated_at"),
        scope="shared", search=("module",),
    )
    tables["nur_lesen"] = Table(ModuleSettings, COLUMNS, scope="shared", read_only=True)
    monkeypatch.setattr(registry, "TABLES", tables)
    from core.backend.database import db_api
    monkeypatch.setattr(db_api, "TABLES", tables)


@pytest.fixture
def konten(db):
    User = get_user_model()
    return User.objects.create_user("anna", password="geheim123"), User.objects.create_user(
        "ben", password="geheim123"
    )


def anmelden(client, name):
    assert client.login(username=name, password="geheim123")


def test_ein_anderes_konto_sieht_aendert_und_loescht_die_zeile(client, gemeinsam, konten):
    anna, _ = konten
    zeile = ModuleSettings.objects.create(user=anna, module="crm", values={})
    anmelden(client, "ben")

    assert [r["id"] for r in client.get("/api/db/gemeinsam").json()] == [zeile.id]

    response = client.patch(
        f"/api/db/gemeinsam?id=eq.{zeile.id}", data=json.dumps({"values": {"x": 1}}),
        content_type="application/json",
    )
    assert response.status_code == 200
    zeile.refresh_from_db()
    assert zeile.values == {"x": 1}
    # Angelegt hat sie weiter Anna - Aendern uebertraegt nichts.
    assert zeile.user == anna

    assert client.delete(f"/api/db/gemeinsam?id=eq.{zeile.id}").json() == {"deleted": 1}


def test_anlegen_setzt_wer_es_angelegt_hat(client, gemeinsam, konten):
    anna, ben = konten
    anmelden(client, "ben")
    response = client.post(
        "/api/db/gemeinsam", data=json.dumps({"module": "crm", "values": {}, "user_id": anna.pk}),
        content_type="application/json",
    )
    assert response.status_code == 200
    assert response.json()[0]["user_id"] == ben.pk


def test_dieselbe_tabelle_als_eigene_bleibt_getrennt(client, gemeinsam, konten):
    anna, _ = konten
    ModuleSettings.objects.create(user=anna, module="crm", values={})
    anmelden(client, "ben")
    assert client.get("/api/db/module_settings").json() == []


def test_ohne_anmeldung_nichts(client, gemeinsam, konten):
    assert client.get("/api/db/gemeinsam").status_code == 401


def test_auch_gemeinsam_kein_loeschen_ohne_filter(client, gemeinsam, konten):
    anna, _ = konten
    ModuleSettings.objects.create(user=anna, module="crm", values={})
    anmelden(client, "ben")
    assert client.delete("/api/db/gemeinsam").status_code == 400
    assert ModuleSettings.objects.count() == 1


def test_bei_gemeinsamen_tabellen_filtert_user_id_wirklich(client, gemeinsam, konten):
    anna, ben = konten
    ModuleSettings.objects.create(user=anna, module="a", values={})
    ModuleSettings.objects.create(user=ben, module="b", values={})
    anmelden(client, "ben")
    rows = client.get(f"/api/db/gemeinsam?user_id=eq.{anna.pk}").json()
    assert [r["module"] for r in rows] == ["a"]


@pytest.mark.parametrize("methode", ["post", "patch", "delete"])
def test_nur_lesen_heisst_nur_lesen(client, gemeinsam, konten, methode):
    anna, _ = konten
    zeile = ModuleSettings.objects.create(user=anna, module="crm", values={})
    anmelden(client, "anna")
    aufruf = getattr(client, methode)
    response = aufruf(
        f"/api/db/nur_lesen?id=eq.{zeile.id}", data=json.dumps({"module": "x"}),
        content_type="application/json",
    )
    assert response.status_code == 405
    assert ModuleSettings.objects.get().module == "crm"


def test_die_konten_lassen_sich_lesen_aber_nicht_aendern(client, konten):
    anmelden(client, "anna")
    rows = client.get("/api/db/team_members?order=username.asc").json()
    assert [r["username"] for r in rows] == ["anna", "ben"]
    assert set(rows[0]) == {"id", "username", "first_name", "last_name"}
    assert client.delete(f"/api/db/team_members?id=eq.{konten[1].pk}").status_code == 405
