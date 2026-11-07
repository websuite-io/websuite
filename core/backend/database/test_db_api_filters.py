"""Die Operatoren, die Suche, das Blaettern und die Gesamtzahl von /api/db."""

import pytest
from django.contrib.auth import get_user_model

from core.backend import registry
from core.backend.database import db_api
from core.backend.database.tables import Table
from core.backend.platform.models import ModuleSettings

COLUMNS = ("id", "user_id", "module", "values", "created_at", "updated_at")


@pytest.fixture
def suchbar(monkeypatch):
    tables = dict(registry.TABLES)
    tables["suchbar"] = Table(ModuleSettings, COLUMNS, search=("module",))
    monkeypatch.setattr(db_api, "TABLES", tables)


@pytest.fixture
def zeilen(client, db, suchbar):
    user = get_user_model().objects.create_user("dustin", password="geheim123")
    assert client.login(username="dustin", password="geheim123")
    for name in ("alpha", "beta", "gamma", "delta", "Alphorn"):
        ModuleSettings.objects.create(user=user, module=name, values={})
    return user


def module(response):
    assert response.status_code == 200, response.content
    return [row["module"] for row in response.json()]


def test_neq(client, zeilen):
    assert "beta" not in module(client.get("/api/db/suchbar?module=neq.beta"))


@pytest.mark.parametrize(
    "abfrage, erwartet",
    [
        ("module=gt.delta", ["gamma"]),
        ("module=gte.delta", ["delta", "gamma"]),
        ("module=lt.beta", ["Alphorn", "alpha"]),
        ("module=lte.beta", ["Alphorn", "alpha", "beta"]),
        ("module=gte.beta&module=lte.delta", ["beta", "delta"]),
    ],
)
def test_vergleiche(client, zeilen, abfrage, erwartet):
    assert sorted(module(client.get(f"/api/db/suchbar?{abfrage}"))) == sorted(erwartet)


def test_ilike_ohne_gross_klein(client, zeilen):
    assert sorted(module(client.get("/api/db/suchbar?module=ilike.ALPH"))) == ["Alphorn", "alpha"]


def test_vergleich_ohne_wert_ist_ein_fehler(client, zeilen):
    assert client.get("/api/db/suchbar?module=gt.").status_code == 400


def test_unbekannter_operator_bleibt_ein_fehler(client, zeilen):
    assert client.get("/api/db/suchbar?module=like.a").status_code == 400


def test_suche_ueber_die_suchspalten(client, zeilen):
    assert sorted(module(client.get("/api/db/suchbar?q=alph"))) == ["Alphorn", "alpha"]


def test_suche_ohne_suchspalten_wird_abgelehnt(client, zeilen):
    assert client.get("/api/db/module_settings?q=alph").status_code == 400


def test_blaettern_mit_offset_und_limit(client, zeilen):
    seite = module(client.get("/api/db/suchbar?order=module.asc&offset=1&limit=2"))
    # Wie Gross- und Kleinschreibung sortiert, entscheidet die Datenbank (SQLite nach Bytes,
    # PostgreSQL nach Sprachregeln) - verglichen wird mit ihrer eigenen ganzen Reihenfolge.
    alle = module(client.get("/api/db/suchbar?order=module.asc"))
    assert len(alle) == 5 and seite == alle[1:3]


def test_gesamtzahl_im_kopf_unabhaengig_vom_limit(client, zeilen):
    response = client.get("/api/db/suchbar?q=a&count=exact&limit=1")
    assert len(response.json()) == 1
    assert response["X-Total-Count"] == "5"


def test_offset_muss_eine_zahl_sein(client, zeilen):
    assert client.get("/api/db/suchbar?offset=x").status_code == 400


def test_ein_fremdschluessel_auf_eine_fremde_zeile_wird_abgelehnt(db, monkeypatch):
    """Die Pruefung in `check_reference`, mit einem ungebundenen Feld statt eines
    Testmodells - ein Modell bliebe in der App-Registry haengen und braechte
    spaetere `delete()` mit einer fehlenden Tabelle zu Fall."""
    from django.db import models
    from ninja.errors import HttpError

    User = get_user_model()
    anna = User.objects.create_user("anna")
    ben = User.objects.create_user("ben")
    fremd = ModuleSettings.objects.create(user=anna, module="x", values={})

    feld = models.ForeignKey(ModuleSettings, on_delete=models.CASCADE)
    monkeypatch.setattr(db_api, "model_field", lambda model, column: feld)

    db_api.check_reference(object, "ziel_id", fremd.id, anna)
    with pytest.raises(HttpError):
        db_api.check_reference(object, "ziel_id", fremd.id, ben)


@pytest.mark.parametrize("abfrage", ["id=eq.abc", "id=in.(1,abc)", "created_at=gte.kein-datum", "id=neq.x"])
def test_wert_der_nicht_zur_spalte_passt_ist_400(client, zeilen, abfrage):
    """Etwa eine Kennung aus einem Link (`/tickets?organisation=…`), die keine ist - kein Fehler 500."""
    response = client.get(f"/api/db/suchbar?{abfrage}")
    assert response.status_code == 400, response.content
    assert "Ungültiger Wert" in response.json()["detail"]
