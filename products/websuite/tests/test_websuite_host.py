"""websuite-host: Eingaben werden als ganzer Wert geprueft, bevor sie in eine Konfiguration gehen.

Die Funktionen laufen ohne root und ohne etwas zu aendern: `fail`, `need_debian` und `apt-get` sind
Attrappen, die mit eigenem Code enden - so zeigt der Code, ob die Pruefung durchliess.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "docker" / "host" / "websuite-host"
pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="ohne bash")

#: Endcodes der Attrappen: 1 abgelehnt, 3 bis need_debian gekommen, 4 bis apt-get gekommen.
STUBS = """
fail() { echo "FAIL: $*"; exit 1; }
say() { :; }
need_debian() { exit 3; }
apt-get() { exit 4; }
"""


def function(name: str) -> str:
    """Vom Kopf der Funktion bis zur naechsten Funktion, Variablen oder Trennlinie - ein `}` am Zeilenanfang
    steht auch in den Heredocs (Konfiguration von rsyslog)."""
    text = SCRIPT.read_text(encoding="utf-8")
    found = re.search(rf"^{re.escape(name)}\(\) \{{\n.*?(?=^(?:\w+\(\) \{{|# -{{5}}|[A-Z_]+=|cmd=))", text, re.S | re.M)
    assert found, name
    return found.group(0)


def run(names, call: str, cockpit_debian=False) -> int:
    stubs = STUBS.replace("need_debian() { exit 3; }", "need_debian() { :; }") if cockpit_debian else STUBS
    script = "set -euo pipefail\n" + stubs + "".join(function(n) for n in names) + call + "\n"
    return subprocess.run(["bash", "-c", script], capture_output=True, timeout=30, check=False).returncode


def test_valid_prueft_den_ganzen_wert():
    base = function("valid")
    for value, ok in (("log.example.org:6514", True), ("x\nlog.example.org:6514", False),
                      ("log.example.org:6514\nx", False), ("log.example.org:6514\r", False), ("", False)):
        code = subprocess.run(["bash", "-c", base + 'valid "^[a-z.]+:[0-9]+$" "$1"', "_", value],
                              capture_output=True, timeout=30, check=False).returncode
        assert (code == 0) is ok, repr(value)


def test_weiterleiten_lehnt_zeilenumbruch_ab():
    names = ["valid", "weiterleiten"]
    ok = "weiterleiten log.example.org:6514 /ca /cert /key '' '' 2048"
    assert run(names, ok) == 3
    for bad in ("$'x\\nlog.example.org:6514' /ca /cert /key '' '' 2048",
                "log.example.org:6514 /ca /cert /key $'log.example.org\\n\" ruleset=x' '' 2048",
                "log.example.org:6514 /ca /cert /key '' $'SHA256:x\\n' 2048",
                "log.example.org:6514 /ca /cert /key '' '' $'2048\\n9'",
                "10.0.0.5:6514 /ca /cert /key '' '' 2048",
                "log.example.org:99999 /ca /cert /key '' '' 2048",
                "log.example.org:6514 '' /cert /key '' '' 2048"):
        assert run(names, f"weiterleiten {bad}") == 1, bad
    assert run(names, "weiterleiten 10.0.0.5:6514 /ca /cert /key log.example.org '' 2048") == 3


def test_cockpit_und_protokoll_lehnen_zeilenumbruch_ab():
    assert run(["valid", "cockpit"], "cockpit --adresse https://cockpit.example.org", cockpit_debian=True) == 4
    assert run(["valid", "cockpit"], "cockpit --adresse $'https://cockpit.example.org\\nOrigins = *'",
               cockpit_debian=True) == 1
    assert run(["valid", "cockpit"], "cockpit --adresse https://c.example.org --netze $'10.0.0.0/8\\n0.0.0.0/0 x'",
               cockpit_debian=True) == 1
    names = ["valid", "protokoll"]
    assert run(names, "PROTO_CONF=/dev/null; protokoll --tage 90") == 3
    assert run(names, "protokoll --tage $'90\\n5'") == 1
    assert run(names, "protokoll --tage") == 1


def test_keine_pruefung_mehr_mit_grep_auf_einem_wert():
    text = SCRIPT.read_text(encoding="utf-8")
    assert not re.search(r"printf '%s' \"\$\w+\" \| grep -Eq", text)
