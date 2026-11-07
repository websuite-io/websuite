"""Deck-Aufgaben: Boards, Karten gefiltert, Links in Deck, Fehler ohne Interna, „aus heisst aus“."""

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache

from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection

PASSWORD = "ein-langes-Passwort-17"
REST = "/index.php/apps/deck/api/v1.0"


def person(uid):
    return {"participant": {"uid": uid, "displayname": uid.title()}, "type": 0}


STACKS = [
    {"id": 11, "title": "In Arbeit", "order": 1, "cards": [
        {"id": 103, "title": "Angebot Acme", "duedate": "2026-10-28T23:00:00+00:00", "order": 0,
         "assignedUsers": [person("dustin")], "labels": [{"title": "Kunde", "color": "ff0000"}]},
        {"id": 104, "title": "Archiviert", "archived": True, "assignedUsers": [person("dustin")]},
        {"id": 105, "title": "Erledigt", "done": "2026-10-20T10:00:00+00:00", "assignedUsers": [person("dustin")]},
    ]},
    {"id": 10, "title": "Neu", "order": 0, "cards": [
        {"id": 101, "title": "Ohne Datum", "duedate": None, "order": 0, "assignedUsers": [person("dustin")]},
        {"id": 102, "title": "Rechnung", "duedate": "2026-10-27T09:00:00+00:00", "order": 1,
         "assignedUsers": [person("clara")]},
    ]},
]


@pytest.fixture(autouse=True)
def leer():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def anmelden(client, db):
    """Vorgabe Administrator - der sieht alle Boards; Konten ohne Adminrecht nur freigegebene."""

    def als(name="dustin", staff=True):
        get_user_model().objects.create_user(name, password=PASSWORD, is_staff=staff)
        client.login(username=name, password=PASSWORD)
        return client

    return als


@pytest.fixture
def deck(db, monkeypatch):
    state = {"calls": [], "status": 200}

    def handler(request: httpx.Request):
        state["calls"].append(request.url.path)
        assert request.headers["OCS-APIRequest"] == "true"
        if request.headers.get("authorization") != httpx.BasicAuth("deck", "app-pass")._auth_header:
            return httpx.Response(401, text="<html>Login /var/www/nextcloud</html>")
        if state["status"] != 200:
            return httpx.Response(state["status"])
        if request.url.path == f"/nc{REST}/boards":
            return httpx.Response(200, json=[{"id": 7, "title": "Dustin"}, {"id": 8, "title": "Alt", "archived": True}])
        if request.url.path == f"/nc{REST}/boards/7/stacks":
            return httpx.Response(200, json=STACKS)
        return httpx.Response(404)

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    connection = Connection.objects.create(kind="nextcloud", label="Cloud", url="https://cloud.example/nc",
                                           secret="app-pass", options={"username": "deck"})
    state["connection"] = connection
    state["board"] = f"{connection.pk}:7"
    return state


def test_ohne_anmeldung_nichts(client, db):
    assert client.get("/api/dashboard/nextcloud/boards").status_code == 401
    assert client.get("/api/dashboard/nextcloud/cards").status_code == 401


def test_boards_zur_auswahl(anmelden, deck):
    body = anmelden().get("/api/dashboard/nextcloud/boards").json()
    assert body == {"boards": [{"value": deck["board"], "label": "Dustin", "connection": "Cloud"}], "failed": []}


def test_karten_nach_faelligkeit_ohne_archivierte_und_erledigte(anmelden, deck):
    body = anmelden().get("/api/dashboard/nextcloud/cards", {"board": deck["board"]}).json()
    assert [c["title"] for c in body["cards"]] == ["Rechnung", "Angebot Acme", "Ohne Datum"]
    assert body["board"] == {"title": "Dustin", "url": "https://cloud.example/nc/index.php/apps/deck/board/7"}
    erste = body["cards"][0]
    assert erste["stack"] == "Neu" and erste["url"] == "https://cloud.example/nc/index.php/apps/deck/board/7/card/102"
    assert "app-pass" not in str(body)


def test_nur_mir_zugewiesene_und_spalten_und_anzahl(anmelden, deck):
    c = anmelden("dustin")
    mine = c.get("/api/dashboard/nextcloud/cards", {"board": deck["board"], "mine": "true"}).json()
    assert [k["title"] for k in mine["cards"]] == ["Angebot Acme", "Ohne Datum"] and mine["user"] == "dustin"
    andere = c.get("/api/dashboard/nextcloud/cards", {"board": deck["board"], "mine": "true", "user": "Clara"}).json()
    assert [k["title"] for k in andere["cards"]] == ["Rechnung"]
    spalte = c.get("/api/dashboard/nextcloud/cards", {"board": deck["board"], "stacks": "in arbeit"}).json()
    assert [k["title"] for k in spalte["cards"]] == ["Angebot Acme"]
    eins = c.get("/api/dashboard/nextcloud/cards", {"board": deck["board"], "limit": 1}).json()
    assert len(eins["cards"]) == 1 and eins["total"] == 3


def test_spalten_kommen_eine_minute_aus_dem_speicher(anmelden, deck):
    c = anmelden()
    c.get("/api/dashboard/nextcloud/cards", {"board": deck["board"]})
    c.get("/api/dashboard/nextcloud/cards", {"board": deck["board"], "mine": "true"})
    assert deck["calls"].count(f"/nc{REST}/boards/7/stacks") == 1


