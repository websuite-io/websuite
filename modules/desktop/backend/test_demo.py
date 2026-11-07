"""Demo-Daten des Desktops (Desktop 1.0): offene Fenster der Demo-Konten, geprueft wie jedes Speichern."""

import pytest
from django.contrib.auth import get_user_model

from core.backend.database.companies import first_company
from core.backend.platform import demo as core_demo
from core.backend.platform.models import ModuleSettings
from core.backend.registry import DEMO_DATA

from . import demo


@pytest.fixture
def kontext(db, settings):
    settings.DEMO = True
    User = get_user_model()
    return core_demo.DemoContext(admin=User.objects.create_user("chef", is_staff=True),
                                 team=User.objects.create_user("team"), companies=[first_company()])


def fenster(user):
    return ModuleSettings.objects.get(user=user, module="desktop").values


def test_angemeldet():
    assert DEMO_DATA["desktop"].create is demo.create and DEMO_DATA["desktop"].clear is demo.clear


def test_zwei_angedockt_eines_minimiert(kontext, monkeypatch):
    monkeypatch.setattr(demo, "is_enabled", lambda name: True)
    result = demo.create(kontext)
    chef = fenster(kontext.admin)
    assert [w["params"]["href"] for w in chef["windows"]] == ["/tickets", "/crm/organisationen", "/kpi"]
    assert [w["state"] for w in chef["windows"]] == ["normal", "normal", "minimized"]
    assert {k: v["zone"] for k, v in chef["snapped"].items()} == {
        "page:/tickets": {"layout": "halves", "zone": 0}, "page:/crm/organisationen": {"layout": "halves", "zone": 1}}
    assert [w["id"] for w in fenster(kontext.team)["windows"]] == ["page:/tickets"]
    assert "4" in str(result["summary"])


def test_nur_eingeschaltete_module_und_nur_seiten_der_app(kontext, monkeypatch):
    monkeypatch.setattr(demo, "is_enabled", lambda name: name == "crm")
    demo.create(kontext)
    chef = fenster(kontext.admin)
    assert [w["id"] for w in chef["windows"]] == ["page:/crm/organisationen"]
    for entry in demo.ADMIN + demo.TEAM:
        assert entry[1].startswith("/") and not entry[1].startswith("//")


def test_wie_ueber_die_api_gespeichert(kontext, monkeypatch, client):
    """Was die Demo anlegt, liefert `/api/desktop/windows` genauso - und nimmt es zurueck."""
    monkeypatch.setattr(demo, "is_enabled", lambda name: True)
    demo.create(kontext)
    kontext.admin.set_password("Richtig-2026-x")
    kontext.admin.save()
    assert client.login(username="chef", password="Richtig-2026-x")
    body = client.get("/api/desktop/windows").json()
    assert body["windows"] == fenster(kontext.admin)["windows"] and body["saved_at"]
    again = client.put("/api/desktop/windows", {"windows": body["windows"], "snapped": body["snapped"]},
                       content_type="application/json")
    assert again.status_code == 200 and again.json()["snapped"] == body["snapped"]


def test_zuruecksetzen_ergibt_denselben_bestand(kontext, monkeypatch):
    monkeypatch.setattr(demo, "is_enabled", lambda name: True)
    demo.create(kontext)
    erst = [w["id"] for w in fenster(kontext.admin)["windows"]]
    demo.clear(kontext)
    assert not ModuleSettings.objects.filter(module="desktop").exists()
    demo.create(kontext)
    assert [w["id"] for w in fenster(kontext.admin)["windows"]] == erst
