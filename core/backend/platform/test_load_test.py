"""Leistungstest mit grossen Daten (Core 1.3.8) - `load_test.py`, `register_load_check` und was er fand."""

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext

from core.backend import registry
from core.backend.registry import LoadCheck, RegistryError, register_load_check


def test_messpunkt_heisst_wie_sein_modul_und_zeigt_nach_api(monkeypatch):
    monkeypatch.setattr(registry, "LOAD_CHECKS", [])
    with pytest.raises(RegistryError):
        register_load_check("probe", "anders.liste", path="/api/x")
    with pytest.raises(RegistryError):
        register_load_check("probe", "probe.liste", path="https://example.org/")
    register_load_check("probe.ext", "probe.liste", path="/api/x", max_ms=50)
    with pytest.raises(RegistryError):
        register_load_check("probe", "probe.liste", path="/api/y")
    assert registry.LOAD_CHECKS[0].max_ms == 50 and registry.LOAD_CHECKS[0].method == "GET"


def test_nur_in_einer_wegwerf_datenbank(settings):
    from core.backend.platform import load_test
    from core.backend.registry.activation import REPO_ROOT

    settings.DEMO = False
    with pytest.raises(load_test.LoadTestRefused):
        load_test.require_throwaway()
    settings.DEMO = True
    settings.DATA_DIR = REPO_ROOT / "core" / "data"
    with pytest.raises(load_test.LoadTestRefused):
        load_test.require_throwaway()


def test_messen_mit_grenzen_und_ueberschreiben(db, settings, tmp_path, monkeypatch):
    from core.backend.platform import load_test

    settings.DEMO = True
    settings.DATA_DIR = tmp_path
    ctx = load_test.context()
    assert ctx.admin.is_staff and not ctx.team.is_staff and len(ctx.companies) == 2
    monkeypatch.setattr(registry, "LOAD_CHECKS", [])
    monkeypatch.setattr(load_test, "LOAD_CHECKS", registry.LOAD_CHECKS)
    register_load_check("core", "core.info", path="/api/info", max_ms=60_000, max_queries=100)
    register_load_check("core", "core.leer", path=lambda context: None)
    rows = {r.check.name: r for r in load_test.measure(ctx, repeat=1, limits={"core.info": {"max_queries": 0}})}
    assert rows["core.info"].status == 200 and rows["core.info"].queries > 0
    # Die Grenze aus der Datei gilt vor der des Moduls.
    assert rows["core.info"].max_queries == 0 and not rows["core.info"].ok
    assert rows["core.leer"].skipped and "core.search" in rows
    assert "| `core.info` | 200 |" in load_test.table(list(rows.values()))


def test_messpunkt_aus_sicht_eines_anderen_kontos(db, settings, tmp_path, monkeypatch):
    """`user` (Kunden-Portal 0.6): der Punkt fragt als dieses Konto - `None` laesst ihn aus."""
    from core.backend.platform import load_test

    settings.DEMO = True
    settings.DATA_DIR = tmp_path
    ctx = load_test.context()
    monkeypatch.setattr(registry, "LOAD_CHECKS", [])
    monkeypatch.setattr(load_test, "LOAD_CHECKS", registry.LOAD_CHECKS)
    monkeypatch.setattr(load_test, "CORE_CHECKS", [])
    with pytest.raises(RegistryError):
        register_load_check("core", "core.falsch", path="/api/auth/me", user="team")
    register_load_check("core", "core.als_team", path="/api/auth/me", user=lambda context: context.team)
    register_load_check("core", "core.ohne", path="/api/auth/me", user=lambda context: None)
    rows = {r.check.name: r for r in load_test.measure(ctx, repeat=1)}
    assert rows["core.als_team"].status == 200 and rows["core.ohne"].skipped == "ohne Konto"


# --- Was der Test fand: Spalten aus verknuepften Zeilen je Zeile nachgeladen ---------------------------


@pytest.fixture
def meldungen(monkeypatch):
    """Eine Probe-Tabelle mit einer Spalte aus dem Konto (`column_source`) - wie `organization.name`."""
    from core.backend.database.tables import Table
    from core.backend.platform.models import Notification

    table = Table(Notification, ("id", "key", "user_name"), scope="shared", read_only=True,
                  column_source={"user_name": "user.username"})
    monkeypatch.setitem(registry.TABLES, "probe_meldungen", table)
    return table


def _anlegen(n):
    from core.backend.platform.models import Notification

    for i in range(n):
        user = get_user_model().objects.create_user(f"konto{i}-{n}")
        Notification.objects.create(user=user, module="probe", key="x")


def test_export_laedt_verknuepfte_zeilen_in_einer_abfrage(client, db, meldungen):
    from core.backend.platform.list_export import related_paths

    assert related_paths(meldungen) == ["user"]
    admin = get_user_model().objects.create_user("chefin", password="Richtig-2026-x", is_staff=True,
                                                 is_superuser=True)
    client.force_login(admin, backend="django.contrib.auth.backends.ModelBackend")
    client.get("/api/export/probe_meldungen", {"format": "csv"})  # Zwischenspeicher fuellen
    counts = []
    for n in (3, 30):
        _anlegen(n)
        with CaptureQueriesContext(connection) as captured:
            response = client.get("/api/export/probe_meldungen", {"format": "csv"})
        assert response.status_code == 200, response.content
        counts.append(len(captured))
    # Zehnmal so viele Zeilen, gleich viele Abfragen - nicht eine je Zeile.
    assert counts[0] == counts[1]
    assert "konto29-30" in response.content.decode("utf-8-sig")
