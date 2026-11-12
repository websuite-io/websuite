"""
Das Programm des Update-Dienstes (`modulstack-update-tool`, Rust) entscheidet wie Python
(Core 1.3.10, Stufe 3 - `core/native/modulstack_update/`).

Verglichen wird mit dem, was `update.sh` ohne das Programm nimmt: `channels.py` und die Python-Stuecke
im Skript (Auftrag der App, letzter Fehlschlag, Stand) - die Stuecke werden aus `update.sh` gelesen, nicht
abgeschrieben. Viele zufaellige Tags mit festen Saaten: Nullen vorne, lange Zahlen, Leerraum, Tabs, Zeilen
aus `git ls-remote`, Ziffern anderer Schriften, Zeilenenden, die nur Python kennt.
"""

import json
import random
import re
import subprocess
import sys
from pathlib import Path

import pytest

from core.backend.platform import channels

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / "core" / "native" / "target" / "release" / "modulstack-update-tool"
UPDATE_SH = (ROOT / "core" / "deploy" / "linux" / "update.sh").read_text(encoding="utf-8")

pytestmark = pytest.mark.skipif(not TOOL.exists(), reason="Programm nicht gebaut (`npm run native`)")


def tool(*args: str, stdin: bytes = b"") -> subprocess.CompletedProcess:
    return subprocess.run([str(TOOL), *args], input=stdin, capture_output=True, timeout=10)


def python_stueck(anfang: str, ende: str) -> str:
    """Ein Python-Stueck aus update.sh: zwischen `anfang` und `ende`."""
    start = UPDATE_SH.index(anfang) + len(anfang)
    return UPDATE_SH[start:UPDATE_SH.index(ende, start)]


# --- Kanaele -------------------------------------------------------------------------------------

def zufalls_tag(zufall: random.Random) -> str:
    def zahl():
        return zufall.choice(["0", "1", "3", "10", "007", "99999999999999999999999", "١", "²", ""])

    tag = f"v{zahl()}.{zahl()}.{zahl()}"
    if zufall.random() < 0.3:
        tag += f".{zahl()}"  # Sicherheitsupdate mit vierter Stelle (v1.3.2.1)
    if zufall.random() < 0.5:
        tag += f"-{zufall.choice(['alpha', 'beta', 'rc', 'Beta', ''])}.{zahl()}"
    if zufall.random() < 0.15:
        tag = zufall.choice(["", " ", "\t", "x"]) + tag + zufall.choice(["", " ", "\u00a0", ".1", "-"])
    if zufall.random() < 0.15:
        tag = f"abc123\trefs/tags/{tag}" + zufall.choice(["", "^{}"])
    if zufall.random() < 0.05:
        tag = zufall.choice(["1.3.0", "V1.3.0", "kein-tag", "v1.3", "v1.3.0.0"])
    return tag


def zufalls_liste(zufall: random.Random) -> str:
    trenner = ["\n", "\n", "\n", "\r\n", "\r", "\x0b", "\x85", "\u2028"]
    return "".join(zufalls_tag(zufall) + zufall.choice(trenner) for _ in range(zufall.randint(0, 12)))


def test_neueste_version_je_kanal():
    zufall = random.Random(1310)
    for _ in range(250):
        text = zufalls_liste(zufall)
        for kanal in channels.CHANNELS:
            lauf = tool("channels", "latest", kanal, stdin=text.encode())
            erwartet = channels.latest(text.splitlines(), kanal)
            assert lauf.returncode == 0
            assert lauf.stdout.decode() == (f"{erwartet}\n" if erwartet else ""), repr(text)


def test_neuer_und_stufe():
    zufall = random.Random(1311)
    for _ in range(300):
        a, b = zufalls_tag(zufall), zufalls_tag(zufall)
        assert (tool("channels", "newer", a, b).returncode == 0) == channels.newer(a, b), (a, b)
        stufe = tool("channels", "stage", a)
        erwartet = channels.stage_of(a)
        assert stufe.stdout.decode() == (f"{erwartet}\n" if erwartet else "") and (stufe.returncode == 0) == bool(
            erwartet), a


