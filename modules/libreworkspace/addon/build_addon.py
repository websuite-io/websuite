#!/usr/bin/env python3
"""
WebSuite als Add-on fuer Libre Workspace bauen - ein Debian-Paket zum Hochladen unter
Libre Workspace → Add-ons → Add-on hochladen (`npm run lw-addon`).

    npm run lw-addon                      # dist/websuite-libre-workspace-addon_<version>.zip (und das .deb)
    npm run lw-addon -- --prebuilt DIR    # Oberflaeche, Doku und Rust-Teil nicht neu bauen (DIR/app, DIR/docs, DIR/native)

Im Paket (`/usr/lib/libre-workspace/modules/websuite/`):

- `websuite.conf`, `setup_websuite.sh`, `update_websuite.sh`, `rebuild_websuite.sh`, `remove_websuite.sh`
  (Format der Add-ons von Libre Workspace, Doku dort: docs/modules/addons.de.md) und das Logo;
- `payload/websuite.bundle`: der Code als Git-Bundle des Zweigs `main` - mit Verlauf, damit ein
  spaeteres Paket die Installation nur vorspult (`install.sh` holt mit `git fetch`);
- `payload/websuite-prebuilt.tar.gz`: Oberflaeche, Doku und Rust-Teil (Linux amd64 und arm64) fertig
  gebaut - auf dem Server wird nichts gebaut.

**Zum Hochladen die ZIP:** Libre Workspace → Add-on-Center → Lokale Add-ons → Add-on hochladen. Libre
Workspace packt sie aus und installiert das `.deb` darin mit apt - wie ein hochgeladenes `.deb`.

Der `postinst` stellt die Einrichtung in die Warteschlange von Libre Workspace; sie laeuft, wenn apt
fertig ist (`debian/postinst`). Gebaut wird ohne `dpkg-deb` (gibt es am Mac nicht): ein .deb ist ein
`ar`-Archiv aus `debian-binary`, `control.tar.gz` und `data.tar.gz`.

Das Bundle enthaelt den **committeten** Stand von `main`; nicht committete Aenderungen an verfolgten
Dateien brechen den Bau ab (`--allow-dirty` fuer Versuche).
"""

from __future__ import annotations

import argparse
import gzip
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ADDON_ID = "websuite"
PACKAGE = f"libre-workspace-module-{ADDON_ID}"
TARGET = f"usr/lib/libre-workspace/modules/{ADDON_ID}"
#: Diese Skripte fuehrt Libre Workspace aus - im Paket ausfuehrbar.
SCRIPTS = ("setup_websuite.sh", "update_websuite.sh", "rebuild_websuite.sh", "remove_websuite.sh")
LOGO = ROOT / "products" / "websuite" / "brand" / "icon-192.png"


def run(cmd: list[str], **kwargs) -> str:
    return subprocess.run(cmd, cwd=ROOT, check=True, text=True, capture_output=True, **kwargs).stdout.strip()


def version() -> str:
    """Version des Produkts plus Zahl der Commits - steigt mit jedem Stand, damit apt aktualisiert."""
    product = json.loads((ROOT / "products" / "websuite" / "product.json").read_text())
    count = run(["git", "rev-list", "--count", "main"])
    return f"{product['version']}+{count}"


def check_clean() -> None:
    changed = run(["git", "status", "--porcelain", "--untracked-files=no"])
    if changed:
        raise SystemExit(
            "Nicht committete Aenderungen - das Bundle enthielte sie nicht:\n" + changed
            + "\nErst committen (oder --allow-dirty)."
        )


def make_bundle(out: Path) -> None:
    run(["git", "bundle", "create", str(out), "main"])
    run(["git", "bundle", "verify", str(out)])


