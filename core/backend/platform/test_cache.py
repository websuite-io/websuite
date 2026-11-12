"""Der gemeinsame Zwischenspeicher (Core 1.3.8): in der Datenbank, damit Bremsen fuer alle Arbeitsprozesse gelten."""

import importlib

import pytest
from django.core.cache.backends.db import DatabaseCache


def test_im_betrieb_in_der_datenbank(monkeypatch):
    """Ausserhalb der Tests ist der Zwischenspeicher die Tabelle `core_cache` - nicht je Prozess."""
    import sys

    from core.backend.config import settings as konfiguration

    monkeypatch.delitem(sys.modules, "pytest")
    try:
        neu = importlib.reload(konfiguration)
        assert neu.CACHES["default"]["BACKEND"] == "django.core.cache.backends.db.DatabaseCache"
        assert neu.CACHES["default"]["LOCATION"] == "core_cache"
    finally:
        monkeypatch.undo()
        importlib.reload(konfiguration)


@pytest.mark.django_db
def test_die_migration_legt_die_tabelle_an_und_zaehlen_geht():
    cache = DatabaseCache("core_cache", {})
    cache.add("bremse", 0, 60)
    assert [cache.incr("bremse") for _ in range(3)] == [1, 2, 3]
    assert cache.decr("bremse") == 2
    cache.set("pause", True, 60)
    assert cache.get("pause") is True
