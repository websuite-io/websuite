"""Die Aktivierung aus `product.json` und `module.json` - ohne Django, ohne Datenbank."""

import json

import pytest

from core.backend.registry.activation import (
    ActivationError,
    load_product,
    satisfies,
)


def _baue(tmp_path, *, kern="0.7.0", module=None, produkt=None):
    """Ein Mini-Repo: core/core.json, modules/*/module.json, products/p/product.json."""
    (tmp_path / "core").mkdir()
    (tmp_path / "core" / "core.json").write_text(json.dumps({"name": "core", "version": kern}))
    for name, extra in (module or {}).items():
        ordner = tmp_path / "modules" / name
        ordner.mkdir(parents=True)
        daten = {"name": name, "version": "1.0.0", "requires_core": ">=0.7,<1.0", **extra}
        ordner.joinpath("module.json").write_text(json.dumps(daten))
    (tmp_path / "products" / "p").mkdir(parents=True)
    (tmp_path / "products" / "p" / "product.json").write_text(
        json.dumps(produkt if produkt is not None else {"modules": list(module or {})})
    )
    return tmp_path


def test_abhaengigkeiten_kommen_zuerst(tmp_path):
    root = _baue(tmp_path, module={"chatbot": {"depends_on": ["learn"]}, "learn": {}},
                 produkt={"modules": ["chatbot", "learn"]})
    assert [m.name for m in load_product("p", root).modules] == ["learn", "chatbot"]


def test_fehlendes_modul_nennt_den_pfad(tmp_path):
    root = _baue(tmp_path, produkt={"modules": ["gibtsnicht"]})
    with pytest.raises(ActivationError, match="modules/gibtsnicht/module.json"):
        load_product("p", root)


def test_falsche_kernversion_nennt_beide(tmp_path):
    root = _baue(tmp_path, kern="1.2.0", module={"crm": {}})
    with pytest.raises(ActivationError, match=r"verlangt den Core >=0.7,<1.0, dieser ist 1.2.0"):
        load_product("p", root)


def test_fehlende_abhaengigkeit(tmp_path):
    root = _baue(tmp_path, module={"chatbot": {"depends_on": ["learn"]}},
                 produkt={"modules": ["chatbot"]})
    with pytest.raises(ActivationError, match="braucht 'learn'"):
        load_product("p", root)


def test_kreis_ist_ein_startfehler(tmp_path):
    root = _baue(tmp_path, module={"a_mod": {"depends_on": ["b_mod"]}, "b_mod": {"depends_on": ["a_mod"]}})
    with pytest.raises(ActivationError, match="im Kreis"):
        load_product("p", root)


def test_name_muss_dem_ordner_entsprechen(tmp_path):
    root = _baue(tmp_path, module={"crm": {"name": "anders"}})
    with pytest.raises(ActivationError, match="'name' muss 'crm' lauten"):
        load_product("p", root)


def test_bindestrich_ist_kein_modulname(tmp_path):
    root = _baue(tmp_path, produkt={"modules": ["lead-scoring"]})
    with pytest.raises(ActivationError, match="kein gueltiger Modulname"):
        load_product("p", root)


def test_ein_modulname_hat_mindestens_zwei_zeichen():
    from core.backend.registry.activation import check_name

    check_name("ki")
    with pytest.raises(ActivationError, match="kein gueltiger Modulname"):
        check_name("k")


def _erweiterung(root, modul, name, *, backend=False, **extra):
    ordner = root / "modules" / modul / "extensions" / name
    ordner.mkdir(parents=True)
    daten = {"name": name, "module": modul, "version": "0.1.0", "requires_core": ">=0.7,<1.0", **extra}
    ordner.joinpath("extension.json").write_text(json.dumps(daten))
    if backend:
        (ordner / "backend").mkdir()
        (ordner / "backend" / "apps.py").write_text("")
    return ordner


def test_erweiterungen_im_ordner_werden_geladen(tmp_path):
    root = _baue(tmp_path, module={"crm": {}})
    _erweiterung(root, "crm", "sync", backend=True, label="Abgleich")
    _erweiterung(root, "crm", "nur_vorn")
    produkt = load_product("p", root)
    assert [e.id for e in produkt.extensions] == ["crm.nur_vorn", "crm.sync"]
    assert produkt.apps == ["modules.crm.backend", "modules.crm.extensions.sync.backend"]
    sync = produkt.extension("crm.sync")
    assert (sync.app_label, sync.label, sync.has_backend) == ("crm_sync", "Abgleich", True)