def make_prebuilt(out: Path, prebuilt: Path | None) -> None:
    """`app/`, `docs/`, `native/` als tar.gz - aus DIR oder neu gebaut wie beim Freigeben."""
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        if prebuilt is None:
            env = {**os.environ, "MODULSTACK_BUILD_DIR": str(work / "app")}
            subprocess.run(["npm", "run", "build", "--silent"], cwd=ROOT, check=True, env=env)
            subprocess.run([str(ROOT / ".venv/bin/mkdocs"), "build", "--strict", "-q", "-f",
                            str(ROOT / "products/websuite/mkdocs.yml"), "-d", str(work / "docs")],
                           cwd=ROOT, check=True)
            subprocess.run(["node", str(ROOT / "core/tools/native.mjs"), "wheels", str(work / "native")],
                           cwd=ROOT, check=True)
            source = work
        else:
            source = prebuilt
        if not (source / "app" / "index.html").is_file():
            raise SystemExit(f"{source}/app/index.html fehlt.")
        with tarfile.open(out, "w:gz") as archive:
            for part in ("app", "docs", "native"):
                if (source / part).exists():
                    archive.add(source / part, arcname=part, filter=_root_owned)


def _root_owned(info: tarfile.TarInfo) -> tarfile.TarInfo:
    info.uid = info.gid = 0
    info.uname = info.gname = "root"
    info.mtime = int(time.time())
    if info.isdir() or info.mode & 0o111:
        info.mode = 0o755
    else:
        info.mode = 0o644
    return info


def _add_bytes(archive: tarfile.TarFile, name: str, data: bytes, mode: int) -> None:
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = mode
    info.uid = info.gid = 0
    info.uname = info.gname = "root"
    info.mtime = int(time.time())
    archive.addfile(info, io.BytesIO(data))


def _add_dir(archive: tarfile.TarFile, name: str) -> None:
    info = tarfile.TarInfo(name)
    info.type = tarfile.DIRTYPE
    info.mode = 0o755
    info.uid = info.gid = 0
    info.uname = info.gname = "root"
    info.mtime = int(time.time())
    archive.addfile(info)


def data_files(payload: dict[str, Path]) -> list[tuple[str, bytes | Path, int]]:
    """Was ins Paket kommt: (Pfad im Paket, Inhalt oder Datei, Rechte)."""
    files: list[tuple[str, bytes | Path, int]] = []
    source = HERE / ADDON_ID
    files.append((f"{TARGET}/{ADDON_ID}.conf", source / f"{ADDON_ID}.conf", 0o644))
    for script in SCRIPTS:
        files.append((f"{TARGET}/{script}", source / script, 0o755))
    files.append((f"{TARGET}/{ADDON_ID}.png", LOGO, 0o644))
    files.append((f"{TARGET}/dashboard_card.py", source / "dashboard_card.py", 0o644))
    files.append((f"{TARGET}/LICENSE", ROOT / "LICENSE", 0o644))
    for name, path in payload.items():
        files.append((f"{TARGET}/payload/{name}", path, 0o644))
    return files


def control_text(ver: str, installed_kb: int) -> str:
    return (
        f"Package: {PACKAGE}\n"
        f"Version: {ver}\n"
        "Architecture: all\n"
        "Maintainer: WebSuite <https://websuite.io>\n"
        "Depends: libre-workspace-portal, git, tar, gzip\n"
        "Section: admin\n"
        "Priority: optional\n"
        f"Installed-Size: {installed_kb}\n"
        "Homepage: https://websuite.io\n"
        "Description: WebSuite als Add-on fuer Libre Workspace\n"
        " Vertrieb, Schulung und Betrieb in einer Oberflaeche - CRM, Tickets, Projekte\n"
        " und mehr, Anmeldung mit dem Konto von Libre Workspace. Die Einrichtung laeuft\n"
        " nach dem Hochladen als Aufgabe in Libre Workspace.\n"
    )