def test_kanal_aufruf_wie_channels_py():
    """Gleiche Ausgabe und gleiches Ende wie `python3 -I channels.py` - auch bei falschem Aufruf."""
    skript = str(ROOT / "core" / "backend" / "platform" / "channels.py")
    for args, stdin in [
        (["latest", "beta"], b"v1.3.0-beta.1\nv1.2.0\n"),
        (["latest", "gold"], b"v1.3.0\n"),
        (["newer", "v1.3.1", "v1.3.0"], b""),
        (["newer", "v1.3.0", "v1.3.1"], b""),
        (["stage", "v1.3.0-alpha.2"], b""),
        (["stage", "kaputt"], b""),
        (["latest"], b""),
        ([], b""),
    ]:
        python = subprocess.run([sys.executable, "-I", skript, *args], input=stdin, capture_output=True)
        rust = tool("channels", *args, stdin=stdin)
        assert (rust.returncode, rust.stdout) == (python.returncode, python.stdout), args


def test_python_nimmt_nur_ascii_ziffern():
    assert channels.parse("v١.3.0") is None
    assert tool("channels", "stage", "v١.3.0").returncode == 1


# --- Auftrag der App, letzter Fehlschlag, Stand --------------------------------------------------

AUFTRAG = python_stueck("| read_request '", "') || true")
FEHLSCHLAG = python_stueck("else python3 -I -c '", "' \"$STATE/status.json\"; fi)")
STAND = python_stueck("<<'PY'\n", "PY\n  fi")


def auftrag_python(data: bytes, locale: str = "en_US.UTF-8") -> bytes:
    """Was in update.sh ankommt: bricht das Stueck ab, bleiben die Felder leer - also die Vorgaben."""
    lauf = subprocess.run([sys.executable, "-I", "-c", AUFTRAG], input=data, capture_output=True,
                          env={"LC_ALL": locale})
    return lauf.stdout if lauf.returncode == 0 else b"- - 0 - - -\n"


AUFTRAEGE = [
    b"", b"{}", b"[]", b"null", b"kaputt", b"\xff\xfe", "{\"channel\": \"b\u00e9ta\"}".encode(),
    b'{"channel":"beta","auto":true,"hold":true}', b'{"channel":"alpha","auto":false}',
    b'{"channel":"release","auto":1}', b'{"auto":0.0,"hold":1}', b'{"auto":"true"}', b'{"auto":null}',
    b'{"channel":["beta"]}', b'{"channel":"beta","channel":"alpha"}', b'  {"hold": true}  ',
    b'{"channel": "BETA"}', b'{"auto": 2}', b'{"channel":"beta","auto":[1]}', b'{"channel":"beta","x":"\xff"}',
    b'{"hold": false, "auto": true, "x": {"y": [1, 2]}}',
    b'{"target":"v1.3.2-beta.3"}', b'{"target":"v1.3.2-beta.3 "}', b'{"target":"v\xd9\xa1.3.2"}',
    b'{"target":["v1.3.2"]}', b'{"target":"v1.3.2-rc.1"}', b'{"target":"v' + b"1" * 40 + b'.0.0"}',
    b'{"policy":{"security":"test","features":"direct"}}', b'{"policy":{"security":"TEST"}}',
    b'{"policy":{"security":["test"]}}', b'{"policy":"test"}', b'{"policy":null}', b'{"policy":{"features":{"a":1}}}',
]


@pytest.mark.parametrize("data", AUFTRAEGE)
def test_auftrag_der_app(data):
    """Wie Python unter `en_US.UTF-8` (streng). Unter `C.UTF-8` las Python Bytes ausserhalb von UTF-8
    weiter - das Programm nimmt dann wie unter strenger Locale die Vorgaben."""
    rust = tool("request", stdin=data)
    assert (rust.returncode, rust.stdout) == (0, auftrag_python(data, "en_US.UTF-8"))
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return
    assert rust.stdout == auftrag_python(data, "C.UTF-8")


