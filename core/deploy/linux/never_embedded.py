"""
Seiten, die nie eingebettet werden (Core 1.3.8) - die Regel fuer Caddy im Betrieb auf Debian.

Ein Modul, dessen Seiten ins Internet gehen (etwa ein Portal fuer Kunden), nennt sie in `module.json`
(eine Erweiterung in `extension.json`):

    "never_embedded": ["/kundenportal"]

Der Core kennt die Pfade eines Moduls nicht und setzt die Rahmen-Regel nicht fuer alle Pfade - Libre
Workspace bettet die App in sein Portal ein. Darum schreibt `install.sh` die Regel beim Einrichten aus
den angemeldeten Pfaden: diese Seiten laufen nur im Rahmen der eigenen Adresse
(`frame-ancestors 'self'`, `X-Frame-Options: SAMEORIGIN`), nie in dem einer fremden Seite (Clickjacking).

Ein Pfad gilt nur, wenn er dem Modul gehoert: `/<modul>` oder darunter. So kann kein Modul die ganze
App sperren, und was in `module.json` steht, kommt nie als Anweisung in die Konfiguration von Caddy -
jeder Pfad wird gegen eine enge Regel geprueft; was nicht passt, faellt mit einer Warnung weg.

Aufruf (liest den Caddy-Block auf stdin, ersetzt die Zeile mit `@@NEVER_EMBEDDED@@`):

    python3 -I never_embedded.py /opt/modulstack < Caddyfile.snippet

Nur die Standardbibliothek - laeuft vor dem Einrichten von Python fuer die App.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PLACEHOLDER = "@@NEVER_EMBEDDED@@"
#: Ein Pfad aus Kleinbuchstaben, Ziffern, `-` und `_`, Teile mit `/` getrennt - nichts, was Caddy liest.
PATH = re.compile(r"^(/[a-z0-9][a-z0-9_-]{0,63}){1,8}$")
NAME = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
HEADERS = (
    "Content-Security-Policy \"object-src 'none'; base-uri 'self'; frame-ancestors 'self'\"",
    'X-Frame-Options "SAMEORIGIN"',
)


def _warn(text: str) -> None:
    print(f"never_embedded: {text}", file=sys.stderr)


def _declared(file: Path) -> list:
    try:
        data = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    value = data.get("never_embedded") if isinstance(data, dict) else None
    if value is None:
        return []
    if not isinstance(value, list):
        _warn(f"{file}: never_embedded ist keine Liste - ignoriert")
        return []
    return value


def paths(root: Path) -> list[str]:
    """Die angemeldeten Pfade aller Module und ihrer Erweiterungen unter `root/modules` - geprueft, sortiert."""
    found: set[str] = set()
    modules = root / "modules"
    if not modules.is_dir():
        return []
    for folder in sorted(modules.iterdir()):
        name = folder.name
        if not NAME.match(name) or not folder.is_dir():
            continue
        files = [folder / "module.json"]
        extensions = folder / "extensions"
        if extensions.is_dir():
            files += sorted(extensions.glob("*/extension.json"))
        for file in files:
            for entry in _declared(file):
                text = entry if isinstance(entry, str) else ""
                own = text == f"/{name}" or text.startswith(f"/{name}/")
                if not PATH.match(text) or not own:
                    _warn(f"{file}: {entry!r} ist kein Pfad des Moduls {name} - ignoriert")
                    continue
                found.add(text)
    # Ein Pfad unter einem anderen, der schon gilt, braucht keine eigene Regel.
    return sorted(p for p in found if not any(p.startswith(other + "/") for other in found))


def rule(found: list[str], indent: str = "\t") -> str:
    """Der Block fuer Caddy - leer ohne Pfade."""
    if not found:
        return ""
    matcher = " ".join(f"{p} {p}/*" for p in found)
    lines = [f"{indent}@never_embedded path {matcher}", f"{indent}header @never_embedded {{"]
    lines += [f"{indent}\t{header}" for header in HEADERS]
    lines.append(f"{indent}}}")
    return "\n".join(lines)


def fill(snippet: str, root: Path) -> str:
    """Die Zeile mit dem Platzhalter durch die Regel ersetzen (oder entfernen)."""
    out = []
    for line in snippet.splitlines():
        if PLACEHOLDER in line:
            block = rule(paths(root), indent=line[: len(line) - len(line.lstrip())])
            if block:
                out.append(block)
            continue
        out.append(line)
    return "\n".join(out) + ("\n" if snippet.endswith("\n") else "")


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Aufruf: never_embedded.py <app-verzeichnis> < Caddyfile.snippet", file=sys.stderr)
        return 2
    sys.stdout.write(fill(sys.stdin.read(), Path(argv[1])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
