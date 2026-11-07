"""Ausfaelle (Server 0.1.3): oeffnen, schliessen, nicht doppelt, Verfuegbarkeit, Ereignisse, Sicherung."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.platform.models import EventRecord

from . import client, health, monitors, outages
from .models import Outage


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


def blick(app_state="running", db_state="up", web_state="up", with_app=True):
    apps = []
    if with_app:
        apps.append({"id": "matrix", "name": "Matrix", "health": app_state, "parts": [
            {"name": "matrix-web-1", "kind": "container", "state": web_state},
            {"name": "matrix-db-1", "kind": "container", "state": db_state},
        ]})
    return {"apps": apps, "system": [], "server": {}}


T0 = timezone.now().replace(microsecond=0) - timedelta(hours=2)


def test_ausfall_oeffnen_und_schliessen_mit_dauer(db, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        assert outages.record(blick(), T0) == (0, 0)
        assert outages.record(blick("degraded", "down"), T0 + timedelta(minutes=1)) == (2, 0)
        assert outages.record(blick("degraded", "down"), T0 + timedelta(minutes=2)) == (0, 0)
        assert outages.record(blick(), T0 + timedelta(minutes=13)) == (0, 2)
    rows = {(o.part, o.state, o.duration_seconds) for o in Outage.objects.all()}
    assert rows == {("", "degraded", 720), ("matrix-db-1", "down", 720)}
    events = [(r.kind, r.properties["part"]) for r in EventRecord.objects.order_by("id")
              if r.kind.startswith("libreworkspace.outage")]
    assert sorted(events) == sorted([("libreworkspace.outage.started", ""), ("libreworkspace.outage.started", "matrix-db-1"),
                                     ("libreworkspace.outage.ended", ""), ("libreworkspace.outage.ended", "matrix-db-1")])


def test_nach_neustart_nicht_doppelt(db):
    """Offen ist, was in der Tabelle offen ist - ein Neustart der WebSuite oeffnet nichts neu."""
    outages.record(blick("failed", "down", "down"), T0)
    # Neuer Prozess: nichts im Speicher, gleicher Zustand.
    outages.record(blick("failed", "down", "down"), T0 + timedelta(minutes=5))
    assert Outage.objects.filter(ended_at__isnull=True).count() == 3
    assert Outage.objects.count() == 3


def test_schlimmer_wird_vermerkt_unbekannt_aendert_nichts(db):
    outages.record(blick("degraded"), T0)
    outages.record(blick("failed"), T0 + timedelta(minutes=1))
    outages.record(blick("unknown"), T0 + timedelta(minutes=2))
    outage = Outage.objects.get(part="")
    assert (outage.state, outage.ended_at) == ("failed", None)


def test_weg_ist_weg(db):
    outages.record(blick("failed", "down"), T0)
    outages.record(blick(with_app=False), T0 + timedelta(minutes=3))
    assert not Outage.objects.filter(ended_at__isnull=True).exists()


def test_verfuegbarkeit_und_kennzahlen(db):
    now = timezone.now()
    Outage.objects.create(app="matrix", app_name="Matrix", state="failed", started_at=now - timedelta(hours=3),
                          ended_at=now - timedelta(hours=2), duration_seconds=3600)
    Outage.objects.create(app="matrix", app_name="Matrix", state="degraded", started_at=now - timedelta(days=10),
                          ended_at=now - timedelta(days=10) + timedelta(minutes=30), duration_seconds=1800)
    Outage.objects.create(app="matrix", app_name="Matrix", part="matrix-db-1", state="down",
                          started_at=now - timedelta(hours=3), ended_at=now - timedelta(hours=2), duration_seconds=3600)
    [matrix] = outages.availability(now)
    assert matrix["availability"]["24h"] == pytest.approx(100 - 100 / 24, abs=0.01)
    assert matrix["availability"]["7d"] == pytest.approx(100 - 100 / (7 * 24), abs=0.01)
    assert matrix["availability"]["30d"] == pytest.approx(100 - 150 / (30 * 24), abs=0.01)
    assert (matrix["count"], matrix["longest_seconds"], matrix["mean_seconds"], matrix["part_outages"]) == (2, 3600, 2700, 1)


def test_aufraeumen_nach_400_tagen(db):
    now = timezone.now()
    Outage.objects.create(app="a", state="down", started_at=now - timedelta(days=402), ended_at=now - timedelta(days=401))
    Outage.objects.create(app="a", state="down", started_at=now - timedelta(days=30), ended_at=now - timedelta(days=29))
    Outage.objects.create(app="a", state="down", started_at=now - timedelta(days=500))  # noch offen: bleibt
    assert outages.cleanup(now) == 1
    assert Outage.objects.count() == 2


def test_blick_jede_minute_einstellbar(db, monkeypatch):
    monkeypatch.setattr(client, "configured", lambda: True)
    assert health.interval() == 1
    health.write_settings({"every": 15})
    assert health.interval() == 15
    health.write_settings({"every": 99})
    assert health.read_settings()["every"] == 15
    monkeypatch.setattr(client, "configured", lambda: False)
    assert health.interval() == 0


def test_blick_schreibt_ausfaelle(db, monkeypatch):
    antworten = [blick(), blick("failed", "down", "down"), blick()]
    monkeypatch.setattr(client, "get", lambda path, **p: antworten.pop(0))
    health.watch()
    assert "begonnen" in health.watch()
    assert Outage.objects.filter(ended_at__isnull=True).count() == 3
    health.watch()
    assert not Outage.objects.filter(ended_at__isnull=True).exists()


def test_unerreichbar_laesst_ausfaelle_offen(db, monkeypatch):
    antworten = [blick("failed"), client.ExtensionError("weg")]

    def get(path, **p):
        antwort = antworten.pop(0)
        if isinstance(antwort, Exception):
            raise antwort
        return antwort

    monkeypatch.setattr(client, "get", get)
    health.watch()
    health.watch()
    assert Outage.objects.filter(part="", ended_at__isnull=True).count() == 1


def test_sicherung_nur_fuer_administratoren_und_ohne_doppelte(db):
    users = get_user_model().objects
    chefin = users.create_user("chefin", password="x", is_staff=True)
    anna = users.create_user("anna", password="x")
    outages.record(blick("failed"), T0)
    backup = outages.OutagesBackup()
    [(name, table, queryset)] = list(backup.export(chefin))
    assert name == "libreworkspace_outages" and queryset.count() == 1
    assert list(backup.export(anna))[0][2].count() == 0
    rows = [{"app": "matrix", "part": "", "state": "failed", "started_at": T0.isoformat()},
            {"app": "jitsi", "part": "jitsi-web-1", "state": "down", "started_at": T0.isoformat(),
             "ended_at": (T0 + timedelta(minutes=4)).isoformat(), "duration_seconds": 240}]
    assert backup.restore(anna, {"libreworkspace_outages": rows}, None, set()) == {}
    assert backup.restore(chefin, {"libreworkspace_outages": rows}, None, set()) == {"Ausfälle der Apps": 1}
    assert Outage.objects.get(app="jitsi").duration_seconds == 240


@pytest.fixture
def quelle(monkeypatch):
    """Eine Quelle der Monitore wie `libreworkspace.uptimekuma` - der Core gilt immer als an."""
    antworten = []

    def fetch():
        antwort = antworten.pop(0)
        if isinstance(antwort, Exception):
            raise antwort
        return antwort

    monkeypatch.setattr(monitors, "_SOURCES", {"probe": (fetch, "core")})
    return antworten


def test_monitore_als_teile_mit_ausfaellen(db, monkeypatch, quelle):
    monkeypatch.setattr(client, "get", lambda path, **p: blick())
    quelle += [[{"name": "Matrix", "app": "matrix", "state": "down"}, {"name": "Webseite", "state": "down"}],
               RuntimeError("weg"),
               []]
    health.watch()
    rows = {(o.app, o.app_name, o.part, o.kind) for o in Outage.objects.filter(ended_at__isnull=True)}
    assert rows == {("matrix", "Matrix", "Monitor: Matrix", "monitor"),
                    ("uptimekuma", "Uptime Kuma", "Monitor: Webseite", "monitor")}
    # Antwortet die Quelle nicht, bleibt offen, was offen ist.
    health.watch()
    assert Outage.objects.filter(ended_at__isnull=True).count() == 2
    # Ist sie aus (keine Monitore mehr), geht es zu.
    health.watch()
    assert not Outage.objects.filter(ended_at__isnull=True).exists()
    # Monitore aendern die Verfuegbarkeit der App nicht.
    assert outages.availability() == []


def test_abgeschaltete_quelle_wird_nicht_gefragt(monkeypatch, settings):
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"libreworkspace.uptimekuma"})))
    gefragt = []
    monkeypatch.setattr(monitors, "_SOURCES", {"aus": (lambda: gefragt.append(1) or [], "libreworkspace.uptimekuma")})
    assert monitors.collect() == ([], [])
    assert gefragt == []