def test_auftrag_zufaellig():
    zufall = random.Random(1312)
    werte = ["alpha", "beta", "release", "gold", True, False, 1, 0, 1.0, 0.0, 2, None, "", [1], {"a": 1},
             "v1.3.2", "v1.3.2-beta.3", "direct", "test", {"security": "test", "features": "direct"},
             {"security": [1], "features": "test"}]
    for _ in range(200):
        d = {k: zufall.choice(werte)
             for k in zufall.sample(["channel", "auto", "hold", "x", "target", "policy"], zufall.randint(0, 6))}
        data = json.dumps(d).encode()
        if zufall.random() < 0.2:
            data = data[: zufall.randint(0, len(data))]
        assert tool("request", stdin=data).stdout == auftrag_python(data), data


def test_auftrag_hoechstens_4096_bytes():
    gross = b'{"channel":"beta","x":"' + b"a" * 5000 + b'"}'
    assert tool("request", stdin=gross).returncode != 0


@pytest.mark.parametrize("inhalt", [
    None, "", "kaputt", "[]", '{"state":"failed","target":"v1.3.0"}', '{"state":"done","target":"v1.3.0"}',
    '{"state":"failed"}', '{"state":"failed","target":"v1.3.0-beta.2","x":1}',
])
def test_letzter_fehlschlag(tmp_path, inhalt):
    datei = tmp_path / "status.json"
    if inhalt is not None:
        datei.write_text(inhalt, encoding="utf-8")
    python = subprocess.run([sys.executable, "-I", "-c", FEHLSCHLAG, str(datei)], capture_output=True)
    rust = tool("failed-target", str(datei))
    assert rust.returncode == 0
    if python.returncode == 0:
        assert rust.stdout == python.stdout
    else:
        # Python brach bei einem Stand ab, der kein Objekt ist (mit `set -e` das ganze Update).
        assert inhalt == "[]" and rust.stdout == b"\n"


@pytest.mark.parametrize("felder", [
    ["running", "Lade v1.3.0", "beta", "v1.2.0", "v1.3.0", "request", "0"],
    ["failed", "Größe \"x\" - \\ ✓\nzweite Zeile", "", "", "", "auto", "1"],
    ["done", "", "alpha", "v1.3.0-alpha.1", "v1.3.0-alpha.2", "manual", "x"],
])
def test_stand_fuer_die_app(tmp_path, felder):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    subprocess.run([sys.executable, "-I", "-", str(a), *felder], input=STAND.encode(), check=True)
    lauf = tool("status", str(b), *felder)
    assert lauf.returncode == 0
    python, rust = json.loads(a.read_text()), json.loads(b.read_text())
    zeit = r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00$"
    assert re.match(zeit, python.pop("at")) and re.match(zeit, rust.pop("at"))
    assert rust == python
    assert (b.stat().st_mode & 0o777) == 0o640 and not (tmp_path / "b.json.neu").exists()


def test_falscher_aufruf():
    for args in [[], ["gibtsnicht"], ["status", "nur-eins"], ["channels"]]:
        assert tool(*args).returncode == 2
    assert tool("version").stdout.decode().strip() == "0.1.0"


# --- Auswahl in update.sh ------------------------------------------------------------------------

AUSWAHL = UPDATE_SH[UPDATE_SH.index('TOOL=""\n'):UPDATE_SH.index("channels() {")]
AUSWAHL += UPDATE_SH[UPDATE_SH.index("channels() {"):UPDATE_SH.index("\n", UPDATE_SH.index("channels() {")) + 1]


def _auswahl(tmp_path, *, root_eigen=True, native="", antwortet=True):
    """Fuehrt die Auswahl aus update.sh aus; `channels` fragt danach das Programm oder Python."""
    import os

    lib = tmp_path / "lib"
    lib.mkdir()
    programm = lib / "modulstack-update-tool"
    version = "echo 0.1.0" if antwortet else "exit 1"
    programm.write_text(f'#!/bin/sh\nif [ "$1" = version ]; then {version}; fi\n[ "$1" = channels ] && echo RUST\ntrue\n')
    programm.chmod(0o755)
    (lib / "channels.py").write_text("print('PYTHON')\n")
    harness = (
        f'LIB="{lib}"\n'
        f'root_owned() {{ {"return 0" if root_eigen else "return 1"}; }}\n'
        f'get_env() {{ echo "{native}"; }}\n'
        + AUSWAHL
        + 'channels latest beta\n'
    )
    return subprocess.run(["bash", "-c", harness], capture_output=True, text=True,
                          env={"PATH": os.environ["PATH"]}).stdout.strip()


