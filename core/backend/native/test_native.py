"""Die Grenze zu Rust: laden, abschalten, Grenzen, Panic wird ein normaler Fehler."""

import pytest

from core.backend import native


@pytest.fixture(autouse=True)
def frisch(monkeypatch):
    monkeypatch.delenv("MODULSTACK_NATIVE", raising=False)
    native.reset_for_tests()
    yield
    native.reset_for_tests()


def test_abschalten_nimmt_python(monkeypatch):
    monkeypatch.setenv("MODULSTACK_NATIVE", "0")
    assert native.module() is None
    assert native.status() == {"enabled": False, "available": False, "version": None}
    assert native.error_type() is native.NativeError


def test_fehlende_erweiterung_ist_kein_fehler(monkeypatch):
    import importlib

    echt = importlib.import_module

    def ohne(name, *args, **kwargs):
        if name == "modulstack_native":
            raise ImportError("nicht gebaut")
        return echt(name, *args, **kwargs)

    monkeypatch.setattr(importlib, "import_module", ohne)
    assert native.available() is False and native.status()["enabled"] is True


rust = pytest.mark.skipif(
    not native.available(), reason="Rust-Teil nicht gebaut (`npm run native`)"
)


@rust
def test_fassung_passt():
    assert native.status() == {"enabled": True, "available": True, "version": native.EXPECTED_VERSION}


@rust
def test_grenze_wird_nativeerror_mit_eigenem_satz():
    mod = native.module()
    mod.check_size(b"abc", 3)
    with pytest.raises(native.error_type()) as fehler:
        mod.check_size(b"abcd", 3)
    assert str(fehler.value) == "Grenze ueberschritten: Groesse"
    assert isinstance(fehler.value, ValueError)


@rust
def test_panic_geht_nicht_ueber_die_grenze():
    with pytest.raises(native.error_type()) as fehler:
        native.module()._panic_for_test()
    assert str(fehler.value) == "interner Fehler"
    # Kein `PanicException` (ein BaseException), das ein `except Exception` nicht faengt.
    assert isinstance(fehler.value, Exception)
