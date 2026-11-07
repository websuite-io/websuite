"""
Die Abhaengigkeitsregeln des White Papers, fuer Python geprueft.

- Der Core (`core/`) importiert nie aus `modules`.
- Ein Modul importiert aus dem Core und aus sich selbst - aus einem anderen
  Modul nur dessen `public`, und nur, wenn es in `depends_on` steht. Aus
  seinen Erweiterungen (`modules/<modul>/extensions/`) importiert es nie.
- Eine Erweiterung (`modules/<modul>/extensions/<name>/`) importiert aus dem
  Core, aus sich selbst und aus `public` ihres Moduls, dessen Abhaengigkeiten
  und der Module aus ihrem eigenen `depends_on` (`extension.json`).

Gelesen wird mit `ast`, nicht mit einem Import: so faellt auch ein Import auf,
der nur in einer Funktion steht und beim Laden nie ausgefuehrt wird. Keine
Ausnahmeliste - was hier scheitert, wird im Code behoben.

Das Gegenstueck fuers Frontend ist `core/tools/check-layers.mjs`.
"""

import ast
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]


def _depends_on(module: str) -> list[str]:
    path = REPO / "modules" / module / "module.json"
    return json.loads(path.read_text()).get("depends_on", []) if path.is_file() else []


def _extension_depends_on(module: str, extension: str) -> list[str]:
    """Die weiteren Module einer Erweiterung (`depends_on` in ihrer `extension.json`)."""
    path = REPO / "modules" / module / "extensions" / extension / "extension.json"
    return json.loads(path.read_text()).get("depends_on", []) if path.is_file() else []


