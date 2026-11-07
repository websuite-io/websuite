"""
Typangaben, die Python 3.13 beim Laden auswertet, muessen sich auswerten lassen.

Am Mac laeuft Python 3.14: es wertet Typangaben erst bei Bedarf aus (PEP 649). Auf dem Server (Debian 13)
laeuft Python 3.13, das sie beim Definieren auswertet - ein Name, der nur in einer Typangabe fehlt, laesst
dort den Start scheitern, am Mac nie. Gefunden am 6.11.2026 im Ende-zu-Ende-Test des Add-ons fuer Libre
Workspace: `Rights | None` in `modules/kundenportal/backend/accounts.py` ohne Import.

Darum hier: jede Datei des Backends (Core, Module, Erweiterungen) ohne `from __future__ import annotations`
laden und die Typangaben ihrer Funktionen und Klassen auswerten, wie 3.13 es taete.
"""

import __future__
import importlib
import inspect
import pkgutil

import pytest

annotationlib = pytest.importorskip("annotationlib", reason="nur ab Python 3.14 - 3.13 scheitert schon beim Laden")


def _module_names():
    """Der Core und die Module des Produkts - gefunden ueber das Produkt, der Core importiert kein Modul."""
    from django.conf import settings

    import core.backend
    from core.backend.registry.activation import REPO_ROOT

    packages = [(core.backend.__path__, "core.backend.")] + [
        ([str(REPO_ROOT / "modules" / spec.name)], f"modules.{spec.name}.") for spec in settings.PRODUCT.modules
    ]
    for path, prefix in packages:
        for info in pkgutil.walk_packages(path, prefix):
            teile = info.name.split(".")
            if any(t.startswith("test_") or t in ("migrations", "conftest") for t in teile):
                continue
            if info.name.startswith("modules.") and "backend" not in teile and "server" not in teile:
                continue
            # Die Erweiterung von Libre Workspace laeuft im Python von Libre Workspace, nicht hier.
            if ".server." in info.name:
                continue
            yield info.name


def _targets(module):
    for obj in vars(module).values():
        if getattr(obj, "__module__", None) != module.__name__:
            continue
        if inspect.isfunction(obj):
            yield obj
        elif inspect.isclass(obj):
            yield obj
            yield from (v for v in vars(obj).values() if inspect.isfunction(v))


def test_typangaben_lassen_sich_auswerten():
    probleme = []
    for name in _module_names():
        try:
            module = importlib.import_module(name)
        except Exception as error:  # noqa: BLE001 - jede Art Fehler beim Laden ist ein Fund
            probleme.append(f"{name}: {type(error).__name__}: {error}")
            continue
        if getattr(module, "annotations", None) is __future__.annotations:
            continue
        for target in _targets(module):
            try:
                annotationlib.get_annotations(target, format=annotationlib.Format.VALUE)
            except NameError as error:
                probleme.append(f"{name}.{target.__qualname__}: {error}")
    assert not probleme, "\n".join(probleme)
