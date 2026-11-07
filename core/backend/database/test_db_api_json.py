"""Filter, Suche und Sortierung in einem freigegebenen JSON-Feld (`Table.json_filter`)."""

from urllib.parse import quote

import pytest
from django.contrib.auth import get_user_model

from core.backend import registry
from core.backend.database import db_api
from core.backend.database.tables import Table
from core.backend.platform.models import ModuleSettings

COLUMNS = ("id", "user_id", "module", "values", "created_at", "updated_at")


@pytest.fixture
def zeilen(client, db, monkeypatch):
    tables = dict(registry.TABLES)
    tables["mit_json"] = Table(ModuleSettings, COLUMNS, json_filter=("values",))
    tables["ohne_json"] = Table(ModuleSettings, COLUMNS)
    monkeypatch.setattr(db_api, "TABLES", tables)
    user = get_user_model().objects.create_user("dustin", password="geheim123")
    assert client.login(username="dustin", password="geheim123")
    for name, values in (
        ("a", {"Zahlstatus": "Bezahlt", "Preis (Netto)": 1200, "Datum": "2026-03-01"}),
        ("b", {"Zahlstatus": "Nicht bezahlt", "Preis (Netto)": 300, "Datum": "2026-05-10"}),
        ("c", {"Preis (Netto)": 50}),
    ):
        ModuleSettings.objects.create(user=user, module=name, values=values)
    return user


def module(response):
    assert response.status_code == 200, response.content
    return sorted(row["module"] for row in response.json())


def feld(name):
    return quote(f"values.{name}")


@pytest.mark.parametrize(
    "abfrage, erwartet",
    [
        (f"{feld('Zahlstatus')}=eq.Bezahlt", ["a"]),
        (f"{feld('Zahlstatus')}=in.(Bezahlt,Nicht bezahlt)", ["a", "b"]),
        (f"{feld('Zahlstatus')}=eq.null", ["c"]),
        (f"{feld('Zahlstatus')}=neq.null", ["a", "b"]),
        (f"{feld('Zahlstatus')}=ilike.nicht", ["b"]),
        (f"{feld('Preis (Netto)')}=gte.300", ["a", "b"]),
        (f"{feld('Preis (Netto)')}=lt.300", ["c"]),
        (f"{feld('Datum')}=gte.2026-04-01", ["b"]),
    ],
)
def test_filter_im_json(client, zeilen, abfrage, erwartet):
    assert module(client.get(f"/api/db/mit_json?{abfrage}")) == erwartet


def test_suche_findet_werte_im_json(client, zeilen):
    assert module(client.get("/api/db/mit_json?q=bezahlt")) == ["a", "b"]


def test_sortieren_nach_json_feld(client, zeilen):
    response = client.get(f"/api/db/mit_json?order={feld('Preis (Netto)')}.desc")
    assert [row["module"] for row in response.json()] == ["a", "b", "c"]


def test_nicht_freigegeben_ist_ein_fehler(client, zeilen):
    assert client.get(f"/api/db/ohne_json?{feld('Zahlstatus')}=eq.Bezahlt").status_code == 400


def test_kein_weg_in_beziehungen(client, zeilen):
    assert client.get("/api/db/mit_json?values.user__username=eq.dustin").status_code == 400


@pytest.mark.parametrize("name", ["regex", "iregex", "contains", "isnull", "has_key", "exact"])
def test_feldname_ist_kein_lookup(client, zeilen, name):
    """`values.regex` ist ein Lookup auf dem ganzen Feld, kein Schluessel - eine Regex aus der
    Anfrage liefe sonst auf jeder Zeile (unter SQLite in Python, ohne Abbruch)."""
    response = client.get(f"/api/db/mit_json?{feld(name)}=eq.{quote('(a+)+b')}")
    assert response.status_code == 400
