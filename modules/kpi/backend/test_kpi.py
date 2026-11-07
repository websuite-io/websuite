"""Das Modul KPI: rechnen, speichern, Rechte - Personen nur mit `kpi.people`."""

import json

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils import timezone

from core.backend.platform.models import EventRecord
from core.backend.registry.access import write_access

from .models import Insight

TRICHTER = {"type": "funnel", "days": 30, "steps": [{"kind": "crm.organization.created"}, {"kind": "crm.organization.status_changed"}]}


@pytest.fixture(autouse=True)
def daten(settings, tmp_path, db):
    settings.DATA_DIR = tmp_path
    anna = get_user_model().objects.create_user("anna", password="geheim123")
    for org in ("1", "2"):
        EventRecord.objects.create(at=timezone.now(), source="crm", kind="crm.organization.created",
                                   subject_type="crm.organization", subject_id=org, actor=anna)
    EventRecord.objects.create(at=timezone.now(), source="crm", kind="crm.organization.status_changed",
                               subject_type="crm.organization", subject_id="1", properties={"status_to": "kunde"})


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


@pytest.fixture
def admin(client):
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    assert client.login(username="chefin", password="geheim123")
    return client


def test_rechnen_und_speichern(admin):
    kinds = admin.get("/api/kpi/kinds").json()
    assert kinds["people"] is True and "crm.organization.created" in {k["kind"] for k in kinds["kinds"]}
    assert [s["count"] for s in post(admin, "/api/kpi/query", TRICHTER).json()["steps"]] == [2, 1]
    saved = post(admin, "/api/kpi/insights", {"name": "Von der Anfrage zum Kunden", "spec": TRICHTER}).json()
    opened = admin.get(f"/api/kpi/insights/{saved['id']}").json()
    assert opened["name"] == "Von der Anfrage zum Kunden" and opened["result"]["steps"][1]["count"] == 1
    assert [i["name"] for i in admin.get("/api/kpi/insights").json()["insights"]] == ["Von der Anfrage zum Kunden"]


def test_kaputte_beschreibung_wird_nicht_gespeichert(admin):
    response = post(admin, "/api/kpi/insights", {"name": "x", "spec": {"type": "funnel", "steps": []}})
    assert response.status_code == 400 and not Insight.objects.exists()


def test_ohne_freigabe_kein_zugang(client):
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/kpi/kinds").status_code == 403


def test_mit_freigabe_aber_ohne_personen(client, settings):
    team = Group.objects.create(name="vertrieb")
    get_user_model().objects.get(username="anna").groups.add(team)
    write_access(settings.DATA_DIR, {"kpi": ("vertrieb",)})
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/kpi/kinds").json()["people"] is False
    assert post(client, "/api/kpi/query", TRICHTER).status_code == 200
    nach_person = {"type": "timeseries", "kinds": ["crm.organization.created"], "group_by": "actor"}
    assert post(client, "/api/kpi/query", nach_person).status_code == 400


def test_jede_vorlage_rechnet():
    """Eine Vorlage, die der Baukasten nicht versteht, faellt hier auf - nicht beim Kunden."""
    from core.backend.platform import event_query

    from .templates import TEMPLATES

    for template in TEMPLATES:
        event_query.run(template["spec"])


def test_vorlagen_nur_fuer_eingeschaltete_module(monkeypatch):
    from . import templates

    monkeypatch.setattr(templates, "is_enabled", lambda module: module == "tickets")
    assert {t["module"] for t in templates.available()} == {"tickets", "core"}


