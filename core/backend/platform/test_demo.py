"""Demo-Daten (Core 1.3.7): Registry, Reihenfolge, nur auf einer Demo-Instanz, ruhig, nichts nach aussen."""

import os
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend import registry
from core.backend.outbound import DemoBlocked, client, request
from core.backend.platform import demo, events
from core.backend.platform.models import EventRecord, OutboundCall
from core.backend.registry import RegistryError, demo_data_in_order, register_demo_data


@pytest.fixture
def anbieter(monkeypatch):
    """Eine eigene Liste je Test - die echte ist beim Start schon gefuellt."""
    fresh: dict = {}
    monkeypatch.setattr(registry, "DEMO_DATA", fresh)
    return fresh


@pytest.fixture
def kontext(db):
    User = get_user_model()
    from core.backend.database.companies import first_company

    return demo.DemoContext(admin=User.objects.create_user("a", is_staff=True), team=User.objects.create_user("t"),
                            companies=[first_company()])


def test_doppelt_anmelden_scheitert_laut(anbieter):
    register_demo_data("crm", create=lambda c: None)
    with pytest.raises(RegistryError):
        register_demo_data("crm", create=lambda c: None)
    with pytest.raises(RegistryError):
        register_demo_data("x", create="keine Funktion")


def test_reihenfolge_nach_order_und_after(anbieter):
    register_demo_data("tickets", create=lambda c: None, order=10, after=("crm",))
    register_demo_data("crm", create=lambda c: None, order=50)
    register_demo_data("kpi", create=lambda c: None, order=5)
    assert [d.module for d in demo_data_in_order()] == ["kpi", "crm", "tickets"]
    # Ein abgeschaltetes Modul faellt heraus; `after` darauf wird ignoriert.
    assert [d.module for d in demo_data_in_order(lambda m: m != "crm")] == ["kpi", "tickets"]


def test_kreis_in_after_scheitert(anbieter):
    register_demo_data("a", create=lambda c: None, after=("b",))
    register_demo_data("b", create=lambda c: None, after=("a",))
    with pytest.raises(RegistryError):
        demo_data_in_order()


def test_ohne_demo_instanz_nichts(anbieter, kontext, settings):
    settings.DEMO = False
    calls = []
    register_demo_data("crm", create=lambda c: calls.append("create"), clear=lambda c: calls.append("clear"))
    with pytest.raises(demo.DemoRefused):
        demo.run(kontext, reset=True)
    with pytest.raises(demo.DemoRefused):
        demo.clear(kontext)
    assert calls == []


def test_anlegen_und_zuruecksetzen(anbieter, kontext, settings, monkeypatch):
    settings.DEMO = True
    monkeypatch.setattr(demo, "is_enabled", lambda module: True)
    calls = []
    register_demo_data("tickets", create=lambda c: calls.append(("create", "tickets", dict(c.results))),
                       clear=lambda c: calls.append(("clear", "tickets")), after=("crm",))
    register_demo_data("crm", create=lambda c: (calls.append(("create", "crm")), {"summary": "3", "ids": [1]})[1],
                       clear=lambda c: calls.append(("clear", "crm")))
    out = demo.run(kontext, reset=True)
    assert calls == [("clear", "tickets"), ("clear", "crm"), ("create", "crm"),
                     ("create", "tickets", {"crm": {"summary": "3", "ids": [1]}})]
    assert [(o["module"], o["ok"], o["result"]) for o in out] == [("crm", True, "3"), ("tickets", True, "")]


def test_ein_fehler_haelt_die_anderen_nicht_auf(anbieter, kontext, settings, monkeypatch):
    settings.DEMO = True
    monkeypatch.setattr(demo, "is_enabled", lambda module: True)

    def kaputt(context):
        raise ValueError("geheimer Pfad /srv/x")

    register_demo_data("a", create=kaputt, order=1)
    register_demo_data("b", create=lambda c: "ok", order=2)
    out = demo.run(kontext)
    assert [(o["module"], o["ok"]) for o in out] == [("a", False), ("b", True)]
    # Ins Ergebnis kommt nur die Art des Fehlers, kein Text mit Pfaden.
    assert out[0]["result"] == "ValueError"


