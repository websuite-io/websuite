"""Die Fenster eines Kontos (Desktop 0.4) - `/api/desktop/windows`."""

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform.models import ModuleSettings

URL = "/api/desktop/windows"

FENSTER = {
    "id": "page:/kpi", "kind": "desktop.page", "title": "KPI", "icon": "ChartColumn",
    "params": {"href": "/kpi"}, "state": "normal", "z": 1, "x": 10, "y": 20, "width": 800, "height": 600,
    "restore": None,
}
LINK = {
    "id": "link:https://openmoto.de", "kind": "desktop.link", "title": "OpenMoto",
    "params": {"url": "https://openmoto.de", "jump": "Start"}, "state": "minimized", "z": 2,
    "x": 40, "y": 50, "width": 900, "height": 600, "restore": {"x": 1, "y": 2, "width": 400, "height": 300},
}


@pytest.fixture
def anmelden(client, db):
    def als(name: str = "anna"):
        get_user_model().objects.create_user(name, password="Richtig-2026-x")
        client.login(username=name, password="Richtig-2026-x")
        return client

    return als


def speichern(client, body):
    return client.put(URL, body, content_type="application/json")


def test_abgemeldet_kein_zugang(client, db):
    assert client.get(URL).status_code == 401
    assert speichern(client, {"windows": []}).status_code == 401


def test_noch_nie_gespeichert(anmelden):
    body = anmelden().get(URL).json()
    assert body == {"windows": None, "snapped": {}, "shortcuts": True, "saved_at": None}


def test_speichern_und_wieder_laden(anmelden):
    client = anmelden()
    snapped = {"page:/kpi": {"zone": {"layout": "halves", "zone": 0}, "restore": {"x": 1, "y": 1, "width": 500, "height": 400}}}
    antwort = speichern(client, {"windows": [FENSTER, LINK], "snapped": snapped})
    assert antwort.status_code == 200
    body = client.get(URL).json()
    assert body["windows"] == [FENSTER, LINK]
    assert body["snapped"] == snapped
    assert body["saved_at"]


def test_jedes_konto_sieht_nur_seine_fenster(client, anmelden):
    speichern(anmelden("anna"), {"windows": [FENSTER]})
    client.logout()
    anmelden("bert")
    assert client.get(URL).json()["windows"] is None
    speichern(client, {"windows": []})
    zeile = ModuleSettings.objects.get(user__username="anna", module="desktop")
    assert zeile.values["windows"] == [FENSTER]


def test_tastenkuerzel_abschalten_laesst_die_fenster(anmelden):
    client = anmelden()
    speichern(client, {"windows": [FENSTER]})
    body = speichern(client, {"shortcuts": False}).json()
    assert body["shortcuts"] is False
    assert body["windows"] == [FENSTER]


def test_andere_werte_der_zeile_bleiben(anmelden):
    client = anmelden()
    user = get_user_model().objects.get(username="anna")
    ModuleSettings.objects.create(user=user, module="desktop", values={"anderes": 1})
    speichern(client, {"windows": [FENSTER]})
    assert ModuleSettings.objects.get(user=user, module="desktop").values["anderes"] == 1


def test_angedockt_nur_fuer_offene_fenster(anmelden):
    client = anmelden()
    snapped = {
        "page:/kpi": {"zone": {"layout": "halves", "zone": 1}, "restore": {"x": 1, "y": 1, "width": 5, "height": 4}},
        "weg": {"zone": {"layout": "halves", "zone": 0}, "restore": {"x": 1, "y": 1, "width": 5, "height": 4}},
        "page:/kaputt": {"zone": {"layout": "riesig", "zone": 0}, "restore": {"x": 1, "y": 1, "width": 5, "height": 4}},
    }
    body = speichern(client, {"windows": [FENSTER], "snapped": snapped}).json()
    assert list(body["snapped"]) == ["page:/kpi"]
    # Schliesst das Fenster, vergisst das Konto auch, wo es angedockt war.
    assert speichern(client, {"windows": []}).json()["snapped"] == {}


@pytest.mark.parametrize("href", ["//boese.example", "https://boese.example", "javascript:alert(1)", "/\\boese.example",
                                  "/\t/boese.example", "/\n/boese.example", "/\x00x"])
def test_seite_im_fenster_nur_als_pfad_der_app(anmelden, href):
    antwort = speichern(anmelden(), {"windows": [{**FENSTER, "params": {"href": href}}]})
    assert antwort.status_code == 422


@pytest.mark.parametrize("url", ["javascript:alert(1)", "data:text/html,x", "//fremd.de", "ftp://x"])
def test_fremde_seite_nur_mit_webadresse(anmelden, url):
    antwort = speichern(anmelden(), {"windows": [{**LINK, "params": {"url": url}}]})
    assert antwort.status_code == 422


@pytest.mark.parametrize(
    "kaputt",
    [
        {**FENSTER, "state": "riesig"},
        {**FENSTER, "width": "breit"},
        {**FENSTER, "id": ""},
        {**FENSTER, "params": {"href": "/kpi", "tief": {"x": 1}}},
        {k: v for k, v in FENSTER.items() if k != "kind"},
    ],
)
def test_unvollstaendiges_abgelehnt(anmelden, kaputt):
    assert speichern(anmelden(), {"windows": [kaputt]}).status_code == 422


def test_doppelt_abgelehnt(anmelden):
    assert speichern(anmelden(), {"windows": [FENSTER, FENSTER]}).status_code == 422


def test_hoechstens_dreissig_fenster(anmelden):
    viele = [{**FENSTER, "id": f"page:/kpi/{i}"} for i in range(31)]
    assert speichern(anmelden(), {"windows": viele}).status_code == 422


def test_zu_gross_abgelehnt(anmelden):
    gross = [{**FENSTER, "id": f"page:/kpi/{i}", "title": "x" * 200, "params": {"href": "/" + "k" * 1999}} for i in range(30)]
    assert speichern(anmelden(), {"windows": gross}).status_code == 413


def test_tastenkuerzel_nur_wahr_oder_falsch(anmelden):
    assert speichern(anmelden(), {"shortcuts": "ja"}).status_code == 422


def test_abgeschaltet_ist_zu(anmelden, monkeypatch):
    client = anmelden()
    monkeypatch.setattr("core.backend.platform.module_gate.is_enabled", lambda name: name != "desktop")
    assert client.get(URL).status_code == 404
