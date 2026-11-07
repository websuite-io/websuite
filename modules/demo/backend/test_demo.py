"""
Demo (Core 1.3.7): ohne `MODULSTACK_DEMO` geht nichts verloren, mit legt jedes Modul seine Daten an,
Zuruecksetzen ergibt denselben Bestand, nur frisch angemeldete Admins mit Sitzung - und aus heisst aus.

Die Daten der anderen Module zaehlt der Test ueber `apps.get_model`/`inventory` - importiert wird
aus ihnen nichts.
"""

import json
import time
from datetime import datetime

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.platform import demo as core_demo
from core.backend.platform import schedules
from core.backend.platform.access import session_only_paths
from core.backend.registry.state import ModuleState, write_state

from . import service
from .models import DemoState

MODULES = ("crm", "leistungen", "projekte", "tickets", "kampagnen", "kpi", "automationen", "scripts", "kundenportal")


def anmelden(client, user, fresh=True):
    client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
    session = client.session
    session[SESSION_KEY] = time.time() if fresh else 0
    session.save()


@pytest.fixture
def chef(db):
    return get_user_model().objects.create_user("betreiber", password="Betreiber-Passwort-1", is_staff=True)


def post(client, path, body=None):
    return client.post(path, data=json.dumps(body or {}), content_type="application/json")


def put(client, path, body):
    return client.put(path, data=json.dumps(body), content_type="application/json")


def bestand():
    Organization = apps.get_model("crm", "Organization")
    return ({module: core_demo.inventory(module) for module in MODULES},
            sorted(Organization.objects.values_list("name", "status")))


# --- Produktiv: nichts ------------------------------------------------------------------------------


def test_ohne_demo_instanz_wird_nichts_geloescht(client, chef, settings):
    """Der Kern der Sache: auf einer produktiven Instanz loescht kein Weg etwas."""
    settings.DEMO = False
    Organization = apps.get_model("crm", "Organization")
    echt = Organization.objects.create(name="Echter Kunde GmbH")
    anmelden(client, chef)
    for path in ("/api/demo/generate", "/api/demo/reset", "/api/demo/passwords"):
        response = post(client, path)
        assert response.status_code == 403, (path, response.content)
    assert put(client, "/api/demo/settings", {"nightly": True}).status_code == 403
    assert client.get("/api/demo/state").json() == {"demo": False}
    assert client.get("/api/demo/info").json() == {"demo": False}
    assert client.get("/api/demo/login").json() == {"accounts": []}
    # Der Zeitplan tut nichts - auch zur Stunde des Zuruecksetzens, auch mit altem Zustand.
    DemoState.objects.update_or_create(pk=1, defaults={"generated_at": timezone.now(), "reset_hour": timezone.localtime().hour})
    assert service.nightly() == ""
    with pytest.raises(core_demo.DemoRefused):
        service.generate(reset=True)
    assert Organization.objects.filter(pk=echt.pk).exists()
    assert not get_user_model().objects.filter(username__in=(service.ADMIN, service.TEAM)).exists()


# --- Rechte ------------------------------------------------------------------------------------------


def test_nur_admins_mit_frischer_sitzung(client, chef, settings, db):
    settings.DEMO = True
    team = get_user_model().objects.create_user("kollegin")
    assert client.get("/api/demo/state").status_code == 401
    assert post(client, "/api/demo/reset").status_code in (401, 403)
    anmelden(client, team)
    assert client.get("/api/demo/state").status_code == 403
    assert post(client, "/api/demo/reset").status_code == 403
    # Den Hinweis in der Kopfzeile sieht jedes Konto.
    assert client.get("/api/demo/info").json()["demo"] is True
    anmelden(client, chef, fresh=False)
    response = post(client, "/api/demo/reset")
    assert response.status_code == 403 and "reauth" in response.content.decode()
    assert put(client, "/api/demo/settings", {"nightly": False}).status_code == 403
    # Nie mit einem Schluessel.
    assert "/api/demo" in session_only_paths()


def test_einstellungen_werden_geprueft(client, chef, settings):
    settings.DEMO = True
    anmelden(client, chef)
    assert put(client, "/api/demo/settings", {"reset_hour": 24}).status_code == 400
    assert put(client, "/api/demo/settings", {"login_hint": "ja"}).status_code == 400
    state = put(client, "/api/demo/settings", {"reset_hour": 4, "nightly": False, "login_hint": True}).json()
    assert (state["reset_hour"], state["nightly"], state["login_hint"]) == (4, False, True)


# --- Anlegen und Zuruecksetzen ---------------------------------------------------------------------------


