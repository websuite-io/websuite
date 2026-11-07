"""
Installierte Pakete merken und nach einem Core-Update wieder einspielen (Einzel-Updates, Stufe 6).

Ein Core-Update setzt den Code-Baum auf einen Tag zurueck (`git checkout --force`) - samt
`modules/`; ein Container startet mit dem Baum seines Images. Was der Store seitdem installiert hat,
waere danach weg oder alt. Deshalb legt der Installer jedes erfolgreich eingespielte Paket hier ab:

    DATA_DIR/packages/<id>.zip      das gepruefte Paket (Modul `kunde_mueller`, Erweiterung `x.y`)
    DATA_DIR/packages/index.json    {id: {"version": "0.7.0-beta.2", "origin": {...}}}

und `python -m core.backend.installer.kept restore <app> <daten>` spielt nach dem Checkout jedes
Paket wieder ein, das neuer ist als das im Baum (oder dort fehlt). Ohne Django: es laeuft, bevor die
Module geladen werden. Es druckt die wiederhergestellten Kennungen - eine je Zeile; ist etwas dabei,
baut der Updater die Oberflaeche neu, statt die vorgebaute zu nehmen.

**Der Baum gewinnt** (Core 1.3.9, ein Repository): Module, die das Produkt ausliefert
(`product.json` → `modules`), kommen nur mit dem Release. Ein gemerktes Paket eines solchen Moduls -
aus der Zeit, als der Store Module der WebSuite einzeln lud - wird nicht mehr eingespielt, sondern in
den Papierkorb gelegt und vergessen (die Migration, beim ersten Update danach). Eine frueher
hochgeladene Erweiterung eines eingebauten Moduls kommt nur zurueck, wenn der Baum sie nicht selbst
mitbringt; neue nimmt der Installer nicht mehr an.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import time
import zipfile
from pathlib import Path

from core.backend.installer.manifest import check_archive, read_package
from core.backend.registry.activation import ActivationError, shipped_modules, version_key


def _dir(data_dir: Path) -> Path:
    return Path(data_dir) / "packages"


def _index(data_dir: Path) -> dict:
    try:
        data = json.loads((_dir(data_dir) / "index.json").read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_index(data_dir: Path, index: dict) -> None:
    folder = _dir(data_dir)
    folder.mkdir(parents=True, exist_ok=True)
    tmp = folder / "index.json.neu"
    tmp.write_text(json.dumps(index, indent=1))
    tmp.replace(folder / "index.json")


def remember(data_dir: Path, package: Path, package_id: str, version: str, origin: dict | None = None) -> None:
    """
    Nach einem erfolgreichen Einspielen: das Paket fuer das naechste Core-Update aufheben - mit seiner
    Herkunft (`origin`: Quelle des Store, „hochgeladen“ …), die der Store am Modul zeigt.
    """
    folder = _dir(data_dir)
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(package, folder / f"{package_id}.zip")
    index = _index(data_dir)
    index[package_id] = {"version": version, **({"origin": origin} if origin else {})}
    _write_index(data_dir, index)


def entries(data_dir: Path) -> dict[str, dict]:
    """Was gemerkt ist: Kennung -> {"version", "origin"} - zum Lesen, fuer den Store."""
    return {k: v for k, v in _index(Path(data_dir)).items() if isinstance(v, dict)}


def _retire(data_dir: Path, index: dict, package_id: str) -> None:
    """Ein gemerktes Paket eines eingebauten Moduls: in den Papierkorb, aus dem Index."""
    zip_path = _dir(data_dir) / f"{package_id}.zip"
    if zip_path.is_file():
        trash = data_dir / "trash"
        trash.mkdir(parents=True, exist_ok=True)
        shutil.move(zip_path, trash / f"paket-{package_id}-eingebaut-{time.strftime('%Y%m%d-%H%M%S')}.zip")
    index.pop(package_id, None)


def forget(data_dir: Path, package_id: str) -> None:
    """Deinstalliert - nach dem naechsten Core-Update soll es nicht wiederkommen."""
    index = _index(data_dir)
    if index.pop(package_id, None) is not None:
        _write_index(data_dir, index)
    (_dir(data_dir) / f"{package_id}.zip").unlink(missing_ok=True)


def _target(root: Path, package_id: str) -> tuple[Path, str]:
    module, _, extension = package_id.partition(".")
    if extension:
        return root / "modules" / module / "extensions" / extension, "extension.json"
    return root / "modules" / module, "module.json"


def _present(target: Path, manifest: str) -> str | None:
    try:
        return str(json.loads((target / manifest).read_text()).get("version") or "") or None
    except (OSError, ValueError):
        return None


def restore(root: Path, data_dir: Path) -> list[str]:
    """
    Jedes gemerkte Paket, das neuer ist als der Stand im Baum (oder dort fehlt), wieder einspielen.
    Bringt der Core eine gleiche oder neuere Fassung mit, bleibt es nur gemerkt - scheitert das
    Core-Update und der alte Stand kommt zurueck, wird es dort wieder gebraucht.
    """
    root, data_dir = Path(root), Path(data_dir)
    index = _index(data_dir)
    builtin = shipped_modules(root)
    retired = [k for k in index if k in builtin]
    for package_id in retired:
        _retire(data_dir, index, package_id)
    if retired:
        _write_index(data_dir, index)
        print("Eingebaut, kommt mit dem Release - nicht mehr eingespielt: " + ", ".join(sorted(retired)),
              file=sys.stderr)
    restored: list[str] = []
    # Module vor ihren Erweiterungen.
    for package_id in sorted(index, key=lambda k: (k.count("."), k)):
        wanted = str(index[package_id].get("version") or "")
        zip_path = _dir(data_dir) / f"{package_id}.zip"
        target, manifest = _target(root, package_id)
        present = _present(target, manifest)
        # Eine Erweiterung eines eingebauten Moduls ersetzt nie, was der Baum mitbringt.
        if present and package_id.partition(".")[0] in builtin:
            continue
        try:
            if present and version_key(present) >= version_key(wanted):
                continue
        except ActivationError:
            continue
        if not zip_path.is_file():
            continue
        with zipfile.ZipFile(zip_path) as archive:
            # Die Datei liegt im Datenordner - noch einmal pruefen, wie beim ersten Mal.
            check_archive(archive, archive_bytes=zip_path.stat().st_size)
            pkg = read_package(archive)
            if pkg.id != package_id:
                continue
            partial = target.parent / f".{target.name}.partial"
            shutil.rmtree(partial, ignore_errors=True)
            archive.extractall(partial)
        if target.exists():
            if manifest == "module.json" and (target / "extensions").is_dir():
                _keep_own(target / "extensions", partial / "extensions")
            trash = data_dir / "trash"
            trash.mkdir(parents=True, exist_ok=True)
            # `move`: der Papierkorb liegt im Datenordner, womoeglich auf einem anderen Dateisystem.
            shutil.move(target, trash / f"{target.name}-kern-{time.strftime('%Y%m%d-%H%M%S')}")
        target.parent.mkdir(parents=True, exist_ok=True)
        os.replace(partial, target)
        restored.append(package_id)
    return restored


def _keep_own(old: Path, new: Path) -> None:
    """Erweiterungen, die nur hier liegen (einzeln eingespielt), bleiben - wie beim Update."""
    new.mkdir(exist_ok=True)
    for entry in old.iterdir():
        if entry.name == "__pycache__" or (new / entry.name).exists():
            continue
        if entry.is_dir():
            shutil.copytree(entry, new / entry.name, ignore=shutil.ignore_patterns("__pycache__"))


if __name__ == "__main__":
    if len(sys.argv) != 4 or sys.argv[1] != "restore":
        print("Aufruf: python -m core.backend.installer.kept restore <app> <daten>", file=sys.stderr)
        sys.exit(2)
    for found in restore(Path(sys.argv[2]), Path(sys.argv[3])):
        print(found)
