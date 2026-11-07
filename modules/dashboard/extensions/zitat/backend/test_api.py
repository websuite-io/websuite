"""Die erste Erweiterung: geladen, erreichbar, fuer sich abschaltbar."""

from datetime import date

import pytest
from django.contrib.auth import get_user_model

from modules.dashboard.extensions.zitat.backend.api import ZITATE, fuer


@pytest.fixture
def angemeldet(client, db):
    get_user_model().objects.create_user("x", password="geheim123")
    client.login(username="x", password="geheim123")
    return client


def test_zitat_des_tages(angemeldet):
    body = angemeldet.get("/api/dashboard/zitat/heute").json()
    assert body["text"] and body["author"] and body["date"] == date.today().isoformat()


def test_jeden_tag_ein_anderes():
    tage = {fuer(date(2026, 10, d))["text"] for d in range(1, len(ZITATE) + 1)}
    assert len(tage) == len(ZITATE)


def test_abgeschaltet_antwortet_die_tuer(angemeldet, settings):
    from core.backend.registry.state import ModuleState, write_state

    write_state(settings.DATA_DIR, ModuleState(("dashboard",), frozenset({"dashboard.zitat"}), frozenset()))
    antwort = angemeldet.get("/api/dashboard/zitat/heute")
    assert antwort.status_code == 404
    assert antwort["X-Modulstack-Module-Disabled"] == "dashboard.zitat"


def test_mit_dem_modul_aus_ist_auch_die_erweiterung_aus(angemeldet, settings):
    from core.backend.registry.state import ModuleState, write_state

    write_state(settings.DATA_DIR, ModuleState(("dashboard",), frozenset({"dashboard"}), frozenset()))
    assert angemeldet.get("/api/dashboard/zitat/heute").status_code == 404


def test_das_modul_bleibt_erreichbar_wenn_nur_die_erweiterung_aus_ist(settings, client, db):
    from core.backend.registry.state import ModuleState, write_state

    get_user_model().objects.create_user("a", password="geheim123", is_staff=True)
    client.login(username="a", password="geheim123")
    write_state(settings.DATA_DIR, ModuleState(("dashboard",), frozenset({"dashboard.zitat"}), frozenset()))
    assert client.get("/api/dashboard/system").status_code == 200
