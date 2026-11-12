"""Die Doku von modulstack.app allein (`core/mkdocs.yml`) zeigt dieselben Seiten wie die der WebSuite
(`products/websuite/mkdocs.yml`) - ohne WebSuite und Module."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _blocks(text: str) -> list[str]:
    nav = text[text.index("\nnav:\n") + len("\nnav:\n"):]
    return [b for b in re.split(r"(?m)^(?=  - )", nav) if b.strip()]


@pytest.mark.websuite
def test_navigation_ohne_websuite_und_module():
    full = [b for b in _blocks((ROOT / "products" / "websuite" / "mkdocs.yml").read_text(encoding="utf-8"))
            if not re.match(r"  - (WebSuite|Module):", b)]
    core = _blocks((ROOT / "core" / "mkdocs.yml").read_text(encoding="utf-8"))
    assert core == full, "core/mkdocs.yml: Navigation wie products/websuite/mkdocs.yml ohne „WebSuite“ und „Module“ nachziehen"


def test_seiten_des_core_nennen_keine_seiten_von_websuite_im_menue():
    core = (ROOT / "core" / "mkdocs.yml").read_text(encoding="utf-8")
    nav = core[core.index("\nnav:\n"):]
    assert "websuite/" not in nav and "module/" not in nav