def test_erweiterung_eines_inaktiven_moduls_zaehlt_nicht(tmp_path):
    root = _baue(tmp_path, module={"crm": {}}, produkt={"modules": []})
    _erweiterung(root, "crm", "sync")
    assert load_product("p", root).extensions == ()


def test_erweiterung_mit_weiterem_modul(tmp_path):
    """`depends_on`: geladen nur, wenn das weitere Modul aktiv ist - sonst liegt sie still da."""
    root = _baue(tmp_path, module={"crm": {}, "projekte": {}}, produkt={"modules": ["crm"]})
    _erweiterung(root, "crm", "projekt", backend=True, depends_on=["projekte"])
    assert load_product("p", root).extensions == ()
    (root / "products" / "p" / "product.json").write_text(json.dumps({"modules": ["crm", "projekte"]}))
    produkt = load_product("p", root)
    assert [(e.id, e.depends_on) for e in produkt.extensions] == [("crm.projekt", ("projekte",))]


def test_erweiterung_nennt_nicht_ihr_eigenes_modul_als_abhaengigkeit(tmp_path):
    root = _baue(tmp_path, module={"crm": {}})
    _erweiterung(root, "crm", "sync", depends_on=["crm"])
    with pytest.raises(ActivationError, match="eigene Modul"):
        load_product("p", root)


def test_erweiterung_verlangt_ihr_modul_in_passender_version(tmp_path):
    root = _baue(tmp_path, module={"crm": {}})
    _erweiterung(root, "crm", "sync", requires_module=">=2.0")
    with pytest.raises(ActivationError, match="verlangt crm >=2.0"):
        load_product("p", root)


def test_erweiterung_verlangt_den_kern(tmp_path):
    root = _baue(tmp_path, module={"crm": {}})
    _erweiterung(root, "crm", "sync", requires_core=">=0.9")
    with pytest.raises(ActivationError, match="verlangt den Core"):
        load_product("p", root)


def test_erweiterung_nennt_ihr_modul(tmp_path):
    root = _baue(tmp_path, module={"crm": {}})
    _erweiterung(root, "crm", "sync", module="scripts")
    with pytest.raises(ActivationError, match="'module' muss 'crm'"):
        load_product("p", root)


def test_produkt_nennt_eine_fehlende_erweiterung(tmp_path):
    root = _baue(tmp_path, module={"crm": {}}, produkt={"modules": ["crm"], "extensions": ["crm.sync"]})
    with pytest.raises(ActivationError, match="nicht im Ordner ihres Moduls"):
        load_product("p", root)


def test_erweiterung_schalten(tmp_path):
    from core.backend.registry.state import ModuleState, StateError, with_enabled

    state = ModuleState(("crm",), frozenset(), frozenset())
    aus = with_enabled(state, "crm.sync", False, {})
    assert "crm.sync" in aus.disabled
    assert "crm.sync" not in with_enabled(aus, "crm.sync", True, {}).disabled
    modul_aus = ModuleState(("crm",), frozenset({"crm"}), frozenset())
    with pytest.raises(StateError, match="erst das Modul einschalten"):
        with_enabled(modul_aus, "crm.sync", True, {})
    with pytest.raises(StateError, match="nicht installiert"):
        with_enabled(state, "ticket.x", False, {})


def test_abgeschaltete_erweiterung_bleibt_in_der_datei(tmp_path):
    from core.backend.registry.state import read_state, write_state, ModuleState

    write_state(tmp_path, ModuleState(("crm",), frozenset({"crm.sync", "weg.x"}), frozenset()))
    assert read_state(tmp_path).disabled == frozenset({"crm.sync"})


@pytest.mark.parametrize(
    "version, spec, erwartet",
    [
        ("0.7.0", ">=0.7,<1.0", True),
        ("1.0.0", ">=0.7,<1.0", False),
        ("0.6.9", ">=0.7", False),
        ("0.7", "==0.7.0", True),
        ("2.1.3", ">2,<=2.1.3", True),
    ],
)
def test_versionsbereiche(version, spec, erwartet):
    assert satisfies(version, spec) is erwartet


def test_unbekannter_operator_ist_ein_fehler():
    with pytest.raises(ActivationError, match="versteht der Core nicht"):
        satisfies("1.0.0", "^1.0")


