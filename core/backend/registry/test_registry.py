"""
Die Registry ist die Stelle, an der zwei Module aufeinandertreffen.

Genau dort muss ein Konflikt **laut** scheitern. Ein stilles Ueberschreiben waere
der schlimmste Fehler dieser Architektur: Modul B meldet `kontakte` an, Modul A
hatte denselben Namen, und ab da liest das Frontend von A die Zeilen von B.
"""

import pytest

from core.backend import registry
from core.backend.database.tables import Table


@pytest.fixture
def leere_registry(monkeypatch):
    """Eine eigene Registry je Test - die echte ist beim Start schon gefuellt."""
    monkeypatch.setattr(registry, "TABLES", {})
    monkeypatch.setattr(registry, "TABLE_OWNERS", {})
    monkeypatch.setattr(registry, "ROUTERS", [])
    monkeypatch.setattr(registry, "BACKUPS", [])
    return registry


class Dummy:
    pass


def tabelle():
    return Table(Dummy, ("id", "user_id", "created_at"))


def test_zwei_module_koennen_nebeneinander_anmelden(leere_registry):
    leere_registry.register_table("skripte", tabelle(), module="scripts")
    leere_registry.register_table("kontakte", tabelle(), module="crm")

    assert set(leere_registry.TABLES) == {"skripte", "kontakte"}
    assert leere_registry.table_owner("kontakte") == "crm"


def test_ein_doppelter_name_scheitert_laut(leere_registry):
    leere_registry.register_table("kontakte", tabelle(), module="crm")

    with pytest.raises(registry.RegistryError) as fehler:
        leere_registry.register_table("kontakte", tabelle(), module="tickets")

    # Die Meldung muss beide Module nennen, sonst sucht man im falschen Paket.
    assert "crm" in str(fehler.value)
    assert "tickets" in str(fehler.value)
    # Und der erste Eintrag bleibt stehen.
    assert leere_registry.table_owner("kontakte") == "crm"


def test_register_tables_meldet_ein_ganzes_modul_an(leere_registry):
    leere_registry.register_tables(
        {"a": tabelle(), "b": tabelle()}, module="crm"
    )

    assert leere_registry.table_owner("a") == "crm"
    assert leere_registry.table_owner("b") == "crm"


def test_ein_doppelter_pfad_scheitert_laut(leere_registry):
    leere_registry.register_router("/p/crm", object(), module="crm")

    with pytest.raises(registry.RegistryError):
        leere_registry.register_router("/p/crm", object(), module="tickets")


def test_router_behalten_ihre_reihenfolge(leere_registry):
    leere_registry.register_router("/p/a", object(), module="a")
    leere_registry.register_router("/p/b", object(), module="b")

    assert [entry.prefix for entry in leere_registry.ROUTERS] == ["/p/a", "/p/b"]


def test_die_echte_registry_ist_beim_start_gefuellt():
    """
    Ohne Fixture: der Core hat sich in seinem `ready()` eingetragen, und jede
    Tabelle gehoert genau einem Modul, das auch laeuft. Bewusst ohne ein
    bestimmtes Modul - der Core wird auch ohne Skript und CRM geprueft.
    """
    from django.conf import settings

    assert registry.table_owner("user_settings") == "core"
    # Auch Erweiterungen bringen Tabellen mit (`projekte.tickets`).
    running = {"core"} | {spec.name for spec in settings.PRODUCT.modules} | {e.id for e in settings.PRODUCT.extensions}
    assert set(registry.TABLE_OWNERS.values()) <= running
    # Und nichts hat sich zweimal eingetragen.
    assert len(registry.TABLES) == len(registry.TABLE_OWNERS)
