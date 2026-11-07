"""
Update-Kanaele: welche Version die neueste eines Kanals ist (`docs/roadmap/v1-3/kanaele.md`).

Nur Standardbibliothek und ohne Django: die App importiert es. `modulstack-update` fragt das Programm
`modulstack-update-tool` (Rust, `core/native/modulstack_safe/src/channels.rs`, dieselben Regeln) und ohne
es eine root-eigene Kopie dieser Datei (`python3 -I channels.py latest beta < tags`) - damit App und
Server nie verschieden entscheiden, vergleicht `test_update_tool.py` beide.

Versionen sind Tags: `v1.3.0` (Release), `v1.3.0-beta.4`, `v1.3.0-alpha.2`. Ein Kanal enthaelt
seine Stufe und alle stabileren: im Kanal Beta zaehlt auch `v1.3.0`, und das ist neuer als jede
`v1.3.0-beta.N`.
"""

import re
import sys

STAGES = ("alpha", "beta", "release")
CHANNELS = STAGES

# Nur ASCII-Ziffern (`re.ASCII`) - wie `channels.rs` im Programm des Update-Dienstes.
TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta)\.(\d+))?$", re.ASCII)


def parse(tag: str):
    """`(x, y, z, stufe, n)` zum Sortieren - oder `None`, wenn es kein Versions-Tag ist."""
    match = TAG.match((tag or "").strip())
    if not match:
        return None
    x, y, z, stage, n = match.groups()
    return int(x), int(y), int(z), STAGES.index(stage or "release"), int(n or 0)


def stage_of(tag: str) -> str | None:
    key = parse(tag)
    return STAGES[key[3]] if key else None


def in_channel(tag: str, channel: str) -> bool:
    key = parse(tag)
    return key is not None and channel in CHANNELS and key[3] >= STAGES.index(channel)


def latest(tags, channel: str) -> str | None:
    """Die neueste Version im Kanal, oder `None`."""
    found = [t for t in (clean(t) for t in tags) if t and in_channel(t, channel)]
    return max(found, key=parse) if found else None


def newer(candidate: str | None, running: str | None) -> bool:
    """Ist `candidate` neuer als `running`? Ohne bekannte laufende Version: ja."""
    if parse(candidate or "") is None:
        return False
    if parse(running or "") is None:
        return True
    return parse(candidate) > parse(running)


def clean(line: str) -> str:
    """Ein Tag aus `git tag` oder aus `git ls-remote --tags` (`<sha>\trefs/tags/v1.3.0^{}`)."""
    tag = line.strip().split("\t")[-1]
    tag = tag.removeprefix("refs/tags/").removesuffix("^{}")
    return tag


def main(argv) -> int:
    if len(argv) == 3 and argv[1] == "latest" and argv[2] in CHANNELS:
        found = latest(sys.stdin.read().splitlines(), argv[2])
        if found:
            print(found)
        return 0
    if len(argv) == 4 and argv[1] == "newer":
        return 0 if newer(argv[2], argv[3]) else 1
    if len(argv) == 3 and argv[1] == "stage":
        stage = stage_of(argv[2])
        if stage:
            print(stage)
        return 0 if stage else 1
    print("Aufruf: channels.py latest alpha|beta|release < tags | newer A B | stage TAG", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