def test_die_art_eines_moduls(tmp_path):
    root = _baue(tmp_path, kern="0.7.0", module={"home": {"kind": "system"}, "learn": {}})
    arten = {m.name: m.kind for m in load_product("p", root).modules}
    assert arten == {"home": "system", "learn": "app"}


def test_eine_unbekannte_art_ist_ein_startfehler(tmp_path):
    root = _baue(tmp_path, module={"home": {"kind": "widget"}})
    with pytest.raises(ActivationError, match="'kind' muss 'app' oder 'system' sein"):
        load_product("p", root)


def test_die_stufe_eines_moduls(tmp_path):
    root = _baue(tmp_path, kern="0.7.0", module={"neu": {"stage": "beta"}, "alt": {}})
    stufen = {m.name: m.stage for m in load_product("p", root).modules}
    assert stufen == {"neu": "beta", "alt": "release"}
    (tmp_path / "x").mkdir()
    (tmp_path / "a").mkdir()
    root = _baue(tmp_path / "a", module={"frueh": {"stage": "alpha"}})
    assert load_product("p", root).modules[0].stage == "alpha"
    root = _baue(tmp_path / "x", module={"neu": {"stage": "gamma"}})
    with pytest.raises(ActivationError, match="'stage' muss 'release' oder 'beta' oder 'alpha' sein"):
        load_product("p", root)


def test_getestet_mit_kern(tmp_path):
    """`tested_core` ist weich: ein neuerer Core startet, ist aber „nicht getestet“ - Unsinn startet nicht."""
    from core.backend.registry.activation import untested

    root = _baue(tmp_path, kern="1.8.0", module={"crm": {"tested_core": "1.7.0", "requires_core": ">=1.5"}})
    spec = load_product("p", root).modules[0]
    assert spec.tested_core == "1.7.0"
    assert untested("1.8.0", spec.tested_core) and not untested("1.7.0", spec.tested_core)
    assert untested("1.7.1-beta.2", "1.7.0") and not untested("1.8.0", "")
    (tmp_path / "x").mkdir()
    root = _baue(tmp_path / "x", module={"crm": {"tested_core": "neu"}})
    with pytest.raises(ActivationError, match="'tested_core'"):
        load_product("p", root)


def test_pflichtmodul_muss_im_produkt_stehen(tmp_path):
    root = _baue(tmp_path, module={"crm": {}}, produkt={"modules": ["crm"], "required": ["desktop"]})
    with pytest.raises(ActivationError, match="Pflichtmodule fehlen"):
        load_product("p", root)


def test_versionen_mit_stufe():
    """`0.7.0-beta.2` ist fuer requires_core 0.7.0, sortiert aber vor 0.7.0 (Einzel-Updates)."""
    from core.backend.registry.activation import parse_version, satisfies, version_key

    assert parse_version("0.7.0-beta.2") == (0, 7, 0, 0)
    assert satisfies("1.5.0-beta.3", ">=1.5,<2.0")
    reihe = ["0.7.0", "0.6.9", "0.7.0-beta.2", "0.7.0-alpha.5", "0.7.0-beta.10", "0.7.1-alpha.1"]
    assert sorted(reihe, key=version_key) == ["0.6.9", "0.7.0-alpha.5", "0.7.0-beta.2", "0.7.0-beta.10", "0.7.0",
                                              "0.7.1-alpha.1"]
    with pytest.raises(ActivationError):
        parse_version("0.7.0-gamma.1")



def test_core_mit_vierter_stelle():
    """Ein Sicherheitsupdate des Core (`1.3.2.1`, Wartungslinien) erfuellt dieselben `requires_core` wie `1.3.2`."""
    from core.backend.registry.activation import parse_version, satisfies, version_key

    assert parse_version("1.3.2.1") == (1, 3, 2, 1)
    assert parse_version("1.3.2") == parse_version("1.3.2.0")
    assert satisfies("1.3.2.1", ">=1.3,<1.4")
    assert satisfies("1.3.2.1", ">=1.3.2,<1.3.3")
    assert not satisfies("1.3.2.1", ">=1.3.3")
    assert sorted(["1.3.3", "1.3.2.1", "1.3.2", "1.3.2.1-beta.1"], key=version_key) == [
        "1.3.2", "1.3.2.1-beta.1", "1.3.2.1", "1.3.3"]
    with pytest.raises(ActivationError):
        parse_version("1.3.2.1.1")


