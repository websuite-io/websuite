"""Der Core allein (Stufe 5): das Produkt `starter` ohne Module laedt, mit allen Erweiterungen des Core."""

import shutil

from core.backend.registry.activation import REPO_ROOT, core_extension_ids, load_product


def test_der_core_laedt_ohne_module(tmp_path):
    # Ein Baum wie im Repository von modulstack.app: der Core, `products/starter`, kein `modules/`.
    (tmp_path / "core").symlink_to(REPO_ROOT / "core", target_is_directory=True)
    shutil.copytree(REPO_ROOT / "core" / "starter", tmp_path / "products" / "starter")

    product = load_product(root=tmp_path)  # ohne Angabe: das einzige Produkt
    assert product.name == "starter" and product.modules == () and product.required == frozenset()
    assert {e.id for e in product.extensions} == core_extension_ids()
    assert all(app.startswith("core.extensions.") for app in product.apps)


def test_der_starter_nennt_kein_modul_und_keine_marke_von_websuite():
    text = (REPO_ROOT / "core" / "starter" / "product.json").read_text(encoding="utf-8").lower()
    assert "websuite" not in text and "libre" not in text
