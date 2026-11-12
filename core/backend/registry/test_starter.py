"""Der Core allein (Stufe 5): das Produkt `starter` ohne Module laedt, mit allen Erweiterungen des Core."""

import shutil

from core.backend.registry.activation import REPO_ROOT, core_extension_ids, load_product


def test_der_core_laedt_ohne_module(tmp_path):
    # Ein Baum wie im Repository von modulstack.app: der Core, `products/starter`, kein `modules/`.
    (tmp_path / "core").symlink_to(REPO_ROOT / "core", target_is_directory=True)
    shutil.copytree(REPO_ROOT / "core" / "starter", tmp_path / "products" / "starter")
    # Die Zusaetze nach Abschnitt 7 des Core, wie sie `coreEntries` (`core/tools/release.mjs`) nach `licenses/` legt.
    (tmp_path / "licenses").mkdir()
    shutil.copy(REPO_ROOT / "core" / "legal" / "ADDITIONAL-TERMS.md", tmp_path / "licenses" / "ADDITIONAL-TERMS.md")

    product = load_product(root=tmp_path)  # ohne Angabe: das einzige Produkt
    assert product.name == "starter" and product.modules == () and product.required == frozenset()
    assert {e.id for e in product.extensions} == core_extension_ids()
    assert all(app.startswith("core.extensions.") for app in product.apps)
    assert product.legal == {"terms": "licenses/ADDITIONAL-TERMS.md"}


def test_der_starter_nennt_kein_modul_und_keine_marke_von_websuite():
    text = (REPO_ROOT / "core" / "starter" / "product.json").read_text(encoding="utf-8").lower()
    assert "websuite" not in text and "libre" not in text


def test_die_rechtstexte_des_core_nennen_keine_marke_von_websuite():
    # Die Kopie des Core bekommt sie statt `COPYRIGHT.md` und `licenses/` der WebSuite (`CORE_ADDED`).
    for name in ("COPYRIGHT.md", "ADDITIONAL-TERMS.md"):
        text = (REPO_ROOT / "core" / "legal" / name).read_text(encoding="utf-8").lower()
        assert "websuite" not in text and "trademarks" not in text and "commercial" not in text, name