def test_update_sh_nimmt_das_programm(tmp_path):
    assert _auswahl(tmp_path) == "RUST"


@pytest.mark.parametrize("fall", [{"root_eigen": False}, {"native": "0"}, {"antwortet": False}])
def test_update_sh_faellt_auf_python_zurueck(tmp_path, fall):
    assert _auswahl(tmp_path, **fall) == "PYTHON"


INSTALL_SH = (ROOT / "core" / "deploy" / "linux" / "install.sh").read_text(encoding="utf-8")


def _installieren(tmp_path, arch: str, antwortet: bool = True):
    """`install_update_tool` aus install.sh - `install` legt nur eine Kopie an (kein root im Test)."""
    import os

    start = INSTALL_SH.index("install_update_tool() {")
    funktion = INSTALL_SH[start:INSTALL_SH.index("\n}\n", start) + 3]
    paket, lib = tmp_path / "pkg", tmp_path / "lib"
    (paket / "native").mkdir(parents=True)
    lib.mkdir()
    for name in ("x86_64", "aarch64"):
        datei = paket / "native" / f"modulstack-update-tool-{name}"
        datei.write_text(f'#!/bin/sh\necho {name}\n{"" if antwortet else "exit 1"}\n')
        datei.chmod(0o755)
    harness = (
        "set -euo pipefail\n"
        'm() { printf "%s" "$1"; }\n'
        f'uname() {{ echo "{arch}"; }}\n'
        'install() { cp "$7" "$8"; }\n'
        + funktion
        + f'install_update_tool "{paket}" "{lib}"\necho FERTIG\n'
    )
    lauf = subprocess.run(["bash", "-c", harness], capture_output=True, text=True, env={"PATH": os.environ["PATH"]})
    ziel = lib / "modulstack-update-tool"
    return lauf, (ziel.read_text().split("\n")[1] if ziel.exists() else None)


@pytest.mark.parametrize("arch,erwartet", [("x86_64", "echo x86_64"), ("aarch64", "echo aarch64"),
                                           ("arm64", "echo aarch64"), ("riscv64", None)])
def test_install_sh_nimmt_das_programm_der_architektur(tmp_path, arch, erwartet):
    lauf, inhalt = _installieren(tmp_path, arch)
    assert lauf.returncode == 0 and "FERTIG" in lauf.stdout and inhalt == erwartet


def test_install_sh_entfernt_ein_programm_das_nicht_laeuft(tmp_path):
    lauf, inhalt = _installieren(tmp_path, "x86_64", antwortet=False)
    assert lauf.returncode == 0 and inhalt is None and "Python" in lauf.stderr


def test_vier_straenge_und_alter_name_gleich():
    """Alpha, Beta, Business, Community (seit 7.11.2026) und der alte Name `release` - in Rust wie Python."""
    text = "v1.2.0\nv1.3.0-beta.4\nv1.3.0-alpha.7\nv1.2.9\n"
    erwartet = {"alpha": "v1.3.0-beta.4", "beta": "v1.3.0-beta.4", "business": "v1.2.9", "community": "v1.2.9",
                "release": "v1.2.9"}
    for kanal, version in erwartet.items():
        assert channels.latest(text.splitlines(), kanal) == version
        assert tool("channels", "latest", kanal, stdin=text.encode()).stdout == f"{version}\n".encode()
    assert channels.stage_for("business") == "release" and channels.stage_for("beta") == "beta"
    assert channels.channel_name("release") == "community" and channels.channel_name("beta") == "beta"
    assert channels.channel_name("gold") is None and channels.stage_for("gold") is None
