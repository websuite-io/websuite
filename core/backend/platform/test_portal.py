"""Portal-Konten: alles zu, ausser Anmeldung und den Routern fürs Portal des eigenen Moduls."""

import json

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform import portal_gate
from core.backend.platform.access import digest
from core.backend.platform.models import ApiKey, PortalAccount
from core.backend.platform.portal import PortalAccountError, create_portal_user, require_subject
from core.backend.registry import RegisteredRouter

PASSWORD = "ein-langes-Passwort-17"


@pytest.fixture
def kunde(db):
    return create_portal_user(username="kunde", email="k@example.org", password=PASSWORD, module="kundenportal", subject="org-1")


@pytest.fixture
def angemeldet(client, kunde):
    response = client.post("/api/auth/login", data=json.dumps({"username": "kunde", "password": PASSWORD}),
                           content_type="application/json")
    assert response.status_code == 200, response.content
    return client


def test_wer_bin_ich_nennt_das_portal(angemeldet):
    me = angemeldet.get("/api/auth/me").json()
    assert me["portal"] == {"module": "kundenportal"}
    assert me["is_staff"] is False


@pytest.mark.parametrize("path", [
    "/api/db/crm_leads", "/api/db/crm_organizations", "/api/db/tickets_tickets", "/api/db/team_members",
    "/api/db/user_settings", "/api/settings", "/api/modules", "/api/keys", "/api/account/export/estimate",
    "/api/connections", "/api/bugreports/mine", "/api/info", "/api/crm/nocodb",
    "/admin/", "/docs/", "/mcp", "/oauth/authorize",
])
def test_alles_andere_ist_zu(angemeldet, path):
    response = angemeldet.get(path)
    assert response.status_code == 403, (path, response.status_code)


def test_schreiben_ist_auch_zu(angemeldet):
    response = angemeldet.post("/api/db/tickets_tickets", data=json.dumps({"title": "x"}), content_type="application/json")
    assert response.status_code == 403


def test_passwort_und_abmelden_gehen(angemeldet):
    response = angemeldet.post("/api/auth/password", data=json.dumps(
        {"current_password": PASSWORD, "new_password": "ein-anderes-Passwort-42"}), content_type="application/json")
    assert response.status_code == 200, response.content
    assert angemeldet.post("/api/auth/logout").status_code == 200


def test_noch_einmal_anmelden_geht(angemeldet):
    """Vor Heiklem im Portal (Kunden-Portal 0.5: Zugänge anlegen) - ohne `/api/auth/reauth` ginge es nie."""
    response = angemeldet.post("/api/auth/reauth", data=json.dumps({"password": PASSWORD}), content_type="application/json")
    assert response.status_code == 200, response.content
    falsch = angemeldet.post("/api/auth/reauth", data=json.dumps({"password": "falsch"}), content_type="application/json")
    assert falsch.status_code == 403 and falsch.json().get("portal") is None


def test_nur_router_des_eigenen_moduls_mit_portal(monkeypatch):
    routers = [
        RegisteredRouter("/portal", object(), "kundenportal", portal=True),
        RegisteredRouter("/kundenportal", object(), "kundenportal"),
        RegisteredRouter("/fremd", object(), "anderes", portal=True),
        # Eine Erweiterung des Portals darf Router fuers Portal freigeben, eine fremde nicht.
        RegisteredRouter("/portal/projects", object(), "kundenportal.projekte", portal=True),
        RegisteredRouter("/x", object(), "kundenportalx.y", portal=True),
    ]
    monkeypatch.setattr(portal_gate, "ROUTERS", routers)
    allowed = lambda path: portal_gate.allowed_for_portal(path, "GET", "kundenportal")  # noqa: E731
    assert allowed("/api/portal/tickets")
    assert allowed("/api/portal")
    assert not allowed("/api/portalx")
    assert not allowed("/api/kundenportal/accounts")
    assert not allowed("/api/fremd/x")
    assert allowed("/api/portal/projects/7")
    assert not allowed("/api/x/1")
    assert not portal_gate.allowed_for_portal("/api/brand/theme", "PUT", "kundenportal")


def test_schluessel_gelten_nicht(client, kunde):
    ApiKey.objects.create(user=kunde, name="x", prefix="ms_test", key_hash=digest("ms_geheim"))
    response = client.get("/api/auth/me", HTTP_AUTHORIZATION="Bearer ms_geheim")
    assert response.status_code == 401


def test_kunden_gehoeren_nicht_zum_team(client, kunde):
    User = get_user_model()
    User.objects.create_user("anna", password=PASSWORD)
    assert client.login(username="anna", password=PASSWORD)
    names = [row["username"] for row in client.get("/api/db/team_members").json()]
    assert names == ["anna"]


def test_ein_portal_konto_ist_nie_admin(kunde):
    get_user_model().objects.filter(pk=kunde.pk).update(is_staff=True, is_superuser=True)
    PortalAccount.objects.get(user=kunde).save()
    kunde.refresh_from_db()
    assert (kunde.is_staff, kunde.is_superuser) == (False, False)


def test_anlegen_prueft_namen_und_passwort(kunde):
    with pytest.raises(PortalAccountError, match="gibt es schon"):
        create_portal_user(username="KUNDE", email="", password=PASSWORD, module="kundenportal", subject="o")
    with pytest.raises(PortalAccountError):
        create_portal_user(username="neu", email="", password="123", module="kundenportal", subject="o")


def test_require_subject(rf, kunde):
    from ninja.errors import HttpError

    request = rf.get("/")
    request.user = kunde
    assert require_subject(request, "kundenportal") == "org-1"
    with pytest.raises(HttpError):
        require_subject(request, "anderes")
