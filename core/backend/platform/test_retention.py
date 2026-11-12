"""Aufbewahrungsfristen (Core 1.3.8): taeglich loeschen, was aelter ist - mit Protokoll; einstellbar, auch „nie“."""

import json
import time
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend import registry
from core.backend.accounts.reauth import SESSION_KEY
from core.backend.platform import retention
from core.backend.platform.models import EventRecord, Notification


@pytest.fixture(autouse=True)
def daten(settings, tmp_path, monkeypatch, db):
    settings.DATA_DIR = tmp_path
    frist = registry.Retention("core.probe", "core", Notification, "created_at", 30, "x")
    monkeypatch.setattr(registry, "RETENTIONS", {"core.probe": frist})
    return frist


@pytest.fixture
def chefin(client):
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    assert client.login(username="chefin", password="geheim123")
    session = client.session
    session[SESSION_KEY] = int(time.time())
    session.save()
    return client


def meldungen(alter_tage: list[int]):
    user = get_user_model().objects.create_user("anna", password="geheim123")
    for tage in alter_tage:
        row = Notification.objects.create(user=user, module="core", key="x")
        Notification.objects.filter(pk=row.pk).update(created_at=timezone.now() - timedelta(days=tage))
    return user


def test_loescht_was_aelter_ist_und_schreibt_es_ins_protokoll():
    meldungen([1, 29, 31, 400])
    assert retention.cleanup() == "core.probe: 2"
    assert Notification.objects.count() == 2
    eintrag = EventRecord.objects.get(kind="core.retention.deleted")
    assert eintrag.properties == {"name": "core.probe", "module": "core", "days": 30, "deleted": 2}
    assert retention.cleanup() == ""  # nichts mehr zu tun - kein leerer Eintrag


def test_einstellen_auch_nie(chefin):
    meldungen([10, 100])

    def setze(days):
        return chefin.put("/api/retention/core.probe", data=json.dumps({"days": days}), content_type="application/json")

    assert chefin.get("/api/retention").json() == [
        {"name": "core.probe", "module": "core", "label": "x", "default": 30, "days": 30}]
    assert setze(0).json()[0]["days"] == 0
    retention.cleanup()
    assert Notification.objects.count() == 2  # nie
    assert setze(5).json()[0]["days"] == 5
    retention.cleanup()
    assert Notification.objects.count() == 0
    # Zurueck auf die Vorgabe: nichts mehr gemerkt.
    setze(30)
    assert retention.overrides() == {}


@pytest.mark.parametrize("days", [-1, 4000, "30", True, None, 1.5])
def test_unsinn_wird_abgelehnt(chefin, days):
    antwort = chefin.put("/api/retention/core.probe", data=json.dumps({"days": days}), content_type="application/json")
    assert antwort.status_code == 400


def test_nur_ein_administrator_frisch_angemeldet(client, chefin):
    session = chefin.session
    session[SESSION_KEY] = 0
    session.save()
    assert chefin.put("/api/retention/core.probe", data=json.dumps({"days": 5}),
                      content_type="application/json").status_code == 403
    from django.test import Client

    anna = Client()
    get_user_model().objects.create_user("berta", password="geheim123")
    assert anna.login(username="berta", password="geheim123")
    assert anna.get("/api/retention").status_code == 403
    assert chefin.put("/api/retention/gibt.es.nicht", data=json.dumps({"days": 5}),
                      content_type="application/json").status_code in (403, 404)


def test_anmelden_wird_geprueft():
    with pytest.raises(registry.RegistryError):
        registry.register_retention("ki.x", model=Notification, field="created_at", days=30, label="x", module="crm")
    with pytest.raises(registry.RegistryError):
        registry.register_retention("crm.x", model=Notification, field="gibtsnicht", days=30, label="x", module="crm")
    with pytest.raises(registry.RegistryError):
        registry.register_retention("crm.x", model=Notification, field="created_at", days=0, label="x", module="crm")