def test_anlegen_zuruecksetzen_derselbe_bestand(client, chef, settings, monkeypatch):
    settings.DEMO = True
    monkeypatch.delenv("MODULSTACK_DEMO_PASSWORD", raising=False)
    anmelden(client, chef)
    state = post(client, "/api/demo/generate").json()
    assert all(run["ok"] for run in state["last_run"]), state["last_run"]
    assert {run["module"] for run in state["last_run"]} >= set(MODULES) | {"dashboard"}
    # Die Ergebnisse stehen in der Sprache dessen, der fragt - gespeichert ist der Satz mit Platzhaltern.
    crm_de = next(r for r in state["last_run"] if r["module"] == "crm")["result"]
    assert crm_de == "30 Organisationen, davon 9 Kunden"
    englisch = client.get("/api/demo/state", HTTP_ACCEPT_LANGUAGE="en").json()["last_run"]
    assert next(r for r in englisch if r["module"] == "crm")["result"] == "30 organizations, 9 of them customers"
    assert next(r for r in englisch if r["module"] == "scripts")["result"] == "4 scripts"
    erst = bestand()
    zahlen, _ = erst
    assert zahlen["crm"]["organization"] >= 30 and zahlen["tickets"]["ticket"] > 10
    assert all(sum(zahlen[m].values()) for m in MODULES), zahlen
    Rule = apps.get_model("automationen", "Rule")
    assert Rule.objects.exists() and not Rule.objects.filter(enabled=True).exists()
    Company = apps.get_model("core", "Company")
    assert Company.objects.count() == 2
    # Zweimal anlegen gibt es nicht - dafuer ist Zuruecksetzen da.
    assert post(client, "/api/demo/generate").status_code == 409

    # Zugangsdaten sieht der Admin; ein Besucher legt ein Konto an und aendert Daten.
    accounts = {a["username"]: a["password"] for a in state["accounts"]}
    assert {service.ADMIN, service.TEAM, "kunde-demo", "kunde-nord"} <= set(accounts)
    admin = get_user_model().objects.get(username=service.ADMIN)
    assert admin.check_password(accounts[service.ADMIN]) and admin.is_staff
    team = get_user_model().objects.get(username=service.TEAM)
    assert not team.is_staff and team.check_password(accounts[service.TEAM])
    portal = get_user_model().objects.get(username="kunde-nord")
    assert portal.check_password(accounts["kunde-nord"])
    get_user_model().objects.create_user("besucher", is_staff=True)
    admin.set_password("vom-Besucher-geaendert-1")
    admin.save()
    apps.get_model("crm", "Organization").objects.filter(name__startswith="Bäckerei").update(name="Kaputt")

    assert post(client, "/api/demo/reset").status_code == 200
    assert bestand() == erst
    assert not get_user_model().objects.filter(username="besucher").exists()
    assert get_user_model().objects.filter(pk=chef.pk).exists()
    assert get_user_model().objects.get(username=service.ADMIN).check_password(accounts[service.ADMIN])


def test_zugaenge_auf_der_anmeldeseite_nur_mit_schalter(client, chef, settings):
    settings.DEMO = True
    service.generate(reset=False)
    assert client.get("/api/demo/login").json() == {"accounts": []}
    DemoState.objects.filter(pk=1).update(login_hint=True)
    names = [a["username"] for a in client.get("/api/demo/login").json()["accounts"]]
    # Nie der Demo-Admin auf der Anmeldeseite - Team und Portal ja.
    assert service.ADMIN not in names and service.TEAM in names and "kunde-demo" in names
    assert all(a["role"] != "admin" for a in client.get("/api/demo/login").json()["accounts"])
    settings.DEMO = False
    assert client.get("/api/demo/login").json() == {"accounts": []}


def test_passwort_aus_der_umgebung(settings, db, monkeypatch):
    settings.DEMO = True
    monkeypatch.setenv("MODULSTACK_DEMO_PASSWORD", "Vorfuehren-2026!")
    admin, team = service.accounts(DemoState.load())
    assert admin.check_password("Vorfuehren-2026!") and team.check_password("Vorfuehren-2026!")
    assert DemoState.load().admin_password == ""


def test_nachts_einmal_zur_stunde(settings, db, monkeypatch):
    settings.DEMO = True
    calls = []
    monkeypatch.setattr(service, "generate", lambda reset: calls.append(reset) or [])
    now = timezone.localtime()
    DemoState.objects.update_or_create(pk=1, defaults={"generated_at": now, "reset_hour": now.hour})
    assert service.nightly().startswith("zurückgesetzt")
    assert service.nightly() == ""
    DemoState.objects.filter(pk=1).update(last_nightly=None, nightly=False)
    assert service.nightly() == ""
    DemoState.objects.filter(pk=1).update(nightly=True, reset_hour=(now.hour + 1) % 24)
    assert service.nightly() == ""
    assert calls == [True]


# --- Aus heisst aus ----------------------------------------------------------------------------------------


def test_abgeschaltet_ist_alles_zu(client, chef, settings, tmp_path):
    settings.DEMO = True
    settings.DATA_DIR = tmp_path
    write_state(tmp_path, ModuleState(("demo",), frozenset({"demo"})))
    anmelden(client, chef)
    for path in ("/api/demo/state", "/api/demo/info", "/api/demo/login"):
        assert client.get(path).status_code == 404, path
    assert post(client, "/api/demo/reset").status_code == 404
    entry = schedules.find("demo.nightly")
    assert entry is not None and entry.module == "demo"
    assert not schedules.due(entry, datetime.now())


# --- Sperre und Zuruecksetzen: eine oeffentliche Demo laesst sich nicht uebernehmen -------------------


