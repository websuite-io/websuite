"""
Sprache der Skripte im Terminal (Core 1.3, „Installation im Terminal auf Englisch“).

Laeuft ohne root: jedes Skript prueft die Sprache vor allem anderen und meldet dann, dass es root
braucht - in der gewaehlten Sprache. Faellt dabei etwas aus (etwa `pipefail` beim Lesen einer
fehlenden Einstellungsdatei), endet das Skript stumm - genau das prueft dieser Test.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
#: Die Skripte des Core; die von WebSuite (`get.sh`, Libre Workspace) prueft
#: `products/websuite/tests/test_websuite_lang.py` mit denselben Regeln.
SCRIPTS = [
    "core/deploy/linux/install.sh",
    "core/deploy/linux/update.sh",
    "core/deploy/linux/uninstall.sh",
]

pytestmark = pytest.mark.skipif(os.geteuid() == 0 or not shutil.which("bash"), reason="braucht bash und kein root")


def _run(script: str, *args: str, lang: str = "", **env: str) -> str:
    clean = {"PATH": os.environ["PATH"], "HOME": os.environ.get("HOME", "/tmp")}
    if lang:
        clean["LANG"] = lang
    result = subprocess.run(["bash", str(ROOT / script), *args], capture_output=True, text=True,
                            env={**clean, **env}, timeout=30)
    return result.stdout + result.stderr


@pytest.mark.parametrize("script", SCRIPTS)
def test_englisch_ohne_angabe(script):
    out = _run(script)
    assert ("root" in out or "sudo" in out) and "itte" not in out, out


@pytest.mark.parametrize("script", SCRIPTS)
def test_deutsch_aus_der_shell_und_mit_lang(script):
    assert "itte" in _run(script, lang="de_DE.UTF-8")
    assert "itte" in _run(script, "--lang", "de", lang="en_US.UTF-8")
    assert "itte" not in _run(script, "--lang", "en", lang="de_DE.UTF-8")


def test_weitergereicht_ueber_die_umgebung():
    assert "itte" in _run("core/deploy/linux/install.sh", lang="en_US.UTF-8", MODULSTACK_LANG="de")
