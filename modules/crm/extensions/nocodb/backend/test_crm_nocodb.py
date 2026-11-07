"""NocoDB als Erweiterung: Zeitplan, Webhook, Zurueckschreiben, Zugangsdaten nur im Core, aus heisst aus."""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.platform.models import Connection
from modules.crm.public import Organization, set_organization_status

from . import api, nocodb, nocodb_config
from .models import ExternalLink, ExternalRecord, ExternalTable
from .test_nocodb import zeile


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def mitarbeiter(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    return client


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


@pytest.fixture
def org(db):
    """Eine Organisation aus NocoDB mit zwei Personen (Zeilen 42 und 43)."""
    nocodb.import_rows([zeile(42), zeile(43, Name="Ben Muster")])
    return Organization.objects.get(name="Beispiel GmbH")


@pytest.fixture
def nocodb_an(monkeypatch):
    """Zurueckschreiben an; `request` (aus `core.backend.outbound`) schreibt mit, was hinausginge."""
    calls = []
    monkeypatch.setattr(nocodb, "request", lambda method, url, **kw: calls.append((method, url, kw["json"])))
    monkeypatch.setattr(nocodb, "config", lambda: {"url": "https://n.example", "token": "t", "table": "mPeople"})
    nocodb_config.write({**nocodb_config.read(), "write_back": True})
    return calls


def test_abgleich_als_aufgabe_des_kerns(mitarbeiter, monkeypatch, db):
    from core.backend.registry import SCHEDULES
    from . import schedule

    eintrag = SCHEDULES["crm.nocodb_sync"]
    assert eintrag.interval_minutes() == 0  # ohne Einstellung nur von Hand
    nocodb_config.write({**nocodb_config.read(), "interval_minutes": 60})
    assert eintrag.interval_minutes() == 60

    aufrufe = []
    monkeypatch.setattr(nocodb, "config", lambda: {})
    monkeypatch.setattr(schedule, "call_command", lambda *args, **kwargs: aufrufe.append(kwargs))
    schedule.sync()
    assert aufrufe and aufrufe[0]["job"] is True
    assert nocodb_config.read_sync()["by"] == "zeitplan"


def test_webhook_mit_api_schluessel(client, db, monkeypatch):
    from core.backend.platform.models import ApiKey

    gestartet = []
    monkeypatch.setattr(api, "launch", lambda username: gestartet.append(username))
    monkeypatch.setattr(nocodb, "config", lambda: {})
    from core.backend.platform.access import digest, new_secret

    chef = get_user_model().objects.create_user("chef", is_staff=True)
    token = new_secret()
    ApiKey.objects.create(user=chef, name="NocoDB-Webhook", scope=ApiKey.WRITE, kind=ApiKey.KEY,
                          prefix=token[:10], key_hash=digest(token))
    response = client.post("/api/crm/nocodb/webhook", HTTP_AUTHORIZATION=f"Bearer {token}")
    assert response.status_code == 200, response.content
    assert gestartet == ["chef"]


def test_status_geht_nach_nocodb_zurueck(mitarbeiter, org, nocodb_an, django_capture_on_commit_callbacks):
    """Ein Anruf setzt den Status der Organisation - er geht in alle ihre Zeilen, eine je Person."""
    with django_capture_on_commit_callbacks(execute=True):
        antwort = post(mitarbeiter, "/api/crm/anrufe/calls", {
            "organization_id": str(org.id),
            "call_type_id": str(apps.get_model("crm", "CallType").objects.get(name="Closing Call").id),
            "reached": True, "outcomes": ["won"],
        })
    assert antwort.status_code == 200
    assert nocodb_an == [("PATCH", "https://n.example/api/v2/tables/mPeople/records",
                          [{"Id": 42, "Status - Vertrieb": "Kunde"}, {"Id": 43, "Status - Vertrieb": "Kunde"}])]
    # Danach steht die Option in den gespeicherten Zeilen ...
    org.refresh_from_db()
    assert {row["Status - Vertrieb"] for row in org.external_data["rows"]} == {"Kunde"}
    # ... und der naechste Import sieht keinen Konflikt: NocoDB sagt jetzt dasselbe.
    nocodb_an.clear()
    with django_capture_on_commit_callbacks(execute=True):
        bericht = nocodb.import_rows([zeile(42, **{"Status - Vertrieb": "Kunde"}),
                                      zeile(43, Name="Ben Muster", **{"Status - Vertrieb": "Kunde"})])
    assert (bericht.conflicts, bericht.unchanged) == ([], 2)
    assert Organization.objects.get(pk=org.pk).status == "kunde"
    assert nocodb_an == []


def test_der_import_schreibt_nicht_zurueck(org, nocodb_an, django_capture_on_commit_callbacks):
    """Was NocoDB eben geliefert hat, geht nicht wieder hin."""
    with django_capture_on_commit_callbacks(execute=True):
        nocodb.import_rows([zeile(42, UpdatedAt="2099-01-01 00:00:00+00:00", **{"Status - Vertrieb": "Kunde"}),
                            zeile(43, Name="Ben Muster")])
    assert Organization.objects.get(pk=org.pk).status == "kunde"
    assert nocodb_an == []


def test_nur_der_stand_des_eigentuemers_geht_zurueck(org, nocodb_an, django_capture_on_commit_callbacks):
    """Gemeinsame Kartei (CRM 0.8): der Stand eines anderen Unternehmens bleibt hier."""
    from core.backend.platform.models import Company

    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    with django_capture_on_commit_callbacks(execute=True):
        assert set_organization_status(org.pk, "kunde", company=zweite.pk)
    assert nocodb_an == []
    assert nocodb.push_status(org.pk, zweite.pk) == "skipped"
    # Der Eigentuemer schon.
    with django_capture_on_commit_callbacks(execute=True):
        assert set_organization_status(org.pk, "quali_call")
    assert [[row["Status - Vertrieb"] for row in call[2]] for call in nocodb_an] == [["Quali-Call", "Quali-Call"]]


def test_ohne_write_back_bleibt_nocodb_unberuehrt(org, monkeypatch):
    monkeypatch.setattr(nocodb, "request", lambda *a, **k: pytest.fail("darf nicht schreiben"))
    assert nocodb.push_status(org.pk) == "off"


def test_ohne_zeilen_wird_nichts_geschrieben(db, nocodb_an):
    allein = Organization.objects.create(name="Ohne NocoDB")
    assert nocodb.push_status(allein.pk) == "skipped"
    assert nocodb_an == []


def test_verbindung_bleibt_beim_kern(db):
    # Nur, damit klar ist: Zugangsdaten stehen nicht in der CRM-Datei.
    Connection.objects.create(kind="nocodb", label="x", url="https://n.example", secret="geheim")
    assert "geheim" not in json.dumps(nocodb_config.read())


def test_tabellen_bleiben_wo_sie_waren():
    assert [m._meta.db_table for m in (ExternalRecord, ExternalLink, ExternalTable)] == [
        "crm_externalrecord", "crm_externallink", "crm_externaltable"]
    assert {m._meta.app_label for m in (ExternalRecord, ExternalLink, ExternalTable)} == {"crm_nocodb"}


def test_aus_heisst_aus(mitarbeiter, org, monkeypatch, settings, django_capture_on_commit_callbacks):
    """Abgeschaltet: keine Adresse, keine Tabellen, kein Zurueckschreiben, keine Aufgabe in der Liste."""
    from core.backend.registry.state import ModuleState, write_state

    monkeypatch.setattr(nocodb, "request", lambda *a, **k: pytest.fail("darf nicht schreiben"))
    monkeypatch.setattr(nocodb, "config", lambda: {"url": "https://n.example", "token": "t", "table": "mPeople"})
    nocodb_config.write({**nocodb_config.read(), "write_back": True})
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"crm.nocodb"})))
    assert mitarbeiter.get("/api/crm/nocodb").status_code == 404
    assert mitarbeiter.get("/api/db/crm_external_tables").status_code in (403, 404)
    # Ein Statuswechsel schreibt nichts zurueck - der Empfaenger traegt die Kennung `crm.nocodb`.
    with django_capture_on_commit_callbacks(execute=True):
        assert set_organization_status(org.pk, "kunde")
    assert Organization.objects.get(pk=org.pk).status == "kunde"
