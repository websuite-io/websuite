"""Was /api/db/<tabelle> nicht tut: alles auf einmal - lesen, ändern oder löschen."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.database import db_api
from core.backend.platform.models import ModuleSettings


@pytest.fixture
def signed_in(client, db):
    user = get_user_model().objects.create_user("dustin", password="geheim123")
    assert client.login(username="dustin", password="geheim123")
    for name in ("a", "b", "c"):
        ModuleSettings.objects.create(user=user, module=name, values={})
    return user


def test_loeschen_ohne_filter_wird_abgelehnt(client, signed_in):
    response = client.delete("/api/db/module_settings")
    assert response.status_code == 400
    assert ModuleSettings.objects.count() == 3


def test_ein_user_id_filter_ist_kein_filter(client, signed_in):
    # Das Eigentum filtert ohnehin - `user_id=eq.<ich>` waehlt alle eigenen Zeilen.
    response = client.delete(f"/api/db/module_settings?user_id=eq.{signed_in.pk}")
    assert response.status_code == 400
    assert ModuleSettings.objects.count() == 3


def test_aendern_ohne_filter_wird_abgelehnt(client, signed_in):
    response = client.patch(
        "/api/db/module_settings", data=json.dumps({"values": {"x": 1}}), content_type="application/json"
    )
    assert response.status_code == 400
    assert not ModuleSettings.objects.filter(values={"x": 1}).exists()


@pytest.mark.parametrize("formen", ["q=x", "order=module.asc&limit=1&q=a"])
def test_suche_und_form_sind_kein_filter(client, signed_in, formen):
    """`q` sucht nur beim Lesen - Aendern und Loeschen wenden es nicht an und traefen sonst alle Zeilen."""
    assert client.delete(f"/api/db/module_settings?{formen}").status_code == 400
    antwort = client.patch(f"/api/db/module_settings?{formen}", data=json.dumps({"values": {"x": 1}}),
                           content_type="application/json")
    assert antwort.status_code == 400
    assert ModuleSettings.objects.count() == 3 and not ModuleSettings.objects.filter(values={"x": 1}).exists()


def test_mit_filter_geht_es_wie_bisher(client, signed_in):
    assert client.delete("/api/db/module_settings?module=eq.a").status_code == 200
    assert ModuleSettings.objects.count() == 2


def test_eine_zu_grosse_ergebnismenge_ist_ein_satz_und_keine_halbe_liste(client, signed_in, monkeypatch):
    monkeypatch.setattr(db_api, "MAX_ROWS", 2)
    response = client.get("/api/db/module_settings")
    assert response.status_code == 400
    assert "Mehr als 2 Zeilen" in response.json()["detail"]


def test_ein_limit_ueber_der_grenze_wird_gekappt(client, signed_in, monkeypatch):
    monkeypatch.setattr(db_api, "MAX_ROWS", 2)
    response = client.get("/api/db/module_settings?limit=500")
    assert response.status_code == 200
    assert len(response.json()) == 2


def test_die_eine_zeile_je_konto_darf_ohne_filter_geaendert_werden(client, signed_in):
    """Der Helligkeitsumschalter schreibt `user_settings` nur mit `user_id` - das bleibt erlaubt."""
    from core.backend.platform.models import UserSettings

    UserSettings.objects.create(user=signed_in)
    response = client.patch(
        f"/api/db/user_settings?user_id=eq.{signed_in.pk}",
        data=json.dumps({"brightness": "dark"}),
        content_type="application/json",
    )
    assert response.status_code == 200, response.content
    assert UserSettings.objects.get(user=signed_in).brightness == "dark"



def test_aendern_und_loeschen_hoechstens_so_viele_zeilen(client, signed_in, monkeypatch):
    """Auch mit Filter nicht beliebig viele auf einmal - ein falscher Filter (`id=neq.x`) traefe sonst alles."""
    monkeypatch.setattr(db_api, "MAX_WRITE_ROWS", 2)
    antwort = client.patch("/api/db/module_settings?module=neq.x", data=json.dumps({"values": {"x": 1}}),
                           content_type="application/json")
    assert antwort.status_code == 400 and "2" in antwort.json()["detail"]
    assert client.delete("/api/db/module_settings?module=neq.x").status_code == 400
    assert ModuleSettings.objects.count() == 3 and not ModuleSettings.objects.filter(values={"x": 1}).exists()
    assert client.delete("/api/db/module_settings?module=in.(a,b)").status_code == 200


def test_suche_nicht_in_versteckten_spalten(client, signed_in, monkeypatch):
    """`q` sucht nur in Spalten, die das Konto sieht - sonst verriete die Trefferliste den versteckten Wert."""
    from core.backend import registry
    from core.backend.database.tables import Table

    tables = dict(registry.TABLES)
    tables["probe_geheim"] = Table(ModuleSettings, ("id", "user_id", "module", "values"), search=("module",),
                                   read_rights={"module": "probe.geheim"})
    monkeypatch.setattr(db_api, "TABLES", tables)
    # Ohne das Recht: die Suche nach dem versteckten Wert trifft nichts.
    assert client.get("/api/db/probe_geheim?q=a").json() == []
