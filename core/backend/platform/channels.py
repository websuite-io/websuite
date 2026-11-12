"""
Update-Kanaele: welche Version die neueste eines Kanals ist (`docs/roadmap/v1-3/kanaele.md`).

Nur Standardbibliothek und ohne Django: die App importiert es. `modulstack-update` fragt das Programm
`modulstack-update-tool` (Rust, `core/native/modulstack_safe/src/channels.rs`, dieselben Regeln) und ohne
es eine root-eigene Kopie dieser Datei (`python3 -I channels.py latest beta < tags`) - damit App und
Server nie verschieden entscheiden, vergleicht `test_update_tool.py` beide.

Versionen sind Tags: `v1.3.0` (Release), `v1.3.0-beta.4`, `v1.3.0-alpha.2` - die **Stufe** steht im
Tag. Ein Sicherheitsupdate einer Version hat eine vierte Stelle (`v1.3.2.1`, Core 1.3.13, Wartungslinien): neuer
als `v1.3.2`, aelter als `v1.3.3`; `v1.3.2` zaehlt wie `v1.3.2.0`. Die **Kanaele** (vier Straenge seit 7.11.2026): **Alpha** nimmt alles und ist rein intern, **Beta** ab
Stufe Beta (fuer Kunden nur der Testserver), **Business** und **Community** nur Releases - Community bekommt
ein Release 14 Tage nach Business, weil es erst dann ins oeffentliche Repository kommt. Ein Kanal enthaelt
seine Stufe und alle stabileren: in Beta zaehlt auch `v1.3.0`, und das ist neuer als jede `v1.3.0-beta.N`.
Der alte Name `release` gilt weiter (`ALIASES`) - bestehende Server, `update.json`, `--channel`.
"""

import re
import sys

STAGES = ("alpha", "beta", "release")
CHANNELS = ("alpha", "beta", "business", "community")
#: Der fruehere Name eines Kanals (bis 7.11.2026).
ALIASES = {"release": "community"}
#: Ab welcher Stufe ein Kanal eine Version nimmt.
CHANNEL_STAGE = {"alpha": "alpha", "beta": "beta", "business": "release", "community": "release"}


def stage_for(value) -> str | None:
    """Die Stufe zu einem Kanal (`business` → `release`) - fuer Module im Store, deren Kanal ihre Stufe ist."""
    if value in STAGES:
        return value
    name = channel_name(value)
    return CHANNEL_STAGE[name] if name else None


def channel_name(value) -> str | None:
    """Der Kanal zu einem Namen - auch zum alten `release`; `None`, wenn es keiner ist."""
    if not isinstance(value, str):
        return None
    value = ALIASES.get(value, value)
    return value if value in CHANNELS else None

# Nur ASCII-Ziffern (`re.ASCII`) - wie `channels.rs` im Programm des Update-Dienstes.
TAG = re.compile(r"^v(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?(?:-(alpha|beta)\.(\d+))?$", re.ASCII)


def parse(tag: str):
    """`(x, y, z, p, stufe, n)` zum Sortieren - oder `None`, wenn es kein Versions-Tag ist. `p`: die vierte Stelle."""
    match = TAG.match((tag or "").strip())
    if not match:
        return None
    x, y, z, p, stage, n = match.groups()
    return int(x), int(y), int(z), int(p or 0), STAGES.index(stage or "release"), int(n or 0)


def stage_of(tag: str) -> str | None:
    key = parse(tag)
    return STAGES[key[4]] if key else None


def in_channel(tag: str, channel: str) -> bool:
    key = parse(tag)
    name = channel_name(channel)
    return key is not None and name is not None and key[4] >= STAGES.index(CHANNEL_STAGE[name])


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
    if len(argv) == 3 and argv[1] == "latest" and channel_name(argv[2]):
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
    print("Aufruf: channels.py latest alpha|beta|business|community < tags | newer A B | stage TAG", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
