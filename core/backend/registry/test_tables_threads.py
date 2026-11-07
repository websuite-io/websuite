"""
Eigene Tabellen kommen und gehen zur Laufzeit (`set_dynamic_tables`), waehrend andere Threads
derselben gunicorn-Instanz die Tabellen durchgehen. Lesen darf dabei nie mit
„dictionary changed size during iteration“ scheitern (500).
"""

import sys
import threading
import time
from types import SimpleNamespace

import pytest

from core.backend import registry


@pytest.fixture
def stand():
    tables, owners, dynamic = dict(registry.TABLES), dict(registry.TABLE_OWNERS), set(registry.DYNAMIC_TABLES)
    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    yield
    sys.setswitchinterval(interval)
    registry.TABLES.clear()
    registry.TABLES.update(tables)
    registry.TABLE_OWNERS.clear()
    registry.TABLE_OWNERS.update(owners)
    registry.DYNAMIC_TABLES.clear()
    registry.DYNAMIC_TABLES.update(dynamic)


def test_lesen_waehrend_eigene_tabellen_wechseln(stand):
    from core.backend.database import custom_fields, db_api

    viele = {f"t_last{i}": SimpleNamespace(customizable=False, model=None, shared=False) for i in range(300)}
    fehler: list[BaseException] = []
    ende = time.monotonic() + 1.5
    stop = threading.Event()

    def schreiben():
        try:
            while not stop.is_set():
                registry.set_dynamic_tables(viele)
                registry.set_dynamic_tables({})
        except BaseException as exc:  # pragma: no cover - nur im Fehlerfall
            fehler.append(exc)

    writer = threading.Thread(target=schreiben, daemon=True)
    writer.start()
    fremd = object()
    try:
        while time.monotonic() < ende and not fehler:
            custom_fields.customizable_names()
            db_api.name_of(fremd)
            db_api.shared_model(fremd)
            registry.dynamic_table_names()
    except RuntimeError as exc:
        fehler.append(exc)
    finally:
        stop.set()
        writer.join(5)
    assert not fehler, fehler