# --- Erweiterungen des Produkts (products/<p>/extensions/, Stufe 1) ----------------------------


def _produkt_erweiterung(root, name, **extra):
    ordner = root / "products" / "p" / "extensions" / name
    (ordner / "backend").mkdir(parents=True)
    (ordner / "backend" / "apps.py").write_text("")
    daten = {"name": name, "module": "p", "version": "0.1.0", "requires_core": ">=0.7,<1.0", **extra}
    (ordner / "extension.json").write_text(json.dumps(daten))


def test_erweiterungen_des_produkts_laden_zuletzt(tmp_path):
    root = _baue(tmp_path, module={"crm": {}})
    _produkt_erweiterung(root, "marke")
    produkt = load_product("p", root)
    [ext] = [e for e in produkt.extensions if e.scope == "product"]
    assert ext.id == "p.marke" and ext.app == "products.p.extensions.marke.backend" and ext.has_backend
    assert produkt.apps[-1] == "products.p.extensions.marke.backend"  # nach allen Modulen
    assert produkt.apps.index("modules.crm.backend") < produkt.apps.index(ext.app)


def test_einer_erweiterung_des_produkts_fehlt_ein_modul(tmp_path):
    root = _baue(tmp_path, module={"crm": {}})
    _produkt_erweiterung(root, "anmeldung", depends_on=["libreworkspace"])
    with pytest.raises(ActivationError, match="anmeldung.*libreworkspace"):
        load_product("p", root)


def test_produkt_und_modul_mit_gleichem_namen(tmp_path):
    root = _baue(tmp_path, module={"crm": {}})
    (root / "products" / "crm").mkdir()
    (root / "products" / "crm" / "product.json").write_text(json.dumps({"modules": ["crm"]}))
    ordner = root / "products" / "crm" / "extensions" / "marke"
    ordner.mkdir(parents=True)
    (ordner / "extension.json").write_text(json.dumps(
        {"name": "marke", "module": "crm", "version": "0.1.0", "requires_core": ">=0.7,<1.0"}))
    with pytest.raises(ActivationError, match="heisst wie ein Modul"):
        load_product("crm", root)


def test_erweiterung_des_produkts_gilt_immer(settings, tmp_path):
    """Pflicht: kein Schalter, auch ein Eintrag in modules.json schaltet sie nicht ab."""
    from core.backend.registry.state import ModuleState, is_enabled, read_state, write_state

    settings.DATA_DIR = tmp_path
    write_state(tmp_path, ModuleState(("crm",), frozenset({"websuite.marke"})))
    assert "websuite.marke" not in read_state(tmp_path).disabled
    assert is_enabled("websuite.marke")


# --- Anmeldung: Vorgaben aus dem Produkt (oidc, Stufe 2) ------------------------------------------


def test_oidc_aus_dem_produkt(tmp_path):
    root = _baue(tmp_path, produkt={"modules": [], "oidc": {"name": "Libre Workspace", "scopes": "openid groups"}})
    assert load_product("p", root).oidc == {"name": "Libre Workspace", "scopes": "openid groups"}
    ohne = tmp_path / "ohne"
    ohne.mkdir()
    assert load_product("p", _baue(ohne, produkt={"modules": []})).oidc == {}


@pytest.mark.parametrize("oidc", [{"name": ""}, {"name": 5}, {"labl": "x"}, "Libre Workspace"])
def test_oidc_falsch(tmp_path, oidc):
    root = _baue(tmp_path, produkt={"modules": [], "oidc": oidc})
    with pytest.raises(ActivationError, match="oidc"):
        load_product("p", root)


# --- Rechtliches aus dem Produkt (legal, Stufe 2) ------------------------------------------------


def test_legal_aus_dem_produkt(tmp_path):
    root = _baue(tmp_path, produkt={"modules": [], "legal": {"source_url": "https://example.org/code",
                                                              "terms": "licenses/TERMS.md"}})
    (root / "licenses").mkdir()
    (root / "licenses" / "TERMS.md").write_text("Zusaetze")
    assert load_product("p", root).legal == {"source_url": "https://example.org/code", "terms": "licenses/TERMS.md"}


