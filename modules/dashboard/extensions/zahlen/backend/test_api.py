"""Kennzahl, Verlauf und Aktivität aus dem Ereignisspeicher (`dashboard.zahlen`, Dashboard 1.0)."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend import registry
from core.backend.platform.models import EventRecord

from .api import period

URL = "/api/dashboard/zahlen"


@pytest.fixture
def ereignisse(monkeypatch):
    """Zwei Arten: eine eines Moduls (Dashboard, immer an), eine des Core (nur Administratoren)."""
    monkeypatch.setitem(registry.EVENTS, "dashboard.probe.created",
                        registry.Event("dashboard.probe.created", "x.created", "dashboard", {}))
    monkeypatch.setitem(registry.EVENTS, "core.probe.failed",
                        registry.Event("core.probe.failed", "x.failed", "core", {}))


@pytest.fixture
def anmelden(client, db):
    def als(name="x", staff=False):
        user = get_user_model().objects.create_user(name, password="geheim123", is_staff=staff)
        client.login(username=name, password="geheim123")
        return user

    return als


def zeile(kind, *, vor_tagen=0, actor=None, **properties):
    return EventRecord.objects.create(at=timezone.now() - timedelta(days=vor_tagen), source=kind.split(".")[0],
                                      kind=kind, actor=actor, properties=properties)


def test_ohne_anmeldung_nichts(client, db):
    assert client.get(f"{URL}/kinds").status_code == 401


def test_arten_nur_was_das_konto_erreicht(client, anmelden, ereignisse):
    anmelden()
    namen = {k["name"] for k in client.get(f"{URL}/kinds").json()["kinds"]}
    assert "dashboard.probe.created" in namen
    assert "core.probe.failed" not in namen  # Ereignisse des Core nur für Administratoren


def test_administrator_sieht_auch_die_des_core(client, anmelden, ereignisse):
    anmelden(staff=True)
    namen = {k["name"] for k in client.get(f"{URL}/kinds").json()["kinds"]}
    assert {"dashboard.probe.created", "core.probe.failed"} <= namen


def test_verlauf_zaehlt_je_tag_und_vergleicht_mit_davor(client, anmelden, ereignisse):
    anmelden()
    for tage in (0, 0, 1, 6):  # im Zeitraum: 4
        zeile("dashboard.probe.created", vor_tagen=tage)
    for tage in (7, 13):  # davor: 2
        zeile("dashboard.probe.created", vor_tagen=tage)
    zeile("dashboard.probe.created", vor_tagen=20)  # zu alt
    zeile("core.probe.failed")  # andere Art
    body = client.get(f"{URL}/series", {"kind": "dashboard.probe.created", "days": 7}).json()
    assert body["total"] == 4 and body["previous_total"] == 2
    assert len(body["values"]) == len(body["previous"]) == len(body["dates"]) == 7
    assert body["values"][-1] == 2 and body["values"][-2] == 1
    assert body["dates"][-1] == timezone.localdate().isoformat()
    assert body["label"] == "x.created"


def test_verlauf_ohne_ereignisse_ist_null_nicht_erfunden(client, anmelden, ereignisse):
    anmelden()
    body = client.get(f"{URL}/series", {"kind": "dashboard.probe.created", "days": 30}).json()
    assert body["values"] == [0] * 30 and body["total"] == 0


def test_fremde_oder_verbotene_art_ist_404(client, anmelden, ereignisse):
    anmelden()
    zeile("core.probe.failed")
    assert client.get(f"{URL}/series", {"kind": "core.probe.failed", "days": 7}).status_code == 404
    assert client.get(f"{URL}/series", {"kind": "gibt.es.nicht", "days": 7}).status_code == 404


def test_nur_angebotene_zeitraeume(client, anmelden, ereignisse):
    anmelden()
    assert client.get(f"{URL}/series", {"kind": "dashboard.probe.created", "days": 3650}).status_code == 400


def test_abgeschaltetes_modul_zaehlt_nicht(client, anmelden, ereignisse, monkeypatch):
    """Ist das Modul einer Art aus (oder nicht für die Gruppen des Kontos frei), gibt es seine Zahl nicht."""
    from . import api

    anmelden()
    monkeypatch.setattr(api, "module_usable", lambda user, module: module != "dashboard")
    assert client.get(f"{URL}/series", {"kind": "dashboard.probe.created", "days": 7}).status_code == 404
    assert "dashboard.probe.created" not in {k["name"] for k in client.get(f"{URL}/kinds").json()["kinds"]}


def test_aktivitaet_nur_das_eigene(client, anmelden, ereignisse):
    andere = get_user_model().objects.create_user("andere", password="geheim123")
    ich = anmelden()
    zeile("dashboard.probe.created", actor=ich, title="Meins", geheim="nie")
    zeile("dashboard.probe.created", vor_tagen=1, actor=ich, name="Älter")
    zeile("dashboard.probe.created", actor=andere, title="Fremd")
    zeile("dashboard.probe.created", title="System")
    zeile("dashboard.probe.created", vor_tagen=40, actor=ich, title="Zu alt")
    items = client.get(f"{URL}/activity").json()["items"]
    assert [i["title"] for i in items] == ["Meins", "Älter"]
    assert items[0]["label"] == "x.created" and items[0]["module"] == "dashboard"
    assert "geheim" not in str(items)  # nur Titel oder Name, nie der ganze Inhalt


def test_aktivitaet_zeigt_einen_vorgang_einmal(client, anmelden, ereignisse, monkeypatch):
    """Zwei Arten zum selben Vorgang im selben Augenblick (Alias) - eine Zeile."""
    monkeypatch.setitem(registry.EVENTS, "dashboard.probe.alias",
                        registry.Event("dashboard.probe.alias", "x.alias", "dashboard", {}))
    ich = anmelden()
    jetzt = timezone.now().replace(microsecond=0)
    for kind in ("dashboard.probe.created", "dashboard.probe.alias"):
        EventRecord.objects.create(at=jetzt, source="dashboard", kind=kind, subject_id="7", actor=ich,
                                   properties={"title": "Weber KG"})
    zeile("dashboard.probe.created", actor=ich, title="Ohne Bezug")
    items = client.get(f"{URL}/activity").json()["items"]
    assert [i["title"] for i in items] == ["Ohne Bezug", "Weber KG"]
    assert items[1]["kind"] == "dashboard.probe.created"  # das zuerst gemeldete, nicht der Alias


def test_aktivitaet_ohne_verbotene_arten(client, anmelden, ereignisse):
    ich = anmelden()
    zeile("core.probe.failed", actor=ich, title="Core")
    assert client.get(f"{URL}/activity").json()["items"] == []


def test_zeitraum_endet_heute_und_beginnt_doppelt_so_weit_vorn():
    dates, start, end = period(7)
    assert len(dates) == 7 and dates[-1] == timezone.localdate()
    assert timezone.localtime(end).date() == dates[-1] + timedelta(days=1)
    assert timezone.localtime(start).date() == dates[0] - timedelta(days=7)


def test_aus_heisst_aus_die_zahlen_sind_weg(client, anmelden, ereignisse, settings):
    """Aus heißt aus (`dashboard.zahlen`): ausgeschaltet antwortet die Tür, nicht der Router."""
    from core.backend.registry.state import ModuleState, write_state

    anmelden(staff=True)
    write_state(settings.DATA_DIR, ModuleState(("dashboard",), frozenset({"dashboard.zahlen"}), frozenset()))
    for pfad in ("kinds", "series?kind=dashboard.probe.created&days=7", "activity"):
        antwort = client.get(f"{URL}/{pfad}")
        assert antwort.status_code == 404
        assert antwort["X-Modulstack-Module-Disabled"] == "dashboard.zahlen"


def test_messpunkte_fuer_den_leistungstest():
    names = {c.name for c in registry.LOAD_CHECKS}
    assert {"dashboard.zahlen.series", "dashboard.zahlen.activity"} <= names
