"""
Das Leserecht einer Tabelle (`Table.read_right`) gilt auf jedem Weg, der bei `base_queryset` beginnt -
nicht nur am Endpunkt `/api/db` (Runde Suche/base_queryset 30.10.2026). Dazu die Suche ueber alle Module:
sie fragt nur Anbieter, deren Modul (oder Erweiterung) das Konto erreicht - dieselbe Tuer wie `/api/db`.

Als Tabelle dient `BugReport` unter dem Namen `bugs` (der Core kennt kein Modul), gemeinsam
(`scope="shared"`), mit dem Recht `core.export` als Leserecht.
"""

import pytest
from django.contrib.auth import get_user_model

from core.backend import registry
from core.backend.database.db_api import base_queryset
from core.backend.database.tables import Table
from core.backend.platform.exports import grant_export
from core.backend.platform.models import BugReport

COLUMNS = ("id", "user_id", "created_at", "what", "state")


@pytest.fixture
def bugs(db, monkeypatch):
    table = Table(BugReport, COLUMNS, scope="shared", read_only=True, read_right="core.export", search=("what",))
    monkeypatch.setitem(registry.TABLES, "bugs", table)
    BugReport.objects.create(what="Drucker Meier")
    BugReport.objects.create(what="Drucker Schulz")
    return table


@pytest.fixture
def team(client, db):
    user = get_user_model().objects.create_user("team", password="Richtig-2026-x")
    assert client.login(username="team", password="Richtig-2026-x")
    return user


@pytest.fixture
def anbieter(monkeypatch):
    providers = {}
    monkeypatch.setattr(registry, "SEARCH_PROVIDERS", providers)
    return providers


def test_ohne_leserecht_keine_zeilen(bugs, team):
    assert base_queryset(bugs, team).count() == 0
    assert base_queryset(bugs, team, write=True).count() == 0
    chefin = get_user_model().objects.create_user("chefin", password="Richtig-2026-x", is_staff=True)
    assert base_queryset(bugs, chefin).count() == 2


def test_mit_leserecht_alle_zeilen(bugs, team):
    grant_export("team")
    assert base_queryset(bugs, team).count() == 2


def test_suche_sieht_was_api_db_sieht(client, bugs, team, anbieter):
    """Ein Anbieter, der nur `base_queryset` nimmt, findet ohne Leserecht nichts - wie `/api/db` (403)."""

    def finden(user, text, limit):
        found = base_queryset(registry.TABLES["bugs"], user).filter(what__icontains=text)[:limit]
        return [{"title": row.what, "kind": "core.test", "href": f"/bugs/{row.pk}"} for row in found]

    anbieter["core"] = registry.SearchProvider(module="core", search=finden)
    assert client.get("/api/db/bugs").status_code == 403
    assert client.get("/api/search", {"q": "Drucker"}).json() == {"groups": []}

    grant_export("team")
    assert len(client.get("/api/db/bugs").json()) == 2
    hits = client.get("/api/search", {"q": "Drucker"}).json()["groups"][0]["hits"]
    assert sorted(hit["title"] for hit in hits) == ["Drucker Meier", "Drucker Schulz"]


def test_suche_fragt_keine_erweiterung_die_das_konto_nicht_erreicht(client, team, anbieter, monkeypatch):
    """Eine Erweiterung nur fuer andere Gruppen: ihre Suche bleibt still - wie ihr Router an der Tuer."""
    allowed = lambda user, module: module != "crm.geheim"  # noqa: E731
    monkeypatch.setattr("core.backend.registry.state.is_enabled", lambda name: True)
    monkeypatch.setattr("core.backend.registry.access.is_allowed", allowed)
    monkeypatch.setattr("core.backend.platform.module_gate.is_enabled", lambda name: True)
    monkeypatch.setattr("core.backend.platform.module_gate.is_allowed", allowed)

    anbieter["crm.geheim"] = registry.SearchProvider(
        module="crm.geheim", search=lambda u, t, l: [{"title": "Geheim", "href": "/crm"}])
    anbieter["crm.offen"] = registry.SearchProvider(
        module="crm.offen", search=lambda u, t, l: [{"title": "Offen", "href": "/crm"}])
    groups = client.get("/api/search", {"q": "Meier"}).json()["groups"]
    assert [group["module"] for group in groups] == ["crm.offen"]
