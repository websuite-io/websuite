"""
Sprache der Skripte von WebSuite im Terminal - dieselben Regeln wie fuer die des Core
(`core/deploy/test_lang.py`): Englisch ohne Angabe, Deutsch aus der Shell oder mit `--lang`.
"""

import os
import shutil

import pytest

from core.deploy.test_lang import _run

SCRIPTS = [
    "get.sh",
    "modules/libreworkspace/server/bin/setup-modulstack",
    "modules/libreworkspace/server/bin/remove-modulstack",
]

pytestmark = pytest.mark.skipif(os.geteuid() == 0 or not shutil.which("bash"), reason="braucht bash und kein root")


@pytest.mark.parametrize("script", SCRIPTS)
def test_englisch_ohne_angabe(script):
    out = _run(script)
    assert ("root" in out or "sudo" in out) and "itte" not in out, out


@pytest.mark.parametrize("script", SCRIPTS)
def test_deutsch_aus_der_shell_und_mit_lang(script):
    assert "itte" in _run(script, lang="de_DE.UTF-8")
    assert "itte" in _run(script, "--lang", "de", lang="en_US.UTF-8")
    assert "itte" not in _run(script, "--lang", "en", lang="de_DE.UTF-8")
