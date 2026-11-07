"""
Nextcloud Deck an Projekten: Board waehlen (nur Administratoren, nur was Deck nennt), lesen (wer das Projekt
sieht), Adresse aus der Verbindung, Fehler ohne Interna, Sicherung, „aus heisst aus“. Deck ist ein Mock
(`httpx.MockTransport`), nie das Netz.
"""

import json

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.outbound import client as outbound
from core.backend.platform.models import Company, CompanyMember, Connection
from modules.projekte.public import Project

from .backup_io import DeckBackup
from .models import ProjectBoard

PASSWORD = "Richtig-2026-x"
BOARDS = "/nc/index.php/apps/deck/api/v1.0/boards"


def put(client, path, body):
    return client.put(path, data=json.dumps(body), content_type="application/json")


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


@pytest.fixture
def deck(db, monkeypatch):
    state = {"calls": [], "status": 200}

    def handler(request: httpx.Request):
        state["calls"].append(request.url.path)
        assert request.headers["OCS-APIRequest"] == "true"
        if request.headers.get("authorization") != httpx.BasicAuth("deck", "app-pass")._auth_header:
            return httpx.Response(401, text="<html>Login /var/www/nextcloud</html>")
        if state["status"] != 200:
            return httpx.Response(state["status"], text="Fehler in /var/www/nextcloud/apps/deck")
        if request.url.path == BOARDS:
            return httpx.Response(200, json=[{"id": 7, "title": "Webseite Acme"}, {"id": 8, "title": "Alt", "archived": True},
                                             {"id": 9, "title": "Andere", "deletedAt": 1700000000}, {"title": "ohne id"}])
        return httpx.Response(404)

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    state["connection"] = Connection.objects.create(kind="nextcloud", label="Cloud", url="https://cloud.example/nc",
                                                    secret="app-pass", options={"username": "deck"})
    return state


@pytest.fixture
def welt(db):
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    User = get_user_model()
    chefin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True)
    anna = User.objects.create_user("anna", password=PASSWORD)
    cora = User.objects.create_user("cora", password=PASSWORD)
    CompanyMember.objects.create(user=anna, company=erste)
    CompanyMember.objects.create(user=cora, company=zweite)
    with acting_as(chefin):
        web = Project.objects.create(user=chefin, name="Webseite", company=erste)
    return {"chefin": chefin, "anna": anna, "cora": cora, "web": web}


def test_ohne_anmeldung_nichts(client, welt):
    assert client.get(f"/api/projekte/deck/projects/{welt['web'].pk}").status_code == 401
    assert client.get("/api/projekte/deck/boards").status_code == 401


def test_boards_zur_auswahl_ohne_archivierte(client, welt, deck):
    login(client, welt["chefin"])
    body = client.get("/api/projekte/deck/boards").json()
    assert body == {"connections": [{"id": str(deck["connection"].pk), "label": "Cloud"}],
                    "connection_id": str(deck["connection"].pk), "boards": [{"id": 7, "title": "Webseite Acme"}]}


def test_verknuepfen_lesen_loesen(client, welt, deck):
    login(client, welt["chefin"])
    path = f"/api/projekte/deck/projects/{welt['web'].pk}"
    assert client.get(path).json() == {"board": None, "cards": {}, "can_edit": True}
    body = put(client, path, {"connection_id": "", "board_id": 7}).json()
    assert body["board"] == {"id": 7, "title": "Webseite Acme", "connection_id": "",
                             "url": "https://cloud.example/nc/index.php/apps/deck/board/7"}
    login(client, welt["anna"])
    assert client.get(path).json() == {"board": body["board"], "cards": {}, "can_edit": False}
    login(client, welt["chefin"])
    assert put(client, path, {"board_id": None}).json()["board"] is None
    assert not ProjectBoard.objects.exists()


def test_nur_boards_die_deck_nennt(client, welt, deck):
    login(client, welt["chefin"])
    path = f"/api/projekte/deck/projects/{welt['web'].pk}"
    for board in (8, 9, 99, "abc"):
        antwort = put(client, path, {"board_id": board})
        assert antwort.status_code == 400, board
    assert put(client, path, {"connection_id": "00000000-0000-0000-0000-000000000000", "board_id": 7}).status_code == 400
    assert not ProjectBoard.objects.exists()


