"""
Jeder `tr("…")` im Code - fuer die Tests, die fehlendes Englisch melden.

Der Core prueft `core/` (`test_i18n.py`), WebSuite ihre Module
(`products/websuite/tests/test_websuite_meldungen.py`). Gelesen wird der Quelltext,
nicht ausgefuehrt: so faellt auch eine Meldung auf, die kein Test je ausloest.
"""

import ast
from importlib import import_module
from pathlib import Path

from . import _PLACEHOLDER
from . import messages as core_messages

REPO = Path(__file__).resolve().parents[3]


def calls(root: Path):
    """`(datei, zeile, text)` fuer jeden Aufruf `tr(...)` und `tr_later(...)` unter `root`; `text` None, wenn kein fester Text."""
    for path in sorted(root.rglob("*.py")):
        if "node_modules" in path.parts or path.name.startswith("test_"):
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("tr", "tr_later"):
                first = node.args[0] if node.args else None
                text = first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else None
                yield path, node.lineno, text


def own_catalog(path: Path, lang: str = "en") -> dict[str, str]:
    """
    Was fuer diese Datei gilt: der Katalog des Core und der ihrer eigenen App (die `apps.py`
    darueber). Nicht alle zusammen - ein Satz, den nur ein anderes Modul uebersetzt, fehlte,
    sobald jenes nicht installiert ist.
    """
    catalog = dict(getattr(core_messages, lang, {}))
    folder = path.resolve().parent
    while folder not in (REPO, REPO / "core" / "backend") and not (folder / "apps.py").exists():
        # `public/` liegt neben `backend/` - es spricht mit dem Katalog seines Moduls.
        if (folder / "backend" / "apps.py").exists():
            folder = folder / "backend"
            break
        folder = folder.parent
    if (folder / "apps.py").exists() and (folder / "messages.py").exists():
        dotted = ".".join(folder.relative_to(REPO).parts) + ".messages"
        catalog.update(getattr(import_module(dotted), lang, {}))
    return catalog


def problems(*roots: Path, lang: str = "en") -> list[str]:
    """Was fehlt oder nicht passt - leer, wenn alles uebersetzt ist."""
    found = []
    for root in roots:
        for path, line, text in calls(root):
            catalog = own_catalog(path, lang)
            where = f"{path}:{line}"
            if text is None:
                found.append(f"{where}: tr() braucht einen festen Text, sonst findet ihn kein Katalog")
            elif text not in catalog:
                found.append(f"{where}: kein Englisch für {text!r}")
            elif set(_PLACEHOLDER.findall(text)) != set(_PLACEHOLDER.findall(catalog[text])):
                found.append(f"{where}: Platzhalter verschieden in {text!r}")
    return found
