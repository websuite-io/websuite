"""Meldungen an Konten (Core 1.3.8, `platform/notifications.py`)."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform.models import Notification
from core.backend.platform.notifications import KEEP, notify


@pytest.fixture
def konten(db):
    User = get_user_model()
    return User.objects.create_user("anna", password="geheim123"), User.objects.create_user("ben", password="geheim123")


def test_jedes_konto_sieht_und_quittiert_nur_seine(client, konten):
    anna, ben = konten
    mine = notify(anna, module="core", key="core.test", params={"n": 1}, href="/dashboard")
    notify(ben, module="core", key="core.test")
    assert client.login(username="anna", password="geheim123")
    body = client.get("/api/notifications").json()
    assert body["unread"] == 1 and [i["id"] for i in body["items"]] == [str(mine.pk)]
    assert body["items"][0]["params"] == {"n": 1} and body["items"][0]["href"] == "/dashboard"

    other = Notification.objects.get(user=ben)
    client.post("/api/notifications/read", data=json.dumps({"ids": [str(other.pk)]}), content_type="application/json")
    other.refresh_from_db()
    assert other.read_at is None
    client.post("/api/notifications/read", data=json.dumps({"all": True}), content_type="application/json")
    assert client.get("/api/notifications").json()["unread"] == 0
    other.refresh_from_db()
    assert other.read_at is None


def test_dedupe_legt_dieselbe_meldung_nur_einmal_an(konten):
    anna, _ = konten
    assert notify(anna, module="core", key="core.test", dedupe="heute") is not None
    assert notify(anna, module="core", key="core.test", dedupe="heute") is None
    assert Notification.objects.count() == 1


def test_nur_pfade_der_app(konten):
    anna, _ = konten
    for bad in ("https://boese.example", "//boese.example", "javascript:alert(1)", "/\t/boese.example", "/\\boese.example"):
        with pytest.raises(ValueError):
            notify(anna, module="core", key="core.test", href=bad)


def test_ein_abgeschaltetes_modul_meldet_nichts(konten, monkeypatch):
    anna, _ = konten
    monkeypatch.setattr("core.backend.registry.state.is_enabled", lambda name: name != "scripts")
    assert notify(anna, module="scripts", key="scripts.reminder.due") is None


def test_alte_meldungen_fallen(konten):
    anna, _ = konten
    for index in range(KEEP + 5):
        notify(anna, module="core", key="core.test", params={"i": index})
    assert Notification.objects.filter(user=anna).count() == KEEP


def test_ohne_anmeldung_nichts(client, konten):
    assert client.get("/api/notifications").status_code == 401
