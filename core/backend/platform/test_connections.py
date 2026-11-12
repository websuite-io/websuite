"""Verbindungen im Core: das Geheimnis bleibt am Server, nur Admins schreiben."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend import registry
from core.backend.platform import connections, connections_api
from core.backend.platform.models import Connection
from core.backend.registry import ConnectionKind

FIELDS = (
    {"name": "url", "label": "x.url", "type": "url"},
    {"name": "secret", "label": "x.token", "type": "secret"},
    {"name": "base", "label": "x.base", "type": "text"},
)


def pruefung(connection):
    if connection.secret == "gut":
        return {"ok": True, "detail": "passt", "extra": {"bases": ["A"]}}
    return {"ok": False, "detail": "Token falsch"}


@pytest.fixture
def art(monkeypatch):
    kinds = {"probe": ConnectionKind("probe", "x.label", FIELDS, pruefung, module="core", in_use=lambda c: ["x.app"])}
    monkeypatch.setattr(registry, "CONNECTION_KINDS", kinds)
    monkeypatch.setattr(connections, "CONNECTION_KINDS", kinds)
    monkeypatch.setattr(connections_api, "CONNECTION_KINDS", kinds)


@pytest.fixture
def admin(client, db, art):
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    return client


def post(client, path, body, method="post"):
    return getattr(client, method)(path, data=json.dumps(body), content_type="application/json")


def anlegen(client, **extra):
    body = {"kind": "probe", "label": "NocoDB", "url": "https://data.example.org/", "secret": "gut", **extra}
    response = post(client, "/api/connections", body)
    assert response.status_code == 200, response.content
    return response.json()


def test_geheimnis_kommt_nie_zurueck(admin):
    data = anlegen(admin, options={"base": "p1", "fremd": "weg"})
    text = json.dumps(admin.get("/api/connections").json())
    assert "gut" not in text
    row = data["connections"][0]
    assert row["has_secret"] is True
    assert row["url"] == "https://data.example.org"
    assert row["options"] == {"base": "p1"}  # nur Felder, die die Art kennt
    assert row["in_use"] == ["x.app"]


def test_leeres_geheimnis_behaelt_das_alte(admin):
    data = anlegen(admin)
    response = post(admin, f"/api/connections/{data['id']}", {"label": "Neu", "url": "https://data.example.org", "secret": ""}, "put")
    assert response.status_code == 200
    connection = Connection.objects.get()
    assert (connection.label, connection.secret) == ("Neu", "gut")
    assert connections.get(data["id"], "probe").secret == "gut"


def test_neues_ziel_nur_mit_neuem_geheimnis(admin, monkeypatch):
    """Review 30.10.2026: wer Adresse, Host, Port oder „private Adressen“ aendert, gibt das Geheimnis neu ein -
    sonst ginge das gespeicherte an einen fremden Server."""
    data = anlegen(admin)
    url = f"/api/connections/{data['id']}"
    anders = post(admin, url, {"label": "N", "url": "https://boese.example.org", "secret": ""}, "put")
    assert anders.status_code == 400 and "Geheimnis" in anders.json()["detail"]
    assert Connection.objects.get().url == "https://data.example.org"
    # Mit neuem Geheimnis geht es; nur der Name ohne Geheimnis auch.
    assert post(admin, url, {"label": "N", "url": "https://neu.example.org", "secret": "gut"}, "put").status_code == 200
    assert post(admin, url, {"label": "M", "url": "https://neu.example.org", "secret": ""}, "put").status_code == 200
    # Felder einer Art, die das Ziel bestimmen (Host, Port, private Adressen), zaehlen genauso.
    felder = (*FIELDS, {"name": "imap_host", "label": "x", "type": "text"},
              {"name": "allow_private", "label": "x", "type": "toggle"})
    kinds = {"probe": ConnectionKind("probe", "x.label", felder, pruefung, module="core")}
    for ziel in (registry, connections, connections_api):
        monkeypatch.setattr(ziel, "CONNECTION_KINDS", kinds)
    basis = {"label": "M", "url": "https://neu.example.org", "secret": ""}
    assert post(admin, url, {**basis, "options": {"imap_host": "a.example.org"}}, "put").status_code == 400
    assert post(admin, url, {**basis, "options": {"allow_private": True}}, "put").status_code == 400
    assert post(admin, url, {**basis, "options": {"base": "p2"}}, "put").status_code == 200


def test_nur_https(admin):
    response = post(admin, "/api/connections", {"kind": "probe", "label": "x", "url": "http://data.example.org", "secret": "a"})
    assert response.status_code == 400
    assert anlegen(admin, url="http://localhost:8080")  # zum Entwickeln


def test_pruefen_merkt_sich_das_ergebnis(admin):
    data = anlegen(admin)
    result = admin.post(f"/api/connections/{data['id']}/test").json()
    assert result == {"ok": True, "detail": "passt", "extra": {"bases": ["A"]}}
    assert Connection.objects.get().last_test_ok is True


def test_unbekannte_art_wird_abgewiesen(admin):
    response = post(admin, "/api/connections", {"kind": "gibtsnicht", "label": "x", "url": "https://a.example"})
    assert response.status_code == 400


def test_nur_admins_schreiben(client, db, art):
    get_user_model().objects.create_user("mitarbeiter", password="geheim123")
    assert client.login(username="mitarbeiter", password="geheim123")
    assert client.get("/api/connections").status_code == 200
    response = post(client, "/api/connections", {"kind": "probe", "label": "x", "url": "https://a.example", "secret": "s"})
    assert response.status_code == 403


def test_nicht_in_api_db():
    from core.backend.registry import TABLES

    assert not any(getattr(t, "model", None) is Connection for t in TABLES.values())


def test_mehrere_module_teilen_eine_art(monkeypatch, db):
    kinds: dict = {}
    monkeypatch.setattr(registry, "CONNECTION_KINDS", kinds)
    monkeypatch.setattr(connections, "CONNECTION_KINDS", kinds)
    registry.register_connection_kind(
        ConnectionKind("geteilt", "a.label", FIELDS, pruefung, in_use=lambda c: ["a.nutzt"]), module="a")
    registry.register_connection_kind(
        ConnectionKind("geteilt", "b.label", FIELDS, pruefung, in_use=lambda c: ["b.nutzt", "a.nutzt"]), module="b")
    art = kinds["geteilt"]
    assert art.modules == ("a", "b") and art.label == "a.label"  # die erste Anmeldung bestimmt
    assert art.users(None) == ["a.nutzt", "b.nutzt"]

    # Da, solange eines der Module an ist - mit dessen Texten.
    monkeypatch.setattr(connections, "is_enabled", lambda module: module == "b")
    assert [(k.kind, k.label) for k in connections.available_kinds()] == [("geteilt", "b.label")]
    monkeypatch.setattr(connections, "is_enabled", lambda module: False)
    assert connections.available_kinds() == []

    # Andere Felder oder dasselbe Modul zweimal: abgelehnt.
    with pytest.raises(registry.RegistryError):
        registry.register_connection_kind(ConnectionKind("geteilt", "c.label", FIELDS[:2], pruefung), module="c")
    with pytest.raises(registry.RegistryError):
        registry.register_connection_kind(ConnectionKind("geteilt", "a.label", FIELDS, pruefung), module="a")


def test_normale_konten_sehen_nur_name_und_art(admin, client):
    anlegen(admin, options={"user": "anna"})
    get_user_model().objects.create_user("mitarbeiter", password="geheim123")
    client.logout()
    assert client.login(username="mitarbeiter", password="geheim123")
    zeile = client.get("/api/connections").json()["connections"][0]
    assert set(zeile) == {"id", "kind", "label", "available"}


def test_kein_schluessel_kommt_an_verbindungen(admin):
    """Mit einem erbeuteten Schluessel eines Administrators kaeme man sonst an die Zugaenge anderer Dienste."""
    secret = admin.post("/api/api-keys", data=json.dumps({"name": "x", "scope": "write"}),
                        content_type="application/json").json()["secret"]
    admin.logout()
    for pfad in ("/api/connections", "/api/groups"):
        assert admin.get(pfad, HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401, pfad


def test_feld_nennt_seine_stelle_in_der_app(monkeypatch, admin):
    kinds = {}
    monkeypatch.setattr(registry, "CONNECTION_KINDS", kinds)
    monkeypatch.setattr(connections, "CONNECTION_KINDS", kinds)
    monkeypatch.setattr(connections_api, "CONNECTION_KINDS", kinds)
    feld = {"name": "secret", "label": "x.token", "type": "secret", "open": {"path": "/settings/api", "label": "x.wo"}}
    registry.register_connection_kind(ConnectionKind("mitstelle", "x.label", (FIELDS[0], feld), pruefung))
    art = next(k for k in admin.get("/api/connections").json()["kinds"] if k["kind"] == "mitstelle")
    assert art["fields"][1]["open"] == {"path": "/settings/api", "label": "x.wo"}

    # Nur ein Pfad in der App hinter der Adresse - keine eigene Adresse, kein Weg nach draussen.
    for falsch in ({"path": "settings", "label": "x"}, {"path": "//boese.example/x", "label": "x"},
                   {"path": "https://boese.example", "label": "x"}, {"path": "/x"}, "/x"):
        with pytest.raises(registry.RegistryError):
            registry.register_connection_kind(
                ConnectionKind("falsch", "x.label", ({**feld, "open": falsch},), pruefung))