def test_ohne_adminrecht_nicht_waehlen(client, welt, deck):
    login(client, welt["anna"])
    assert client.get("/api/projekte/deck/boards").status_code == 403
    assert put(client, f"/api/projekte/deck/projects/{welt['web'].pk}", {"board_id": 7}).status_code == 403
    assert deck["calls"] == []


def test_fremdes_unternehmen_sieht_das_projekt_nicht(client, welt, deck):
    ProjectBoard.objects.create(project=welt["web"], board_id=7, board_title="Webseite Acme")
    login(client, welt["cora"])
    assert client.get(f"/api/projekte/deck/projects/{welt['web'].pk}").status_code == 404
    assert client.get("/api/db/projekte_deck_boards").json() == []
    login(client, welt["anna"])
    assert [r["board_id"] for r in client.get("/api/db/projekte_deck_boards").json()] == [7]


def test_fehler_ohne_interna(client, welt, deck):
    login(client, welt["chefin"])
    deck["status"] = 500
    antwort = client.get("/api/projekte/deck/boards")
    assert antwort.status_code == 400
    assert "/var/www" not in antwort.content.decode() and "500" in antwort.json()["detail"]
    deck["connection"].secret = "falsch"
    deck["connection"].save()
    deck["status"] = 200
    antwort = client.get("/api/projekte/deck/boards")
    assert antwort.status_code == 400 and "/var/www" not in antwort.content.decode()


def test_sicherung_nur_was_fehlt_und_nur_eigene_projekte(welt, deck):
    with acting_as(welt["chefin"]):
        intern = Project.objects.create(user=welt["chefin"], name="Intern", company=welt["web"].company)
    ProjectBoard.objects.create(project=intern, board_id=3, board_title="Bleibt")
    data = {"projekte_deck_boards": [
        {"project_id": str(welt["web"].pk), "board_id": 7, "board_title": "Webseite Acme", "connection_id": ""},
        {"project_id": str(intern.pk), "board_id": 9, "board_title": "Ersetzt nicht"},
        {"project_id": "00000000-0000-0000-0000-000000000000", "board_id": 1},
        {"project_id": str(welt["web"].pk), "board_id": 0},
        "kaputt",
    ]}
    leer = {"projekte_deck_cards": 0, "projekte_deck_stacks": 0}
    assert DeckBackup().restore(welt["cora"], data, None, set()) == {"projekte_deck_boards": 0, **leer}
    assert DeckBackup().restore(welt["chefin"], data, None, set()) == {"projekte_deck_boards": 1, **leer}
    assert dict(ProjectBoard.objects.values_list("project_id", "board_id")) == {welt["web"].pk: 7, intern.pk: 3}


def test_verbindung_pruefen_und_in_gebrauch(welt, deck):
    from .deck import check_connection, connection_in_use

    assert check_connection(deck["connection"]) == {"ok": True, "detail": "Deck: 1 Boards"}
    assert connection_in_use(deck["connection"]) == []
    ProjectBoard.objects.create(project=welt["web"], board_id=7)
    assert connection_in_use(deck["connection"]) == ["projekte.deck.connection.usedBy"]


def test_aus_heisst_aus(client, welt, deck, settings):
    from core.backend.registry import CONNECTION_KINDS
    from core.backend.registry.state import ModuleState, write_state

    ProjectBoard.objects.create(project=welt["web"], board_id=7, board_title="Webseite Acme")
    login(client, welt["chefin"])
    write_state(settings.DATA_DIR, ModuleState(("projekte",), frozenset({"projekte.deck"}), frozenset()))
    for antwort in (client.get(f"/api/projekte/deck/projects/{welt['web'].pk}"), client.get("/api/projekte/deck/boards"),
                    put(client, f"/api/projekte/deck/projects/{welt['web'].pk}", {"board_id": None})):
        assert antwort.status_code == 404 and antwort["X-Modulstack-Module-Disabled"] == "projekte.deck"
    assert client.get("/api/db/projekte_deck_boards").status_code == 404
    assert deck["calls"] == []
    assert ProjectBoard.objects.count() == 1, "die Daten bleiben"
    assert "projekte.deck" in CONNECTION_KINDS["nextcloud"].modules
