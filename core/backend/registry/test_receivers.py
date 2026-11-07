"""
`connect_receiver`: ein Empfaenger laeuft nur, solange sein Modul oder seine Erweiterung an ist -
und Module verbinden Signale nur darueber („aus heisst aus“, `docs/konzept/erweiterungen.md`).
"""

import re
from pathlib import Path

import pytest
from django.dispatch import Signal

from core.backend.registry import connect_receiver
from core.backend.registry.activation import ModuleSpec, Product
from core.backend.registry.state import ModuleState, write_state

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def produkt(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.PRODUCT = Product(name="test", modules=(ModuleSpec(name="demo", version="0.1.0", requires_core=">=0.1"),))


def test_empfaenger_ruht_wenn_aus(produkt, settings):
    signal, calls = Signal(), []
    connect_receiver(signal, lambda sender, **kw: calls.append(kw["x"]), module="demo.extra", dispatch_uid="t1")
    signal.send(sender=None, x=1)
    write_state(settings.DATA_DIR, ModuleState(("demo",), frozenset({"demo.extra"})))
    signal.send(sender=None, x=2)
    write_state(settings.DATA_DIR, ModuleState(("demo",), frozenset({"demo"})))  # Modul aus: Erweiterung auch
    signal.send(sender=None, x=3)
    write_state(settings.DATA_DIR, ModuleState(("demo",), frozenset()))
    signal.send(sender=None, x=4)
    assert calls == [1, 4]


def test_aufraeumen_laeuft_auch_wenn_aus(produkt, settings):
    """`cleanup=True`: laeuft bei „aus“ (Erweiterung oder Modul), nicht mehr, wenn das Modul deinstalliert ist."""
    from core.backend.registry.state import is_installed

    signal, calls, plain = Signal(), [], []
    connect_receiver(signal, lambda sender, **kw: calls.append(kw["x"]), module="demo.extra", dispatch_uid="t2",
                     cleanup=True)
    connect_receiver(signal, lambda sender, **kw: plain.append(kw["x"]), module="demo.extra", dispatch_uid="t3")
    write_state(settings.DATA_DIR, ModuleState(("demo",), frozenset({"demo.extra"})))
    signal.send(sender=None, x=1)
    write_state(settings.DATA_DIR, ModuleState(("demo",), frozenset({"demo"})))
    signal.send(sender=None, x=2)
    assert calls == [1, 2] and plain == []
    assert is_installed("demo.extra") and is_installed("core")
    write_state(settings.DATA_DIR, ModuleState((), frozenset(), frozenset({"demo"})))
    assert not is_installed("demo.extra") and not is_installed("demo")


def test_aufraeumen_nur_an_loesch_signalen():
    """`cleanup=True` ist nur fuer Aufraeumen - also nur an `pre_delete`/`post_delete`. Wer mehr will,
    braucht keine Ausnahme von „aus heisst aus“."""
    falsch = []
    for path in (REPO / "modules").rglob("apps.py"):
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r"connect_receiver\(([^()]*)\)", text):
            if re.search(r"cleanup\s*=\s*True", match.group(1)) and not re.match(r"\s*(pre|post)_delete\s*,", match.group(1)):
                falsch.append(f"{path.relative_to(REPO)}: {match.group(1)[:60]}")
    assert not falsch, f"cleanup=True nur an pre_delete/post_delete: {falsch}"


def test_module_verbinden_signale_nur_ueber_connect_receiver():
    """Ein direktes `.connect(` in `apps.py` liefe auch, wenn Modul oder Erweiterung aus sind."""
    direkt = []
    for path in (REPO / "modules").rglob("apps.py"):
        if "server" in path.relative_to(REPO / "modules").parts[1:2]:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"\.connect\(", line):
                direkt.append(f"{path.relative_to(REPO)}:{number}")
    assert not direkt, f"Signale ueber connect_receiver verbinden: {direkt}"