@pytest.mark.parametrize("legal", [
    {"terms": "../../etc/passwd"},  # hinaus - die API liefert die Datei aus
    {"terms": "/etc/passwd"},
    {"terms": "licenses/FEHLT.md"},
    {"source_url": "http://example.org"},
    {"marke": "x"},
])
def test_legal_falsch(tmp_path, legal):
    root = _baue(tmp_path, produkt={"modules": [], "legal": legal})
    with pytest.raises(ActivationError, match="legal"):
        load_product("p", root)


def test_produkt_ohne_angabe_und_ueber_frueheren_namen(tmp_path, monkeypatch):
    """Der Core nennt keinen Produktnamen; ein Server mit dem alten Namen laeuft weiter."""
    import json as _json

    from core.backend.registry.activation import ActivationError, resolve_product

    monkeypatch.delenv("MODULSTACK_PRODUCT", raising=False)
    (tmp_path / "products" / "websuite").mkdir(parents=True)
    (tmp_path / "products" / "websuite" / "product.json").write_text(_json.dumps({"name": "websuite", "aliases": ["modulstack_app"]}))
    assert resolve_product("", tmp_path) == "websuite"
    assert resolve_product("modulstack_app", tmp_path) == "websuite"
    assert resolve_product("unbekannt", tmp_path) == "unbekannt"
    (tmp_path / "products" / "zweites").mkdir()
    (tmp_path / "products" / "zweites" / "product.json").write_text("{}")
    with pytest.raises(ActivationError, match="MODULSTACK_PRODUCT fehlt"):
        resolve_product("", tmp_path)


def test_produkt_hat_eigene_version(tmp_path):
    """WebSuite zählt selbst (0.8.0), getrennt vom Core - und nur in gültiger Form."""
    import json as _json

    from core.backend.registry.activation import ActivationError, load_product

    (tmp_path / "core").mkdir()
    (tmp_path / "core" / "core.json").write_text('{"name": "core", "version": "1.3.1"}')
    (tmp_path / "products" / "app").mkdir(parents=True)
    produkt = tmp_path / "products" / "app" / "product.json"
    produkt.write_text(_json.dumps({"name": "app", "modules": [], "version": "0.8.0", "stage": "beta"}))
    geladen = load_product("app", tmp_path)
    assert (geladen.version, geladen.stage) == ("0.8.0", "beta")
    produkt.write_text(_json.dumps({"name": "app", "modules": [], "version": "acht"}))
    with pytest.raises(ActivationError, match="version"):
        load_product("app", tmp_path)
    produkt.write_text(_json.dumps({"name": "app", "modules": []}))
    assert load_product("app", tmp_path).version == ""


def test_webseiten_nur_https(tmp_path):
    import json as _json

    from core.backend.registry.activation import ActivationError, core_homepage, load_product

    (tmp_path / "core").mkdir()
    (tmp_path / "core" / "core.json").write_text('{"name": "core", "version": "1.3.1", "homepage": "javascript:alert(1)"}')
    assert core_homepage(tmp_path) == ""
    (tmp_path / "products" / "app").mkdir(parents=True)
    (tmp_path / "products" / "app" / "product.json").write_text(_json.dumps({"name": "app", "modules": [], "homepage": "http://x"}))
    with pytest.raises(ActivationError, match="homepage"):
        load_product("app", tmp_path)
    assert core_homepage() == "https://modulstack.app"


# --- Nur in der Demo (`demo_only`, Core 1.3.8) -----------------------------------------------------


def test_demo_only_wird_gelesen_und_geprueft():
    from core.backend.registry.activation import parse_extension

    basis = {"name": "muster", "module": "crm", "version": "0.1.0", "requires_core": ">=0.1"}
    assert parse_extension(basis, "x", "crm").demo_only is False
    assert parse_extension({**basis, "demo_only": True}, "x", "crm").demo_only is True
    with pytest.raises(ActivationError, match="demo_only"):
        parse_extension({**basis, "demo_only": "ja"}, "x", "crm")


@pytest.mark.websuite
def test_beispiel_widgets_nur_in_der_demo():
    """Die erfundenen Zahlen des Dashboards (`dashboard.beispiele`) gibt es nur auf einer Demo."""
    from core.backend.registry.activation import installed_extensions

    found = {e["id"]: e["demo_only"] for e in installed_extensions("dashboard")}
    assert found["dashboard.beispiele"] is True and found["dashboard.zahlen"] is False