def test_demo_konten_sind_gesperrt_der_betreiber_nicht(client, chef, settings, monkeypatch):
    settings.DEMO = True
    monkeypatch.delenv("MODULSTACK_DEMO_PASSWORD", raising=False)
    service.generate(reset=False)
    for name in (service.ADMIN, service.TEAM, "kunde-demo", "kunde-nord"):
        assert core_demo.demo_locked(get_user_model().objects.get(username=name)), name
    assert not core_demo.demo_locked(get_user_model().objects.get(pk=chef.pk))
    admin = get_user_model().objects.get(username=service.ADMIN)
    anmelden(client, admin)
    for path in ("/api/demo/reset", "/api/demo/passwords", "/api/modules/install", "/api/api-keys"):
        assert post(client, path).status_code == 403, path
    assert put(client, "/api/demo/settings", {"login_hint": True}).status_code == 403
    assert client.get("/api/demo/state").status_code == 200  # anschauen darf er


def test_zuruecksetzen_raeumt_die_plattform_auf(client, chef, settings, monkeypatch, tmp_path):
    from django.contrib.auth.models import Group
    from django.contrib.sessions.models import Session

    from core.backend.platform.access import digest, new_secret
    from core.backend.platform.models import (ApiKey, Company, CustomField, CustomTable, LinkedApp, UserSettings,
                                              Webhook)

    settings.DEMO = True
    settings.DATA_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / "media"
    monkeypatch.delenv("MODULSTACK_DEMO_PASSWORD", raising=False)
    service.generate(reset=False)
    User = get_user_model()
    team = User.objects.get(username=service.TEAM)
    betreiber = User.objects.create_superuser("betreiberin", "b@example.com", "Betreiber-Passwort-2")
    gruppe = Group.objects.create(name="Vertrieb")
    betreiber.groups.add(gruppe)
    team.groups.add(gruppe)

    # Was ein Besucher hinterlassen koennte.
    secret = new_secret()
    ApiKey.objects.create(user=team, name="x", kind=ApiKey.KEY, prefix=secret[:10], key_hash=digest(secret))
    anmelden(Client(), team)
    Webhook.objects.create(label="x", url="https://x.example/hook", events=[], secret="s")
    LinkedApp.objects.create(owner=team, label="x", url="https://x.example")
    UserSettings.objects.update_or_create(user=team, defaults={"theme": {"css": "body{display:none}"}})
    CustomField.objects.create(table="crm_organizations", name="x_besuch", label_de="X", kind="text")
    Company.objects.update(portal_host="evil.example", mail_from="x@evil.example", portal_code_login=False,
                           logo="x.png")
    media = tmp_path / "media" / "tickets"
    media.mkdir(parents=True)
    (media / "upload.bin").write_bytes(b"x")
    avatars = tmp_path / "avatars"
    avatars.mkdir()
    (avatars / f"{team.pk}.png").write_bytes(b"x")
    (avatars / f"{betreiber.pk}.png").write_bytes(b"x")
    draussen = tmp_path / "draussen.txt"
    draussen.write_text("bleibt")

    service.generate(reset=True)

    team = User.objects.get(username=service.TEAM)
    assert not ApiKey.objects.filter(user__username=service.TEAM).exists()
    assert not any(str(s.get_decoded().get("_auth_user_id")) == str(team.pk) for s in Session.objects.all())
    assert not Webhook.objects.exists() and not LinkedApp.objects.exists()
    assert not UserSettings.objects.filter(user=team, theme__has_key="css").exists()
    assert not CustomField.objects.exists() and not CustomTable.objects.exists()
    for company in Company.objects.all():
        assert (company.portal_host, company.mail_from, company.portal_code_login, company.logo) == ("", "", True, "")
    # Die Gruppe des Besuchers ist weg; was die Demo-Daten selbst anlegen (Skript: „Vertrieb (Demo)“), kommt neu.
    assert not team.groups.filter(name="Vertrieb").exists()
    # Der Betreiber bleibt, mit seinen Gruppen und seinem Bild; nichts ausserhalb der Ordner geht.
    assert User.objects.get(pk=betreiber.pk).groups.filter(name="Vertrieb").exists()
    assert (avatars / f"{betreiber.pk}.png").exists() and not (avatars / f"{team.pk}.png").exists()
    assert not (media / "upload.bin").exists() and draussen.read_text() == "bleibt"
    assert User.objects.filter(pk=chef.pk).exists()


def test_nachts_kommt_der_stand_der_module_zurueck(chef, settings, tmp_path, monkeypatch):
    from core.backend.registry.state import read_state

    settings.DEMO = True
    settings.DATA_DIR = tmp_path
    write_state(tmp_path, ModuleState(("crm", "demo"), frozenset()))
    service.remember_modules()
    write_state(tmp_path, ModuleState(("crm", "demo"), frozenset({"crm"})))
    monkeypatch.setattr(service, "generate", lambda reset: [])
    now = timezone.localtime()
    DemoState.objects.filter(pk=1).update(generated_at=now, reset_hour=now.hour, last_nightly=None)
    service.nightly()
    assert read_state(tmp_path).disabled == frozenset()
