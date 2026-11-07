"""Die Serverwerte des Dashboards."""

import pytest
from django.contrib.auth import get_user_model


@pytest.fixture
def anmelden(client, db):
    def als(staff: bool):
        get_user_model().objects.create_user("x", password="geheim123", is_staff=staff)
        client.login(username="x", password="geheim123")
        return client

    return als


def test_nur_administratoren_sehen_serverwerte(anmelden):
    assert anmelden(False).get("/api/dashboard/system").status_code == 403


def test_serverwerte(anmelden):
    body = anmelden(True).get("/api/dashboard/system").json()
    assert body["cpu"]["cores"] >= 1
    assert body["disk"]["total"] >= body["disk"]["used"] > 0
    assert body["uptime"] >= 0
    dienste = {s["name"]: s["ok"] for s in body["services"]}
    assert dienste["api"] and dienste["database"]


def test_aus_heisst_aus_die_serverwerte_sind_weg(anmelden, settings):
    """Aus heißt aus (`dashboard.system`): ausgeschaltet antwortet die Tür, nicht der Router."""
    from core.backend.registry.state import ModuleState, write_state

    client = anmelden(True)
    write_state(settings.DATA_DIR, ModuleState(("dashboard",), frozenset({"dashboard.system"}), frozenset()))
    antwort = client.get("/api/dashboard/system")
    assert antwort.status_code == 404
    assert antwort["X-Modulstack-Module-Disabled"] == "dashboard.system"
