"""Der Modulzustand in `DATA_DIR/modules.json` - ohne Django, ohne Datenbank."""

import json

import pytest

from core.backend.registry.activation import load_product
from core.backend.registry.state import (
    ModuleState,
    StateError,
    disabled_modules,
    read_state,
    state_path,
    with_enabled,
    write_state,
)
from core.backend.registry.test_activation import _baue

DEPS = {"learn": (), "crm": ("learn",), "chat": ("crm",)}
ALL = ModuleState(("learn", "crm", "chat"))


def test_ohne_datei_gibt_es_keinen_zustand(tmp_path):
    assert read_state(tmp_path) is None
    assert disabled_modules(tmp_path) == frozenset()


def test_schreiben_und_lesen_mit_voriger_fassung(tmp_path):
    write_state(tmp_path, ModuleState(("learn",)))
    write_state(tmp_path, ModuleState(("learn", "crm"), frozenset({"crm"})))
    assert read_state(tmp_path) == ModuleState(("learn", "crm"), frozenset({"crm"}))
    prev = json.loads(state_path(tmp_path).with_suffix(".json.prev").read_text())
    assert prev == {"modules": ["learn"], "disabled": [], "removed": []}


def test_abgeschaltet_wird_sofort_gesehen(tmp_path):
    write_state(tmp_path, ALL)
    assert disabled_modules(tmp_path) == frozenset()
    write_state(tmp_path, with_enabled(ALL, "chat", False, DEPS))
    assert disabled_modules(tmp_path) == {"chat"}


def test_ausschalten_geht_nicht_solange_ein_anderes_es_braucht():
    with pytest.raises(StateError, match="'crm' braucht 'learn'"):
        with_enabled(ALL, "learn", False, DEPS)
    # Erst die Nutzer aus, dann geht es.
    state = with_enabled(ALL, "chat", False, DEPS)
    state = with_enabled(state, "crm", False, DEPS)
    assert with_enabled(state, "learn", False, DEPS).disabled == {"learn", "crm", "chat"}


def test_einschalten_geht_nicht_solange_eine_abhaengigkeit_aus_ist():
    state = ModuleState(ALL.modules, frozenset({"learn", "crm"}))
    with pytest.raises(StateError, match="braucht 'learn'"):
        with_enabled(state, "crm", True, DEPS)


def test_nicht_installiert():
    with pytest.raises(StateError, match="nicht installiert"):
        with_enabled(ALL, "fehlt", False, DEPS)


def test_kaputte_datei_schaltet_nichts_ab_aber_der_start_meldet_sie(tmp_path):
    state_path(tmp_path).write_text("{kein json")
    assert disabled_modules(tmp_path) == frozenset()
    with pytest.raises(StateError):
        read_state(tmp_path)


def test_die_datei_geht_dem_produkt_vor(tmp_path):
    (tmp_path / "repo").mkdir()
    root = _baue(tmp_path / "repo", module={"learn": {}, "crm": {"depends_on": ["learn"]}},
                 produkt={"modules": ["learn"]})
    data = tmp_path / "data"
    assert [m.name for m in load_product("p", root, data).modules] == ["learn"]

    write_state(data, ModuleState(("crm", "learn"), frozenset({"crm"})))
    product = load_product("p", root, data)
    assert [m.name for m in product.modules] == ["learn", "crm"]
    assert product.disabled == {"crm"}


def test_ein_neues_modul_im_produkt_kommt_dazu_ein_deinstalliertes_nicht(tmp_path):
    (tmp_path / "repo").mkdir()
    root = _baue(tmp_path / "repo", module={"learn": {}, "crm": {}, "home": {}},
                 produkt={"modules": ["learn", "crm", "home"]})
    data = tmp_path / "data"
    # Die Datei stammt aus der Zeit, als das Produkt nur `learn` und `crm` kannte,
    # und `crm` wurde inzwischen deinstalliert.
    write_state(data, ModuleState(("learn",), frozenset(), frozenset({"crm"})))
    assert [m.name for m in load_product("p", root, data).modules] == ["learn", "home"]