def test_vertriebstrichter_zaehlt_organisationen():
    """Seit CRM 0.7 (Stufe 2) fuehrt die Organisation den Status - der Trichter zaehlt sie (seit CRM 0.9 gibt es
    keine Leads mehr)."""
    from core.backend.platform import event_query

    from .templates import TEMPLATES

    EventRecord.objects.all().delete()  # ohne die Ereignisse aus `daten`

    for org in ("o1", "o2", "o3"):
        EventRecord.objects.create(at=timezone.now(), source="crm", kind="crm.organization.created",
                                   subject_type="crm.organization", subject_id=org)
    for org, status in (("o1", "quali_call"), ("o2", "quali_call"), ("o1", "mehrwert_call"), ("o1", "closing_call"),
                        ("o1", "kunde")):
        EventRecord.objects.create(at=timezone.now(), source="crm", kind="crm.organization.status_changed",
                                   subject_type="crm.organization", subject_id=org, properties={"status_to": status})
    spec = next(t for t in TEMPLATES if t["id"] == "vertriebstrichter")["spec"]
    assert {step["kind"] for step in spec["steps"]} == {"crm.organization.created", "crm.organization.status_changed"}
    assert [s["count"] for s in event_query.run(spec)["steps"]] == [3, 2, 1, 1, 1]


def test_ereignisse_nur_aus_modulen_die_das_konto_sieht(client, settings):
    """KPI frei, Tickets nicht: die Ereignisse der Tickets (mit ihrem Text) bleiben verborgen (Ticket 1.0)."""
    anna = get_user_model().objects.get(username="anna")
    anna.groups.add(Group.objects.create(name="controlling"))
    write_access(settings.DATA_DIR, {"kpi": ("controlling",), "tickets": ("support",)})
    EventRecord.objects.create(at=timezone.now(), source="tickets", kind="tickets.ticket.commented",
                               subject_type="tickets.ticket", subject_id="7", properties={"comment": "intern"})
    assert client.login(username="anna", password="geheim123")
    zeilen = post(client, "/api/kpi/query", {"type": "rows", "days": 30,
                                             "kinds": ["tickets.ticket.commented", "crm.organization.created"]}).json()
    assert "intern" not in json.dumps(zeilen) and zeilen["rows"]
    arten = {k["kind"] for k in client.get("/api/kpi/kinds").json()["kinds"]}
    assert "tickets.ticket.commented" not in arten and "crm.organization.created" in arten



def test_vorlagen_ueber_die_api(admin, settings):
    """`/api/kpi/templates`: je Vorlage Kennung, Modul, Textschluessel und eine Beschreibung, die rechnet;
    ein ausgeschaltetes Modul (oder seine Erweiterung) bringt keine Vorlage mehr."""
    from core.backend.platform import event_query
    from core.backend.registry.state import ModuleState, write_state

    vorlagen = admin.get("/api/kpi/templates").json()["templates"]
    assert "aufgaben_fehler" in {v["id"] for v in vorlagen}
    for vorlage in vorlagen:
        assert set(vorlage) == {"id", "module", "name_key", "spec"} and vorlage["name_key"].startswith("kpi.template.")
        event_query.run(vorlage["spec"])
    module = {v["module"] for v in vorlagen}
    write_state(settings.DATA_DIR, ModuleState(tuple(sorted({m.split(".")[0] for m in module} - {"core"} | {"kpi"})),
                                               frozenset({"tickets"}), frozenset()))
    danach = admin.get("/api/kpi/templates").json()["templates"]
    assert danach and not {v["module"] for v in danach if v["module"].split(".")[0] == "tickets"}
    assert {v["id"] for v in danach} == {v["id"] for v in vorlagen if not v["module"].startswith("tickets")}


def test_vorlagen_nur_mit_freigabe_und_nur_sichtbarer_module(client, settings):
    """Ohne Freigabe fuer KPI keine Vorlagen; mit Freigabe nur die Vorlagen der Module, die das Konto sieht -
    Ereignisse der anderen liest es nicht, deren Vorlage bliebe leer."""
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/kpi/templates").status_code == 403
    get_user_model().objects.get(username="anna").groups.add(Group.objects.create(name="controlling"))
    write_access(settings.DATA_DIR, {"kpi": ("controlling",), "tickets": ("support",)})
    module = {v["module"] for v in client.get("/api/kpi/templates").json()["templates"]}
    assert "core" in module and not {m for m in module if m.split(".")[0] == "tickets"}