def test_fester_zufall_je_modul(kontext):
    assert kontext.random("crm").random() == kontext.random("crm").random()
    assert kontext.random("crm").random() != kontext.random("tickets").random()


def test_beim_anlegen_keine_ereignisse(anbieter, kontext, settings, monkeypatch,
                                       django_capture_on_commit_callbacks):
    settings.DEMO = True
    monkeypatch.setattr(demo, "is_enabled", lambda module: True)
    monkeypatch.setitem(registry.EVENTS, "core.ding.created", registry.Event("core.ding.created", "x", "core", {}))
    register_demo_data("x", create=lambda c: events.emit("core.ding.created", {"id": "1"}))
    with django_capture_on_commit_callbacks(execute=True):
        demo.run(kontext)
    assert not EventRecord.objects.filter(kind="core.ding.created").exists()
    # Ausserhalb kommt es an - der Test prueft also wirklich etwas.
    with django_capture_on_commit_callbacks(execute=True):
        events.emit("core.ding.created", {"id": "2"})
    assert EventRecord.objects.filter(kind="core.ding.created").count() == 1


def test_vorgabe_loeschen_nimmt_die_modelle_der_app(db, monkeypatch):
    from django.utils import timezone

    assert demo.clear_module("gibt_es_nicht") == 0
    gefragt = []

    class App:
        def get_models(self):
            return [EventRecord]

    def get_app_config(label):
        gefragt.append(label)
        return App()

    EventRecord.objects.create(at=timezone.now(), source="core", kind="core.x")
    monkeypatch.setattr(demo.apps, "get_app_config", get_app_config)
    assert demo.clear_module("kundenportal.ki") == 1
    assert gefragt == ["kundenportal_ki"] and not EventRecord.objects.exists()


def test_nichts_nach_aussen_auf_einer_demo(db, settings, monkeypatch):
    monkeypatch.setattr(client, "_transport", httpx.MockTransport(lambda r: httpx.Response(200, text="ok")))
    settings.DEMO, settings.DEMO_OUTBOUND = True, False
    with pytest.raises(DemoBlocked):
        request("POST", "https://hooks.example.com/x", purpose="core.webhooks")
    with pytest.raises(DemoBlocked):
        client.stream("GET", "https://example.com/datei", purpose="test")
    assert OutboundCall.objects.filter(error="demo").count() == 2
    settings.DEMO_OUTBOUND = True
    assert request("GET", "https://example.com/", purpose="test").text == "ok"
    settings.DEMO = False
    assert request("GET", "https://example.com/", purpose="test").text == "ok"


def _mail_settings(env: dict) -> str:
    root = Path(__file__).resolve().parents[3]
    code = ("import django, os; os.environ['DJANGO_SETTINGS_MODULE']='core.backend.config.settings'; "
            "from django.conf import settings; m = settings.MAILERS['default']; "
            # Vor jedem Versand steht der Uebungsmodus (Core 1.3.8) - dahinter der eigentliche.
            "assert m['BACKEND'] == 'core.backend.platform.practice.PracticeMailBackend'; "
            "print(m['OPTIONS']['backend'], settings.MAIL_CONFIGURED)")
    clean = {k: v for k, v in os.environ.items() if not k.startswith("MODULSTACK_DEMO")}
    out = subprocess.run([sys.executable, "-c", code], cwd=root, env={**clean, "MODULSTACK_SMTP_HOST": "smtp.example.com",
                                                                     **env}, capture_output=True, text=True, check=True)
    return out.stdout.strip()


def test_keine_mails_auf_einer_demo():
    assert _mail_settings({}) == "django.core.mail.backends.smtp.EmailBackend True"
    assert _mail_settings({"MODULSTACK_DEMO": "1"}) == "django.core.mail.backends.console.EmailBackend False"
    assert _mail_settings({"MODULSTACK_DEMO": "1", "MODULSTACK_DEMO_MAIL": "1"}) == \
        "django.core.mail.backends.smtp.EmailBackend True"
    # Ohne Demo heisst MODULSTACK_DEMO_MAIL nichts.
    assert _mail_settings({"MODULSTACK_DEMO_MAIL": "1"}) == "django.core.mail.backends.smtp.EmailBackend True"
