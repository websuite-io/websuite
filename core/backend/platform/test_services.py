"""Dienste mit langer Laufzeit (Core 1.3.8): an mit dem Modul, aus heisst aus, Neustart nach Absturz."""

import json
import threading
import time

import pytest

from core.backend import registry
from core.backend.platform import services


def warte(bedingung, sekunden=5.0):
    ende = time.time() + sekunden
    while time.time() < ende:
        if bedingung():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def umgebung(settings, tmp_path, monkeypatch):
    settings.DATA_DIR = tmp_path
    an = {"crm": True}
    from core.backend.registry import state

    monkeypatch.setattr(state, "is_enabled", lambda module: an.get(module.split(".")[0], True))
    monkeypatch.setattr(services, "FIRST_PAUSE", 0.05)
    return an


def test_laeuft_mit_dem_modul_und_haelt_an_wenn_es_aus_ist(umgebung, monkeypatch, tmp_path):
    gestartet, beendet = threading.Event(), threading.Event()

    def run(stop):
        gestartet.set()
        stop.wait()
        beendet.set()

    monkeypatch.setattr(registry, "SERVICES", {"crm.probe": registry.Service("crm.probe", "crm", run)})
    aufsicht = services.Supervisor()
    aufsicht.sync()
    assert gestartet.wait(2)
    assert json.loads((tmp_path / "services.json").read_text())["crm.probe"]["state"] == "laeuft"
    umgebung["crm"] = False
    aufsicht.sync()
    assert beendet.wait(2)
    assert warte(lambda: not aufsicht.running["crm.probe"].thread.is_alive())
    # Wieder an: ein neuer Lauf.
    gestartet.clear()
    umgebung["crm"] = True
    aufsicht.sync()
    assert gestartet.wait(2)
    aufsicht.stop_all()
    assert not aufsicht.running["crm.probe"].thread.is_alive()


def test_neustart_nach_absturz_mit_pause(umgebung, monkeypatch):
    laeufe = []

    def run(stop):
        laeufe.append(time.time())
        if len(laeufe) < 3:
            raise RuntimeError("Verbindung weg: imap.example.org Passwort xyz")
        stop.wait()

    monkeypatch.setattr(registry, "SERVICES", {"crm.wackel": registry.Service("crm.wackel", "crm", run)})
    aufsicht = services.Supervisor()
    aufsicht.sync()
    assert warte(lambda: len(laeufe) >= 3)
    stand = aufsicht.status()["crm.wackel"]
    # Der Fehler steht ohne Einzelheiten (keine Adressen, keine Geheimnisse) im Stand.
    assert stand["restarts"] == 2 and stand["error"] == "RuntimeError"
    assert laeufe[2] - laeufe[1] >= laeufe[1] - laeufe[0]  # die Pause waechst
    aufsicht.stop_all()


def test_stop_beendet_auch_das_warten(umgebung, monkeypatch):
    def run(stop):
        raise RuntimeError("immer")

    monkeypatch.setattr(services, "FIRST_PAUSE", 60)
    monkeypatch.setattr(registry, "SERVICES", {"crm.kaputt": registry.Service("crm.kaputt", "crm", run)})
    aufsicht = services.Supervisor()
    aufsicht.sync()
    assert warte(lambda: aufsicht.running["crm.kaputt"].state == "wartet")
    start = time.time()
    aufsicht.stop_all()
    assert time.time() - start < 2 and not aufsicht.running["crm.kaputt"].thread.is_alive()


def test_anmelden_wird_geprueft():
    with pytest.raises(registry.RegistryError):
        registry.register_service("mail.idle", lambda stop: None, module="crm")
    with pytest.raises(registry.RegistryError):
        registry.register_service("crm.x", "kein aufruf", module="crm")


@pytest.mark.websuite
def test_python_pakete_der_module_stehen_in_den_requirements():
    """Ein Modul bringt keine Pakete mit: was es nennt, muss der Core installieren (requirements.txt)."""
    import re

    from core.backend.registry.activation import REPO_ROOT, read_module

    requirements = (REPO_ROOT / "core" / "backend" / "requirements.txt").read_text()
    pinned = {re.split(r"[=<>\[ ]", line, maxsplit=1)[0].strip().lower()
              for line in requirements.splitlines() if line.strip() and not line.startswith("#")}
    found = {}
    for manifest in sorted((REPO_ROOT / "modules").glob("*/module.json")):
        spec = read_module(manifest.parent.name)
        for name in spec.python_dependencies:
            found[name] = spec.name
            assert name.lower() in pinned, f"{spec.name} nennt {name}, requirements.txt nicht"
    assert found.get("nh3") == "mail"


def test_installer_lehnt_fehlende_python_pakete_ab():
    from core.backend.installer.manifest import missing_python

    assert missing_python(["django", "gibt-es-nicht-xyz"]) == ["gibt-es-nicht-xyz"]
