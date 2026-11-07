"""Zeitplaene der Module: faellig, Sperre, Fehler, Einstellungen → Module."""

import json
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.utils import timezone

from core.backend.platform import modules_api, schedules
from core.backend.registry import SCHEDULES, RegistryError, Schedule, register_schedule
from core.backend.registry.activation import ModuleSpec, Product
from core.backend.registry.state import ModuleState, write_state


@pytest.fixture
def aufgaben(settings, tmp_path, monkeypatch, db):
    """Eigene Aufgaben statt der echten Module, in einem leeren DATA_DIR."""
    import core.backend.config.urls  # noqa: F401 - die API mit dem echten Produkt bauen, bevor es ersetzt wird
    settings.DATA_DIR = tmp_path
    settings.PRODUCT = Product(name="test", modules=(ModuleSpec(name="demo", version="0.1.0", requires_core=">=0.1"),))
    fresh: dict = {}
    monkeypatch.setattr(schedules, "SCHEDULES", fresh)
    return fresh


def aufgabe(aufgaben, name="demo.holen", every=60, job=lambda: "3 geholt"):
    aufgaben[name] = Schedule(name=name, label="demo.holen", every=every, job=job, module="demo")
    return aufgaben[name]


def test_doppelt_anmelden_scheitert_laut(monkeypatch):
    monkeypatch.setitem(SCHEDULES, "x.y", Schedule("x.y", "x", 1, lambda: None, "x"))
    with pytest.raises(RegistryError):
        register_schedule("x.y", label="x", every=1, job=lambda: None, module="andere")


def test_faellig_nach_intervall(aufgaben):
    eintrag = aufgabe(aufgaben)
    assert schedules.due(eintrag)  # nie gelaufen
    assert schedules.run_due() == ["demo.holen"]
    assert schedules.last_run("demo.holen")["state"] == "done"
    assert schedules.last_run("demo.holen")["result"] == "3 geholt"
    assert not schedules.due(eintrag)
    assert schedules.due(eintrag, timezone.now() + timedelta(minutes=61))


def test_ohne_intervall_nur_von_hand(aufgaben):
    eintrag = aufgabe(aufgaben, every=lambda: 0)
    assert not schedules.due(eintrag)
    call_command("run_schedules", "--only", "demo.holen")
    assert schedules.last_run("demo.holen")["state"] == "done"


def test_abgeschaltetes_modul_laeuft_nicht(aufgaben, settings):
    eintrag = aufgabe(aufgaben)
    write_state(settings.DATA_DIR, ModuleState(("demo",), frozenset({"demo"})))
    assert not schedules.due(eintrag)


def test_fehler_wird_festgehalten_und_haelt_andere_nicht_auf(aufgaben):
    def kaputt():
        raise ValueError("NocoDB antwortet nicht")

    aufgabe(aufgaben, "demo.kaputt", job=kaputt)
    aufgabe(aufgaben, "demo.gut")
    assert schedules.run_due() == ["demo.kaputt", "demo.gut"]
    assert schedules.last_run("demo.kaputt") | {"state": "failed", "error": "NocoDB antwortet nicht"} == schedules.last_run("demo.kaputt")
    assert schedules.last_run("demo.gut")["state"] == "done"


def test_sperre_verhindert_zweiten_lauf(aufgaben):
    innen = []

    def job():
        innen.append(schedules.run(aufgaben["demo.holen"]))  # derselbe Start, waehrend er laeuft
        innen.append(schedules.last_run("demo.holen")["state"])

    aufgabe(aufgaben, job=job)
    assert schedules.run(aufgaben["demo.holen"])
    assert innen == [False, "running"]


def test_abgebrochener_lauf_gilt_als_gescheitert(aufgaben, settings):
    aufgabe(aufgaben)
    (settings.DATA_DIR / "schedules").mkdir()
    (settings.DATA_DIR / "schedules" / "demo.holen.json").write_text(
        json.dumps({"state": "running", "started_at": timezone.now().isoformat()})
    )
    assert schedules.last_run("demo.holen")["state"] == "failed"


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    client.login(username="chefin", password="geheim123")
    return client


def test_einstellungen_zeigen_aufgaben_und_starten_sie(aufgaben, admin, monkeypatch):
    aufgabe(aufgaben)
    gestartet = []
    monkeypatch.setattr(schedules, "launch", lambda name, user: gestartet.append((name, user)))
    demo = admin.get("/api/modules").json()["modules"][0]
    assert demo["schedules"] == [{"name": "demo.holen", "label": "demo.holen", "every_minutes": 60}]
    response = admin.post("/api/modules/demo/schedules/demo.holen/run", data="{}", content_type="application/json")
    assert response.status_code == 200, response.content
    assert gestartet == [("demo.holen", "chefin")]
    assert admin.post("/api/modules/demo/schedules/fremd.x/run", data="{}", content_type="application/json").status_code == 404


def test_ohne_admin_keine_aufgaben(aufgaben, client, db):
    aufgabe(aufgaben)
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    assert client.get("/api/modules").json()["modules"][0]["schedules"] == []
    assert client.post("/api/modules/demo/schedules/demo.holen/run", data="{}", content_type="application/json").status_code == 403


def test_aufgabe_einer_abgeschalteten_erweiterung(aufgaben, admin, monkeypatch, settings):
    """Aus heißt aus: keine Zeile in der Liste, kein „Jetzt ausführen“, kein --only (21.10.2026)."""
    aufgabe(aufgaben)
    aufgaben["demo.extra.abgleich"] = Schedule(name="demo.extra.abgleich", label="x", every=5,
                                                job=lambda: "ok", module="demo.extra")
    gestartet = []
    monkeypatch.setattr(schedules, "launch", lambda name, user: gestartet.append(name))
    assert len(admin.get("/api/modules").json()["modules"][0]["schedules"]) == 2

    write_state(settings.DATA_DIR, ModuleState(("demo",), frozenset({"demo.extra"})))
    assert [s["name"] for s in admin.get("/api/modules").json()["modules"][0]["schedules"]] == ["demo.holen"]
    antwort = admin.post("/api/modules/demo/schedules/demo.extra.abgleich/run", data="{}", content_type="application/json")
    assert antwort.status_code == 409 and "abgeschaltet" in antwort.json()["detail"] and gestartet == []
    with pytest.raises(CommandError, match="abgeschaltet"):
        call_command("run_schedules", "--only", "demo.extra.abgleich")
