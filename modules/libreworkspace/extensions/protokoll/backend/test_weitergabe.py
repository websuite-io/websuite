"""Weitergabe an einen anderen Server (Stufe 4): Zustand lesen, bewerten, Alarm einmal je Haenger - aus heisst aus."""

import json
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.outbound import client as outbound_client

from . import weitergabe

PASSWORD = "ein-langes-Passwort-17"
NOW = datetime(2026, 10, 30, 12, 0, tzinfo=timezone.utc)


def iso(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def zustand(**changes) -> dict:
    data = {"configured": True, "target": "log.example.org:6514", "peer": "log.example.org", "interval": 60,
            "active": True, "stats_available": True, "disk_bytes": 0, "max_disk_bytes": 2147483648,
            "stats_at": iso(NOW - timedelta(seconds=30)), "window_start": iso(NOW - timedelta(hours=3)),
            "last_success": iso(NOW - timedelta(seconds=30)), "queue": 0, "processed": 1200, "failed": 0,
            "suspended": False, "discarded": 0, "dropped_recently": False}
    return {**data, **changes}


@pytest.fixture(autouse=True)
def erweiterung(monkeypatch, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    monkeypatch.setenv("MODULSTACK_LW_EXT_URL", "http://127.0.0.1:11124")
    monkeypatch.setenv("MODULSTACK_LW_EXT_KEY", "lwms_test")
    state = {"forwarding": zustand(), "requests": []}

    def handler(request: httpx.Request) -> httpx.Response:
        state["requests"].append(request)
        if request.url.path == "/api/v2/protocol/forwarding/":
            return httpx.Response(200, json=state["forwarding"])
        return httpx.Response(404, text="x")

    monkeypatch.setattr(outbound_client, "_transport", httpx.MockTransport(handler))
    monkeypatch.setattr(outbound_client, "BACKOFF", (0, 0))
    return state


def anmelden(client, staff=True, name="chefin"):
    get_user_model().objects.create_user(name, password=PASSWORD, is_staff=staff, is_superuser=staff)
    assert client.post("/api/auth/login", data=json.dumps({"username": name, "password": PASSWORD}),
                       content_type="application/json").status_code == 200
    return client


def test_bewertung():
    ev = lambda **c: weitergabe.evaluate(zustand(**c), 15, NOW)  # noqa: E731
    assert ev()["state"] == "ok"
    assert weitergabe.evaluate({"configured": False}, 15, NOW)["state"] == "off"
    assert weitergabe.evaluate(None, 15, NOW)["state"] == "off"
    # Eben eingerichtet: noch keine Zaehler - kein Alarm.
    assert ev(stats_at=None, last_success=None, window_start=None)["state"] == "unknown"
    assert ev(stats_at=None, active=False)["reasons"] == ["inactive"]
    # Ziel weg: es wartet, seit 20 Minuten ging nichts hinueber.
    weg = ev(queue=4000, disk_bytes=10_000, last_success=iso(NOW - timedelta(minutes=20)))
    assert weg["state"] == "stuck" and weg["reasons"] == ["no_progress"] and weg["waiting"]
    # Kurz weg (unter der Schwelle) ist noch kein Alarm.
    assert ev(queue=50, last_success=iso(NOW - timedelta(minutes=10)))["state"] == "ok"
    # Nichts zu senden ist kein Haenger, auch wenn lange nichts hinueberging.
    assert ev(last_success=iso(NOW - timedelta(days=2)))["state"] == "ok"
    # Ohne je eine Uebergabe zaehlt der Anfang des Fensters.
    assert ev(queue=3, last_success=None)["reasons"] == ["no_progress"]
    # rsyslog schreibt keine Zaehler mehr.
    assert ev(stats_at=iso(NOW - timedelta(minutes=10)))["reasons"] == ["stale"]
    assert ev(dropped_recently=True)["reasons"] == ["dropped"]
    assert ev(active=False)["reasons"] == ["inactive"]


def test_einstellung_grenzen():
    assert weitergabe.read_settings() == {"stuck_minutes": 15}
    assert weitergabe.write_settings(30) == {"stuck_minutes": 30}
    for bad in (4, 1441, "30", True, None):
        with pytest.raises(ValueError):
            weitergabe.write_settings(bad)


def test_alarm_einmal_je_haenger(db, erweiterung, monkeypatch):
    from core.backend.platform.models import Notification

    gesendet = []
    monkeypatch.setattr(weitergabe.events, "notify", lambda name, data: gesendet.append((name, data)))
    get_user_model().objects.create_user("admin", password=PASSWORD, is_staff=True)
    get_user_model().objects.create_user("mitarbeiter", password=PASSWORD)

    erweiterung["forwarding"] = zustand(stats_at=iso(datetime.now(timezone.utc)))
    weitergabe.watch()
    assert gesendet == []
    erweiterung["forwarding"] = zustand(queue=900, stats_at=iso(datetime.now(timezone.utc)),
                                        last_success=iso(datetime.now(timezone.utc) - timedelta(hours=1)))
    weitergabe.watch()
    weitergabe.watch()
    assert [name for name, _ in gesendet] == ["libreworkspace.protokoll.weitergabe_haengt"]
    assert gesendet[0][1]["target"] == "log.example.org:6514" and gesendet[0][1]["queue"] == 900
    meldungen = Notification.objects.all()
    assert [m.user.username for m in meldungen] == ["admin"]
    assert meldungen[0].href == "/libreworkspace/gesundheit"
    # Laeuft wieder, haengt erneut: ein neuer Alarm.
    erweiterung["forwarding"] = zustand(stats_at=iso(datetime.now(timezone.utc)))
    weitergabe.watch()
    erweiterung["forwarding"] = zustand(queue=1, stats_at=iso(datetime.now(timezone.utc)), dropped_recently=True)
    weitergabe.watch()
    assert len(gesendet) == 2
    assert {r.method for r in erweiterung["requests"]} == {"GET"}


def test_seite_ohne_frische_anmeldung_aendern_nur_frisch(client, db, erweiterung):
    konto = anmelden(client)
    session = konto.session
    session[SESSION_KEY] = time.time() - 3600
    session.save()
    antwort = konto.get("/api/libreworkspace/protokoll/weitergabe").json()
    assert antwort["forwarding"]["target"] == "log.example.org:6514"
    assert antwort["settings"] == {"stuck_minutes": 15}
    assert antwort["evaluation"]["state"] in ("ok", "stuck")
    put = konto.put("/api/libreworkspace/protokoll/weitergabe", data=json.dumps({"stuck_minutes": 30}),
                    content_type="application/json")
    assert put.json()["code"] == "reauth_required"
    assert weitergabe.read_settings() == {"stuck_minutes": 15}


def test_schwelle_speichern(client, db):
    konto = anmelden(client)
    put = lambda body: konto.put("/api/libreworkspace/protokoll/weitergabe", data=json.dumps(body),  # noqa: E731
                                 content_type="application/json")
    assert put({"stuck_minutes": 30}).json() == {"stuck_minutes": 30}
    assert put({"stuck_minutes": 2}).status_code == 400
    assert put({"stuck_minutes": "x"}).status_code == 400


def test_normale_konten_nicht(client, db, erweiterung):
    konto = anmelden(client, staff=False)
    assert konto.get("/api/libreworkspace/protokoll/weitergabe").status_code == 403
    assert erweiterung["requests"] == []


def test_alte_erweiterung_ohne_weitergabe(client, db, erweiterung, monkeypatch):
    monkeypatch.setattr(outbound_client, "_transport", httpx.MockTransport(lambda r: httpx.Response(404, text="x")))
    antwort = anmelden(client).get("/api/libreworkspace/protokoll/weitergabe").json()
    assert antwort["forwarding"] is None and "aktualisieren" in antwort["error"]
    assert weitergabe.watch() == "Erweiterung nicht erreichbar"


def test_aus_heisst_aus(client, db, settings, erweiterung):
    from core.backend.platform import schedules
    from core.backend.registry import EVENTS, SCHEDULES
    from core.backend.registry.state import ModuleState, write_state

    konto = anmelden(client)
    assert SCHEDULES["libreworkspace.protokoll.weitergabe"].module == "libreworkspace.protokoll"
    assert EVENTS["libreworkspace.protokoll.weitergabe_haengt"].module == "libreworkspace.protokoll"
    assert schedules.due(SCHEDULES["libreworkspace.protokoll.weitergabe"])
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"libreworkspace.protokoll"})))
    assert konto.get("/api/libreworkspace/protokoll/weitergabe").status_code == 404
    assert not schedules.due(SCHEDULES["libreworkspace.protokoll.weitergabe"])
    assert erweiterung["requests"] == []
