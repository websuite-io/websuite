"""Leistungen im Portal: nur die eigene Organisation, nur Freigegebenes, nach Projekten - und aus heisst aus."""

import json
from decimal import Decimal

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.platform.portal import create_portal_user, issue_login_link


@pytest.fixture
def welt(db):
    team = get_user_model().objects.create_user("team", password="geheim-123-x", is_staff=True)
    Organization = apps.get_model("crm", "Organization")
    acme, fremd = Organization.objects.create(user=team, name="Acme"), Organization.objects.create(user=team, name="Fremd")
    Service = apps.get_model("leistungen", "Service")
    Service.objects.create(user=team, organization=acme, title="Wartung", price_net=Decimal("49"), billing="monthly")
    Service.objects.create(user=team, organization=acme, title="Intern", portal_visible=False)
    Service.objects.create(user=team, organization=acme, title="Geplant", status="planned")
    Service.objects.create(user=team, organization=fremd, title="Fremde Leistung")
    kai = create_portal_user(username="kai", email="", password=None, module="kundenportal", subject=str(acme.id))
    return {"kai": kai, "acme": acme, "fremd": fremd, "team": team}


def anmelden(client, user):
    client.post("/api/auth/link", data=json.dumps({"secret": issue_login_link(user)}), content_type="application/json")


def test_nur_freigegebenes_der_eigenen_organisation(client, welt):
    anmelden(client, welt["kai"])
    response = client.get("/api/portal/services")
    assert response.status_code == 200, response.content
    assert [s["title"] for s in response.json()["services"]] == ["Wartung"]
    assert response.json()["projects"] == []
    assert "notes" not in response.json()["services"][0] and "external_ref" not in response.json()["services"][0]


def test_nach_projekten_nur_freigegebene_der_eigenen_organisation(client, welt):
    Project = apps.get_model("projekte", "Project")
    Service = apps.get_model("leistungen", "Service")
    team, acme = welt["team"], welt["acme"]
    webseite = Project.objects.create(user=team, name="Webseite", organization=acme, portal_visible=True, status="active")
    kasse = Project.objects.create(user=team, name="Kasse", organization=acme, portal_visible=True)
    intern = Project.objects.create(user=team, name="Intern", organization=acme)
    fremd = Project.objects.create(user=team, name="Fremd", organization=welt["fremd"], portal_visible=True)
    Service.objects.filter(title="Wartung").update(project_id=webseite.id)
    Service.objects.create(user=team, organization=acme, title="Im internen Projekt", project_id=intern.id)
    Service.objects.create(user=team, organization=acme, title="Im fremden Projekt", project_id=fremd.id)
    anmelden(client, welt["kai"])
    data = client.get("/api/portal/services").json()
    # Nur die freigegebenen der eigenen Organisation - auch ohne Leistung (Kasse).
    assert sorted(p["name"] for p in data["projects"]) == ["Kasse", "Webseite"]
    assert set(data["projects"][0]) == {"id", "number", "name", "status", "tasks_total", "tasks_done"}
    projekt = {s["title"]: s["project_id"] for s in data["services"]}
    assert projekt["Wartung"] == str(webseite.id)
    # Ein Projekt, das der Kunde nicht sieht, verrät die Leistung nicht - sie steht ohne Projekt da.
    assert projekt["Im internen Projekt"] is None and projekt["Im fremden Projekt"] is None
    assert str(kasse.id) not in projekt.values()


def test_aus_heisst_aus(client, welt, settings):
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"kundenportal.leistungen"})))
    anmelden(client, welt["kai"])
    assert client.get("/api/portal/services").status_code == 404


def test_das_team_kommt_nicht_hinein(client, welt):
    assert client.login(username="team", password="geheim-123-x")
    assert client.get("/api/portal/services").status_code == 403