def build_deb(out_dir: Path, ver: str, payload: dict[str, Path]) -> Path:
    files = data_files(payload)
    for _, content, _ in files:
        if isinstance(content, Path) and not content.is_file():
            raise SystemExit(f"Fehlt: {content}")

    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz", format=tarfile.GNU_FORMAT) as archive:
        made: set[str] = set()
        for path, content, mode in files:
            parts = path.split("/")[:-1]
            for i in range(1, len(parts) + 1):
                folder = "./" + "/".join(parts[:i]) + "/"
                if folder not in made:
                    _add_dir(archive, folder)
                    made.add(folder)
            body = content.read_bytes() if isinstance(content, Path) else content
            _add_bytes(archive, "./" + path, body, mode)
    installed_kb = sum((c.stat().st_size if isinstance(c, Path) else len(c)) for _, c, _ in files) // 1024 + 1

    control = io.BytesIO()
    with tarfile.open(fileobj=control, mode="w:gz", format=tarfile.GNU_FORMAT) as archive:
        _add_dir(archive, "./")
        _add_bytes(archive, "./control", control_text(ver, installed_kb).encode(), 0o644)
        for hook in ("postinst", "postrm"):
            _add_bytes(archive, f"./{hook}", (HERE / "debian" / hook).read_bytes(), 0o755)

    out_dir.mkdir(parents=True, exist_ok=True)
    deb = out_dir / f"{PACKAGE}_{ver}_all.deb"
    write_ar(deb, [("debian-binary", b"2.0\n"), ("control.tar.gz", control.getvalue()),
                   ("data.tar.gz", data.getvalue())])
    return deb


def write_ar(path: Path, members: list[tuple[str, bytes]]) -> None:
    """Ein `ar`-Archiv im Format, das dpkg liest: Kopf je Eintrag 60 Byte, Inhalt auf gerade Laenge."""
    now = int(time.time())
    with open(path, "wb") as out:
        out.write(b"!<arch>\n")
        for name, body in members:
            header = (f"{name:<16}{now:<12}{0:<6}{0:<6}{'100644':<8}{len(body):<10}").encode() + b"`\n"
            assert len(header) == 60
            out.write(header)
            out.write(body)
            if len(body) % 2:
                out.write(b"\n")


def build_zip(deb: Path) -> Path:
    """Die ZIP zum Hochladen: das .deb darin, sonst nichts - Libre Workspace installiert jedes .deb einer ZIP."""
    import zipfile

    version = deb.name.removeprefix(f"{PACKAGE}_").removesuffix("_all.deb")
    out = deb.parent / f"{ADDON_ID}-libre-workspace-addon_{version}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as archive:
        # Ohne Kompression: das .deb ist schon gepackt.
        archive.write(deb, arcname=deb.name)
    return out


def read_ar(path: Path) -> dict[str, bytes]:
    """Gegenstueck zu `write_ar` - fuer die Tests."""
    data = path.read_bytes()
    if not data.startswith(b"!<arch>\n"):
        raise ValueError("kein ar-Archiv")
    pos, members = 8, {}
    while pos < len(data):
        header = data[pos:pos + 60]
        name = header[:16].decode().strip()
        size = int(header[48:58].decode().strip())
        members[name] = data[pos + 60:pos + 60 + size]
        pos += 60 + size + (size % 2)
    return members


def gunzip_tar(body: bytes) -> tarfile.TarFile:
    return tarfile.open(fileobj=io.BytesIO(gzip.decompress(body)), mode="r:")


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--prebuilt", type=Path, help="fertige Oberflaeche (DIR/app, DIR/docs, DIR/native)")
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    parser.add_argument("--version", help="Version des Pakets (sonst Produkt + Zahl der Commits)")
    parser.add_argument("--allow-dirty", action="store_true")
    args = parser.parse_args(argv)

    if not args.allow_dirty:
        check_clean()
    ver = args.version or version()
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        print("1/3 Code als Git-Bundle (main)")
        make_bundle(work / "websuite.bundle")
        print("2/3 Oberflaeche, Doku und Rust-Teil" + (" aus " + str(args.prebuilt) if args.prebuilt else " bauen"))
        make_prebuilt(work / "websuite-prebuilt.tar.gz", args.prebuilt)
        print("3/3 Paket")
        deb = build_deb(args.out, ver, {"websuite.bundle": work / "websuite.bundle",
                                        "websuite-prebuilt.tar.gz": work / "websuite-prebuilt.tar.gz"})
    archive = build_zip(deb)
    size = archive.stat().st_size / 1024 / 1024
    print(f"Fertig: {archive} ({size:.0f} MB)")
    print("  In Libre Workspace: Add-on-Center → Lokale Add-ons → Add-on hochladen.")
    print(f"  Daneben das Paket selbst: {deb.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