def _imports(path: Path):
    """`(zeile, absoluter Modulname)` fuer jeden Import der Datei."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    package = ".".join(path.relative_to(REPO).with_suffix("").parts[:-1])
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package.split(".")
                base = base[: len(base) - (node.level - 1)] if node.level > 1 else base
                name = ".".join(base + ([node.module] if node.module else []))
            else:
                name = node.module or ""
            yield node.lineno, name


def _ist_erweiterung(parts) -> bool:
    """`modules/<modul>/extensions/<name>/...` - eine Erweiterung, kein Modulcode."""
    return len(parts) > 3 and parts[0] == "modules" and parts[2] == "extensions"


def _verstoss(owner: tuple[str, ...], name: str) -> str | None:
    parts = name.split(".")
    if parts[0] not in ("core", "modules", "products"):
        return None
    if owner[0] == "modules" and parts[:2] == ["core", "extensions"]:
        return "Module und ihre Erweiterungen importieren nie aus Erweiterungen des Core"
    if parts[0] == "products" and owner[:2] != ("products", parts[1] if len(parts) > 1 else ""):
        return "nur das Produkt selbst kennt seine Erweiterungen - niemand importiert aus ihnen"
    if owner[0] == "products":
        # Eine Erweiterung des Produkts: Core, sie selbst und public/ der Module.
        if parts[0] == "modules":
            return None if parts[2:3] == ["public"] and not _ist_erweiterung(parts) else \
                f"nur modules.{parts[1] if len(parts) > 1 else ''}.public ist oeffentlich"
        if parts[:2] == ["core", "extensions"]:
            return "eine Erweiterung des Produkts importiert nie aus Erweiterungen des Core"
        return None

    if owner[0] == "core":
        if parts[0] == "modules":
            return "der Core importiert nie aus Modulen oder Erweiterungen"
        if owner[1:2] == ("extensions",):
            # Eine Erweiterung des Core (`core/extensions/<name>/`): aus dem Core und aus sich selbst.
            if parts[:2] == ["core", "extensions"] and parts[2:3] != [owner[2]]:
                return "eine Erweiterung des Core importiert nie aus anderen Erweiterungen"
            return None
        if parts[:2] == ["core", "extensions"]:
            return "der Core importiert nie aus seinen Erweiterungen - sie melden sich an (Registry)"
        return None

    if _ist_erweiterung(owner):
        modul, erweiterung = owner[1], owner[3]
        if parts[0] == "core" or parts[:4] == ["modules", modul, "extensions", erweiterung]:
            return None
        if _ist_erweiterung(parts):
            return "eine Erweiterung importiert nie aus anderen Erweiterungen"
        ziel = parts[1] if len(parts) > 1 else ""
        if ziel not in [modul, *_depends_on(modul), *_extension_depends_on(modul, erweiterung)]:
            return f"{ziel} ist weder das Modul dieser Erweiterung noch eine seiner Abhaengigkeiten"
        if parts[2:3] != ["public"]:
            return f"nur modules.{ziel}.public ist oeffentlich"
        return None

    if owner[0] == "modules":
        eigenes = owner[1]
        if parts[0] == "core":
            return None
        if _ist_erweiterung(parts):
            return "ein Modul importiert nie aus Erweiterungen"
        if parts[1:2] == [eigenes]:
            return None
        fremd = parts[1] if len(parts) > 1 else ""
        if fremd not in _depends_on(eigenes):
            return f"{fremd} steht nicht in depends_on von modules/{eigenes}/module.json"
        if parts[2:3] != ["public"]:
            return f"nur modules.{fremd}.public ist oeffentlich"
        return None
    return None


def _dateien():
    for top in ("core", "modules", "products"):
        for path in (REPO / top).rglob("*.py") if (REPO / top).is_dir() else ():
            if "migrations" in path.parts or ".venv" in path.parts:
                continue
            # Fremdcode im Modul: laeuft als eigener Dienst, nicht in modulstack.app.
            rel = path.relative_to(REPO).parts
            if len(rel) > 2 and rel[0] == "modules" and rel[2] == "server":
                continue
            yield path


def test_die_schichtregeln_werden_eingehalten():
    probleme = []
    geprueft = 0
    for path in _dateien():
        rel = path.relative_to(REPO)
        owner = rel.parts
        for zeile, name in _imports(path):
            geprueft += 1
            grund = _verstoss(owner, name)
            if grund:
                probleme.append(f"{rel}:{zeile}  {name}\n    -> {grund}")
    assert geprueft > 0
    assert not probleme, "Schichtregeln verletzt:\n" + "\n".join(probleme)


@pytest.mark.parametrize(
    "owner, name, verboten",
    [
        (("core", "backend", "platform", "x.py"), "modules.scripts.backend.models", True),
        (("core", "backend", "platform", "x.py"), "core.backend.database.models", False),
        (("core", "backend", "config", "urls.py"), "core.extensions.mcp.backend.server", True),
        (("core", "extensions", "mcp", "backend", "x.py"), "core.backend.registry", False),
        (("core", "extensions", "mcp", "backend", "x.py"), "core.extensions.mcp.backend.server", False),
        (("core", "extensions", "mcp", "backend", "x.py"), "core.extensions.oidc.backend", True),
        (("core", "extensions", "mcp", "backend", "x.py"), "modules.crm.public", True),
        (("modules", "crm", "backend", "x.py"), "core.extensions.mcp.backend.server", True),
        (("products", "websuite", "extensions", "marke", "backend", "x.py"), "core.backend.registry", False),
        (("products", "websuite", "extensions", "marke", "backend", "x.py"), "modules.libreworkspace.public", False),
        (("products", "websuite", "extensions", "marke", "backend", "x.py"), "modules.crm.backend.models", True),
        (("products", "websuite", "extensions", "marke", "backend", "x.py"), "core.extensions.mcp.backend", True),
        (("core", "backend", "platform", "x.py"), "products.websuite.extensions.marke.backend", True),
        (("modules", "crm", "backend", "x.py"), "products.websuite.extensions.marke.backend", True),
        (("modules", "scripts", "backend", "x.py"), "core.backend.registry", False),
        (("modules", "scripts", "backend", "x.py"), "modules.scripts.backend.models", False),
        (("modules", "scripts", "backend", "x.py"), "modules.crm.backend.models", True),
        (("modules", "scripts", "backend", "x.py"), "modules.scripts.extensions.foo.backend", True),
        (("modules", "scripts", "backend", "x.py"), "django.db", False),
        (("modules", "scripts", "extensions", "foo", "backend", "x.py"), "core.backend.registry", False),
        (("modules", "scripts", "extensions", "foo", "backend", "x.py"), "modules.scripts.extensions.foo.backend.models", False),
        (("modules", "scripts", "extensions", "foo", "backend", "x.py"), "modules.scripts.public", False),
        (("modules", "scripts", "extensions", "foo", "backend", "x.py"), "modules.scripts.backend.models", True),
        (("modules", "scripts", "extensions", "foo", "backend", "x.py"), "modules.scripts.extensions.bar.backend", True),
        (("modules", "scripts", "extensions", "foo", "backend", "x.py"), "modules.crm.public", True),
    ],
)
def test_die_regel_selbst(owner, name, verboten):
    """Die Pruefung muss auch anschlagen - sonst ist ein gruener Lauf nichts wert."""
    assert (_verstoss(owner, name) is not None) is verboten
