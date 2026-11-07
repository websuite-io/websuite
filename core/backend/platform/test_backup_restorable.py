"""Konto-Import ohne Adminrecht: keine nur lesbaren Tabellen, kein fremder Urheber (Rechte normaler Benutzer)."""

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform.backup import restorable


@pytest.fixture
def konten(db):
    User = get_user_model()
    return (User.objects.create_user("chefin", password="geheim123", is_staff=True),
            User.objects.create_user("anna", password="geheim123"))


def test_nur_lesbare_tabellen_fallen_weg(konten):
    _chefin, anna = konten
    data = {"team_members": [{"id": 1, "username": "x"}, {"id": 2}], "user_settings": []}
    kept, dropped = restorable(anna, data)
    assert "team_members" not in kept and dropped == 2
    assert kept["user_settings"] == []


def test_urheber_ist_das_importierende_konto(konten):
    chefin, anna = konten
    kept, _ = restorable(anna, {"module_settings": [{"module": "crm", "user_id": chefin.pk}, {"module": "x"}]})
    assert [row["user_id"] for row in kept["module_settings"]] == [anna.pk, anna.pk]


def test_ein_admin_stellt_die_datei_her_wie_sie_ist(konten):
    chefin, anna = konten
    data = {"team_members": [{"id": 1}], "module_settings": [{"user_id": anna.pk}]}
    assert restorable(chefin, data) == (data, 0)


def test_nur_lesbare_spalten_fallen_weg(konten, monkeypatch):
    """Was `/api/db` nur lesen lässt, setzt ein Konto ohne Adminrecht auch nicht über eine Sicherung -
    ausser den Spalten, die der Beitrag des Moduls selbst prüft (`restore_checked`)."""
    from core.backend import registry
    from core.backend.database.tables import Table
    from core.backend.platform.models import ModuleSettings

    chefin, anna = konten
    table = Table(ModuleSettings, ("id", "user_id", "created_at", "number", "external_id", "name"),
                  readonly=("id", "user_id", "created_at", "number", "external_id"), restore_checked=("number",))
    monkeypatch.setitem(registry.TABLES, "probe_rows", table)
    row = {"id": "a", "user_id": chefin.pk, "created_at": "2026-01-01", "number": 4, "external_id": "Sales/1",
           "name": "x"}
    kept, _ = restorable(anna, {"probe_rows": [row]})
    assert kept["probe_rows"] == [{"id": "a", "user_id": anna.pk, "created_at": "2026-01-01", "number": 4,
                                   "name": "x"}]
    assert restorable(chefin, {"probe_rows": [row]}) == ({"probe_rows": [row]}, 0)
