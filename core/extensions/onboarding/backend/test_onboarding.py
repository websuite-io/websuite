"""Onboarding: Fortschritt je Benutzer, selbst abhaken, neu starten, Pruefungen der Module, aus heisst aus."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend import registry
from core.backend.platform import practice

from . import onboarding_api
from .models import OnboardingProgress


@pytest.fixture
def anna(client, db):
    user = get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    return user


def test_erledigt_geuebt_uebersprungen(client, anna):
    registry.complete_onboarding_step(anna, "crm.kunde-anlegen")
    onboarding_api.record(anna, "crm.kontakt", "practiced")
    antwort = client.put("/api/onboarding/steps/crm.mail", data=json.dumps({"state": "skipped"}),
                         content_type="application/json")
    assert antwort.status_code == 200
    stand = {k: v["state"] for k, v in client.get("/api/onboarding").json()["progress"].items()}
    assert stand == {"crm.kunde-anlegen": "done", "crm.kontakt": "practiced", "crm.mail": "skipped"}
    # Geuebt macht Erledigtes nicht zu Geuebtem; echt erledigt schlaegt geuebt.
    onboarding_api.record(anna, "crm.kunde-anlegen", "practiced")
    onboarding_api.record(anna, "crm.kontakt", "done")
    stand = {k: v["state"] for k, v in client.get("/api/onboarding").json()["progress"].items()}
    assert stand["crm.kunde-anlegen"] == "done" and stand["crm.kontakt"] == "done"


def test_der_recorder_ist_angeschlossen(anna):
    """Die Erweiterung merkt sich, was ein Modul ueber die Registry meldet."""
    assert practice._recorder is onboarding_api.record
    registry.complete_onboarding_step(anna, "tickets.anlegen")
    assert OnboardingProgress.objects.get(user=anna, step="tickets.anlegen").state == "done"


def test_neu_starten_je_modul_oder_alles(client, anna):
    for step in ("crm.a", "crm.b", "tickets.a"):
        onboarding_api.record(anna, step, "done")
    assert set(client.delete("/api/onboarding?module=crm").json()["progress"]) == {"tickets.a"}
    assert client.delete("/api/onboarding").json()["progress"] == {}
    assert client.delete("/api/onboarding?module=../x").status_code == 400


def test_nur_der_eigene_fortschritt(client, anna):
    berta = get_user_model().objects.create_user("berta", password="geheim123")
    onboarding_api.record(berta, "crm.a", "done")
    assert client.get("/api/onboarding").json()["progress"] == {}
    client.delete("/api/onboarding")
    assert OnboardingProgress.objects.filter(user=berta).count() == 1


def test_geuebt_macht_erledigtes_nicht_zurueck(client, anna):
    def setze(state):
        return client.put("/api/onboarding/steps/crm.a", data=json.dumps({"state": state}),
                          content_type="application/json").json()["progress"]["crm.a"]["state"]

    assert setze("practiced") == "practiced"
    assert setze("done") == "done"
    assert setze("practiced") == "done"


@pytest.mark.parametrize("step,state", [("kein-punkt", "done"), ("crm.a", "fertig"), ("crm." + "x" * 200, "done")])
def test_eingaben_werden_geprueft(client, anna, step, state):
    antwort = client.put(f"/api/onboarding/steps/{step}", data=json.dumps({"state": state}),
                         content_type="application/json")
    assert antwort.status_code == 400


def test_pruefungen_der_module(client, anna, monkeypatch):
    checks = {
        "crm.mail": registry.OnboardingCheck("crm.mail", "crm", lambda user: True),
        "crm.kaputt": registry.OnboardingCheck("crm.kaputt", "crm", lambda user: 1 / 0),
        "crm.nein": registry.OnboardingCheck("crm.nein", "crm", lambda user: False),
    }
    monkeypatch.setattr(registry, "ONBOARDING_CHECKS", checks)
    assert client.get("/api/onboarding").json()["checked"] == ["crm.mail"]


def test_nur_angemeldet(client, db):
    assert client.get("/api/onboarding").status_code == 401


def test_aus_heisst_aus(client, anna, settings, tmp_path):
    """Abgeschaltet: die Endpunkte sind weg und gemerkt wird nichts mehr."""
    from core.backend.registry.state import ModuleState, write_state

    settings.DATA_DIR = tmp_path
    write_state(tmp_path, ModuleState(("crm",), frozenset({"core.onboarding"})))
    registry.complete_onboarding_step(anna, "crm.kunde-anlegen")
    assert not OnboardingProgress.objects.exists()
    assert client.get("/api/onboarding").status_code == 404


@pytest.mark.websuite
def test_alle_pruefungen_laufen_fuer_ein_neues_konto(anna):
    """Jede angemeldete Pruefung der Module antwortet schnell und ohne Fehler - fuer ein neues Konto mit Nein."""
    assert registry.ONBOARDING_CHECKS, "Kein Modul meldet eine Pruefung an"
    for check in registry.ONBOARDING_CHECKS.values():
        assert check.check(anna) is False, check.step


def test_ein_administrator_schaltet_ein_modul_ab(client, anna, db):
    """Abgeschaltet gilt fuer alle Konten; schalten darf nur ein Administrator, frisch angemeldet."""
    import time

    from core.backend.accounts.reauth import SESSION_KEY

    def schalte(c, enabled):
        return c.put("/api/onboarding/modules/crm", data=json.dumps({"enabled": enabled}),
                     content_type="application/json")

    assert schalte(client, False).status_code == 403
    chefin = get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    from django.test import Client

    admin = Client()
    assert admin.login(username="chefin", password="geheim123") and chefin
    session = admin.session
    session[SESSION_KEY] = 0
    session.save()
    assert schalte(admin, False).status_code == 403  # nicht frisch angemeldet
    session[SESSION_KEY] = int(time.time())
    session.save()
    assert schalte(admin, False).json()["off"] == ["crm"]
    assert client.get("/api/onboarding").json()["off"] == ["crm"]
    assert schalte(admin, True).json()["off"] == []
    assert admin.put("/api/onboarding/modules/..", data=json.dumps({"enabled": True}),
                     content_type="application/json").status_code in (400, 404)


def test_fortschritt_in_der_sicherung(anna):
    from .backup_io import OnboardingBackup

    onboarding_api.record(anna, "crm.a", "done")
    onboarding_api.record(anna, "crm.b", "practiced")
    beitrag = OnboardingBackup()
    [(name, table, rows)] = list(beitrag.export(anna))
    zeilen = [{c: getattr(r, c) for c in ("step", "state")} for r in rows]
    assert name == "onboarding_progress" and zeilen == [{"step": "crm.a", "state": "done"},
                                                        {"step": "crm.b", "state": "practiced"}]
    beitrag.clear(anna)
    assert not OnboardingProgress.objects.filter(user=anna).exists()
    kaputt = [{"step": "../x", "state": "done"}, {"step": "crm.c", "state": "fertig"}, "nichts"]
    assert beitrag.restore(anna, {"onboarding_progress": zeilen + kaputt}, None, []) == {"Onboarding": 2}
    assert dict(OnboardingProgress.objects.filter(user=anna).values_list("step", "state")) == {
        "crm.a": "done", "crm.b": "practiced"}


def test_fortschritt_im_team_nur_fuer_administratoren_und_nur_zahlen(client, anna, monkeypatch):
    from django.test import Client

    berta = get_user_model().objects.create_user("berta", password="geheim123")
    get_user_model().objects.create_user("weg", password="geheim123", is_active=False)
    onboarding_api.record(anna, "crm.a", "done")
    onboarding_api.record(berta, "crm.a", "practiced")  # geuebt zaehlt nicht
    onboarding_api.record(berta, "crm.b", "skipped")
    checks = dict(registry.ONBOARDING_CHECKS)
    checks["crm.c"] = registry.OnboardingCheck("crm.c", "crm", lambda user: True, lambda: [berta.pk, 99999])
    checks["crm.d"] = registry.OnboardingCheck("crm.d", "crm", lambda user: True, lambda: 1 / 0)
    monkeypatch.setattr(registry, "ONBOARDING_CHECKS", checks)

    assert client.get("/api/onboarding/team?steps=crm.a").status_code == 403
    chefin = get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    admin = Client()
    assert admin.login(username="chefin", password="geheim123") and chefin
    antwort = admin.get("/api/onboarding/team?steps=crm.a,crm.b,crm.c,crm.d").json()
    assert antwort == {"members": 3, "steps": {"crm.a": 1, "crm.b": 1, "crm.c": 1, "crm.d": 0}}
    assert admin.get("/api/onboarding/team?steps=../x").status_code == 400