def test_nur_boards_ueber_eine_nextcloud_verbindung(anmelden, deck):
    c = anmelden()
    fremd = Connection.objects.create(kind="nocodb", label="N", url="https://noco.example", secret="x")
    for board in ("", "7", f"{fremd.pk}:7", f"{deck['connection'].pk}:../../ocs", "kaputt:7"):
        assert c.get("/api/dashboard/nextcloud/cards", {"board": board}).status_code == 400
    assert not any("noco" in path for path in deck["calls"])


def test_fehler_von_nextcloud_ohne_interna(anmelden, deck):
    deck["connection"].secret = "falsch"
    deck["connection"].save()
    c = anmelden()
    antwort = c.get("/api/dashboard/nextcloud/cards", {"board": deck["board"]})
    assert antwort.status_code == 502
    assert "App-Passwort" in antwort.json()["detail"] and "/var/www" not in antwort.json()["detail"]
    liste = c.get("/api/dashboard/nextcloud/boards").json()
    assert liste["boards"] == [] and liste["failed"][0]["connection"] == "Cloud"


def test_verbindung_pruefen(deck):
    from django.apps import apps

    from .api import check_connection

    assert check_connection(deck["connection"])["ok"]
    assert apps.is_installed("modules.dashboard.extensions.nextcloud.backend")


def test_abgeschaltet_antwortet_nichts(anmelden, deck, settings):
    from core.backend.registry.state import ModuleState, write_state

    c = anmelden()
    write_state(settings.DATA_DIR, ModuleState(("dashboard",), frozenset({"dashboard.nextcloud"}), frozenset()))
    for path in ("/api/dashboard/nextcloud/boards", f"/api/dashboard/nextcloud/cards?board={deck['board']}"):
        antwort = c.get(path)
        assert antwort.status_code == 404 and antwort["X-Modulstack-Module-Disabled"] == "dashboard.nextcloud"
    assert deck["calls"] == []


def test_verbindungsart_bleibt_mit_anderen_anmeldungen(settings):
    """Die Art `nextcloud` meldet auch Deck/CRM an - aus ist hier nur die eigene Anmeldung."""
    from core.backend.registry import CONNECTION_KINDS

    assert "dashboard.nextcloud" in CONNECTION_KINDS["nextcloud"].modules


# --- Freigabe: ohne Adminrecht nur, was ein Administrator freigibt -------------------------------


def freigeben(client, values):
    import json

    return client.put("/api/dashboard/nextcloud/settings", data=json.dumps({"shared": values}),
                      content_type="application/json")


def test_ohne_freigabe_sieht_ein_konto_ohne_adminrecht_nichts(anmelden, deck):
    c = anmelden("clara", staff=False)
    assert c.get("/api/dashboard/nextcloud/boards").json()["boards"] == []
    antwort = c.get("/api/dashboard/nextcloud/cards", {"board": deck["board"]})
    assert antwort.status_code == 403 and "frei" in antwort.json()["detail"]
    assert deck["calls"] == []  # nichts ging an Nextcloud


def test_freigegebene_boards_fuer_alle(anmelden, deck, client):
    from django.test import Client

    chef = Client()
    get_user_model().objects.create_user("chef", password=PASSWORD, is_staff=True)
    chef.login(username="chef", password=PASSWORD)
    c = anmelden("clara", staff=False)
    assert freigeben(c, [deck["board"]]).status_code == 403  # nur Administratoren
    assert c.get("/api/dashboard/nextcloud/settings").status_code == 403
    assert freigeben(chef, ["quatsch"]).status_code == 400
    assert freigeben(chef, [deck["board"]]).json() == {"shared": [deck["board"]]}
    assert chef.get("/api/dashboard/nextcloud/settings").json() == {"shared": [deck["board"]]}
    assert [b["value"] for b in c.get("/api/dashboard/nextcloud/boards").json()["boards"]] == [deck["board"]]
    assert c.get("/api/dashboard/nextcloud/cards", {"board": deck["board"]}).status_code == 200
    anderes = f"{deck['connection'].pk}:9"
    assert c.get("/api/dashboard/nextcloud/cards", {"board": anderes}).status_code == 403


def test_fehler_der_verbindung_nennt_einem_konto_ohne_adminrecht_keine_einzelheiten(anmelden, deck, monkeypatch):
    """Wie die Liste der Boards: Einzelheiten zur Verbindung (Host, Grund) nur für Administratoren."""
    from django.test import Client

    from . import api

    chef = Client()
    get_user_model().objects.create_user("chef", password=PASSWORD, is_staff=True)
    chef.login(username="chef", password=PASSWORD)
    assert freigeben(chef, [deck["board"]]).status_code == 200

    def kaputt(connection, path):
        raise api.NextcloudError("nc.intern.lan nicht erreichbar (Connection refused 10.0.0.5)")

    monkeypatch.setattr(api, "deck_get", kaputt)
    c = anmelden("clara", staff=False)
    antwort = c.get("/api/dashboard/nextcloud/cards", {"board": deck["board"]})
    assert antwort.status_code == 502
    assert "intern" not in antwort.json()["detail"] and "10.0.0.5" not in antwort.json()["detail"]
    assert "intern.lan" in chef.get("/api/dashboard/nextcloud/cards", {"board": deck["board"]}).json()["detail"]
