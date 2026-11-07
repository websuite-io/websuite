"""
Betrieb ohne sudo und gehaertet (Sicherheits-Review vom 22.10.2026).

Die Dienste starten nach einer Modul-Installation ueber eine Auftragsdatei neu, nicht mit sudo;
dadurch laufen sie mit NoNewPrivileges und einer schreibgeschuetzten Umgebung. Geprueft im
Container mit systemd (siehe `docs/backend/betrieb.md`); hier, dass die Skripte es so einrichten.
"""

from pathlib import Path

LINUX = Path(__file__).resolve().parents[2] / "deploy" / "linux"


def test_keine_sudo_regel_fuer_den_dienst():
    install = (LINUX / "install.sh").read_text()
    assert "NOPASSWD" not in install and "MODULSTACK_RESTART_CMD=\"sudo" not in install
    assert 'MODULSTACK_RESTART_FILE="$DATA/restart-request"' in install


def test_setup_units_haertet_und_raeumt_alte_regel_weg():
    update = (LINUX / "update.sh").read_text()
    for option in ("NoNewPrivileges=yes", "ProtectSystem=strict", "ReadWritePaths=$APP $HOME_DIR", "PrivateTmp=yes",
                   "RestrictSUIDSGID=yes", "ProtectHome=yes"):
        assert option in update, option
    assert "PathChanged=$DATA/restart-request" in update
    assert "rm -f /etc/sudoers.d/modulstack" in update
    assert "modulstack-restart.path" in update


def test_dienste_selbst_ohne_sudo():
    for unit in ("modulstack.service", "modulstack-schedules.service"):
        assert "sudo" not in (LINUX / unit).read_text()


def test_kern_wartet_nur_nachts_auf_module():
    """`hold` aus update.json haelt nur das naechtliche Update an - „Jetzt aktualisieren“ geht weiter."""
    update = (LINUX / "update.sh").read_text()
    assert 'h = "1" if d.get("hold") is True else "0"' in update
    assert '[ "$TRIGGER" = auto ] && [ "${WANT_HOLD:-0}" = 1 ]' in update


def test_kern_update_behaelt_die_module_aus_dem_store():
    """Checkout erzwungen, Pakete als Dienst-Benutzer zurueck, mit ihnen neu gebaut - auch im Rueckweg."""
    update = (LINUX / "update.sh").read_text()
    assert 'ugit checkout --quiet --force "$BRANCH"' in update
    assert 'run_as "$APP/.venv/bin/python" -m core.backend.installer.kept restore "$APP" "$DATA"' in update
    assert '[ "$MODE" = channel ] && [ -n "$RESTORED" ]' in update
    assert update.count("restore_kept >/dev/null || true") == 2


def _schluesselblock() -> str:
    """Der Teil von `install.sh`, der den Business-Schluessel in die Einstellungsdatei schreibt."""
    install = (LINUX / "install.sh").read_text()
    start = install.index("# Der Business-Schluessel (MODULSTACK_LICENSE_KEY)")
    return install[start:install.index('chown root:"$USER_NAME" "$ENVFILE"', start)]


def _lauf(tmp_path, vorher: str, key: str):
    import os
    import subprocess

    env = tmp_path / "modulstack.env"
    env.write_text(vorher)
    # Der Schluessel kommt nur ueber die Umgebung ins Skript, nie in dessen Text - sonst wuerde ein
    # Beispiel mit Shell-Zeichen im Test selbst ausgefuehrt.
    skript = (
        "set -euo pipefail\n"
        f'ENVFILE="{env}"; LICENSE_KEY="$TEST_KEY"\n'
        'm() { printf "%s" "$1"; }\n'
        'fail() { echo "ABBRUCH: $*" >&2; exit 1; }\n'
        + _schluesselblock()
    )
    # `sed -i` ohne Endung gibt es nur bei GNU sed - die Skripte laufen auf Debian; auf macOS fehlt es.
    ergebnis = subprocess.run(["bash", "-c", skript], capture_output=True, text=True, env={"PATH": os.environ["PATH"], "TEST_KEY": key})
    return env.read_text(), ergebnis


def test_install_schluessel_wird_gesetzt_ersetzt_und_entfernt(tmp_path):
    import shutil
    import subprocess

    if subprocess.run(["sed", "--version"], capture_output=True).returncode != 0:
        import pytest

        pytest.skip("GNU sed noetig (`sed -i` ohne Endung)")
    assert shutil.which("bash")
    neu, lauf = _lauf(tmp_path, 'MODULSTACK_LANG="de"\n', "wsb1.abc.def")
    assert lauf.returncode == 0 and 'MODULSTACK_LICENSE_KEY="wsb1.abc.def"' in neu and 'MODULSTACK_LANG="de"' in neu
    assert "wsb1.abc.def" not in lauf.stdout + lauf.stderr  # nie ausgegeben

    ersetzt, _ = _lauf(tmp_path, neu, "wsb1.neu.neu")
    assert ersetzt.count("MODULSTACK_LICENSE_KEY=") == 1 and "wsb1.neu.neu" in ersetzt and "abc.def" not in ersetzt

    entfernt, _ = _lauf(tmp_path, ersetzt, "")
    assert "MODULSTACK_LICENSE_KEY" not in entfernt and 'MODULSTACK_LANG="de"' in entfernt

    unveraendert, _ = _lauf(tmp_path, ersetzt, "-")
    assert unveraendert == ersetzt


def test_install_schluessel_mit_sonderzeichen_wird_abgelehnt(tmp_path):
    import subprocess

    if subprocess.run(["sed", "--version"], capture_output=True).returncode != 0:
        import pytest

        pytest.skip("GNU sed noetig")
    neu, lauf = _lauf(tmp_path, "", 'x$(echo boese)y')
    assert lauf.returncode == 1 and "LICENSE_KEY" not in neu and "boese" not in lauf.stdout


def _install_native(skript: str) -> str:
    """Die Funktion `install_native` aus einem der Skripte."""
    text = (LINUX / skript).read_text()
    start = text.index("install_native() {")
    return text[start:text.index("\n}\n", start) + 3]


def _native_lauf(tmp_path, skript: str, arch: str, wheels: list[str], pip_scheitert: bool = False):
    import os
    import subprocess

    paket = tmp_path / "pkg"
    (paket / "native").mkdir(parents=True)
    for name in wheels:
        (paket / "native" / name).write_text("x")
    harness = (
        "set -euo pipefail\n"
        'APP=/opt/app\n'
        'm() { printf "%s" "$1"; }\n'
        f'uname() {{ echo "{arch}"; }}\n'
        # `as_user` gibt nur aus, was es taete - und scheitert auf Wunsch wie pip.
        f'as_user() {{ echo "PIP $*"; {"return 1" if pip_scheitert else "return 0"}; }}\n'
        + _install_native(skript)
        + f'install_native "{paket}"\necho FERTIG\n'
    )
    return subprocess.run(["bash", "-c", harness], capture_output=True, text=True, env={"PATH": os.environ["PATH"]})


WHEELS = [
    "modulstack_native-0.1.0-cp313-abi3-manylinux2014_x86_64.manylinux_2_17_x86_64.whl",
    "modulstack_native-0.1.0-cp313-abi3-manylinux2014_aarch64.manylinux_2_17_aarch64.whl",
]


import pytest  # noqa: E402


@pytest.mark.parametrize("skript", ["install.sh", "update.sh"])
@pytest.mark.parametrize("arch,erwartet", [("x86_64", "_x86_64.whl"), ("aarch64", "_aarch64.whl"), ("arm64", "_aarch64.whl")])
def test_rust_paket_passend_zur_architektur(tmp_path, skript, arch, erwartet):
    lauf = _native_lauf(tmp_path, skript, arch, WHEELS)
    assert lauf.returncode == 0 and "FERTIG" in lauf.stdout
    zeile = next(z for z in lauf.stdout.splitlines() if z.startswith("PIP "))
    assert "--no-deps" in zeile and zeile.endswith(erwartet)


@pytest.mark.parametrize("skript", ["install.sh", "update.sh"])
def test_ohne_paket_oder_mit_fehler_laeuft_es_weiter(tmp_path, skript):
    ohne = _native_lauf(tmp_path, skript, "x86_64", [])
    assert ohne.returncode == 0 and "PIP" not in ohne.stdout and "FERTIG" in ohne.stdout
    fremd = _native_lauf(tmp_path / "b", skript, "riscv64", WHEELS)
    assert fremd.returncode == 0 and "PIP" not in fremd.stdout
    kaputt = _native_lauf(tmp_path / "c", skript, "x86_64", WHEELS, pip_scheitert=True)
    assert kaputt.returncode == 0 and "FERTIG" in kaputt.stdout and "Python weiter" in kaputt.stderr


def _ufw_lauf(block: str, vorspann: str, aktiv: bool = True):
    """Fuehrt den Block mit einem Ersatz fuer ufw aus; dessen Aufrufe stehen danach in `stdout`."""
    import os
    import subprocess
    import tempfile

    with tempfile.NamedTemporaryFile("r", suffix=".log") as log:
        stub = (
            'ufw() { if [ "$1" = status ]; then '
            + ('printf "Status: active\\n\\n23817/tcp   ALLOW   Anywhere   # WebSuite\\n"' if aktiv else 'echo "Status: inactive"')
            + f'; else echo "UFW $*" >>"{log.name}"; fi; }}\n'
        )
        skript = "set -euo pipefail\nm() { printf '%s' \"$1\"; }\n" + stub + vorspann + block
        lauf = subprocess.run(["bash", "-c", skript], capture_output=True, text=True, env={"PATH": os.environ["PATH"]})
        lauf.stdout = log.read()
        return lauf


def _block(skript: str, start: str, ende: str) -> str:
    text = (LINUX / skript).read_text()
    a = text.index(start)
    return text[a:text.index(ende, a)]


def test_install_gibt_den_port_in_der_firewall_frei():
    block = _block("install.sh", "# Die Firewall: mit einer Adresse wie :23817", "# Das Update-Skript laeuft als root")
    frei = _ufw_lauf(block, 'ADDRESS=":23817"\n')
    assert frei.returncode == 0 and "UFW allow 23817/tcp comment WebSuite" in frei.stdout
    domain = _ufw_lauf(block, 'ADDRESS="websuite.example.org"\n')
    assert "UFW" not in domain.stdout
    aus = _ufw_lauf(block, 'ADDRESS=":23817"\n', aktiv=False)
    assert "UFW" not in aus.stdout


def test_uninstall_nimmt_die_regel_wieder_weg(tmp_path):
    env = tmp_path / "modulstack.env"
    env.write_text('MODULSTACK_PUBLIC_URL="https://192.168.1.5:23817"\n')
    block = _block("uninstall.sh", "# Die Firewall-Regel von install.sh", "rm -f /etc/systemd/system/modulstack.service").replace(
        "/etc/modulstack/modulstack.env", str(env))
    lauf = _ufw_lauf(block, "")
    assert lauf.returncode == 0 and "UFW delete allow 23817/tcp" in lauf.stdout
    env.write_text('MODULSTACK_PUBLIC_URL="https://websuite.example.org"\n')
    assert "UFW" not in _ufw_lauf(block, "").stdout


@pytest.mark.parametrize("skript", ["install.sh", "update.sh"])
@pytest.mark.parametrize("produkte,angabe,erwartet", [
    (["websuite"], "websuite", "products/websuite/mkdocs.yml"),
    (["websuite"], "", "products/websuite/mkdocs.yml"),
    (["websuite"], "modulstack_app", "products/websuite/mkdocs.yml"),
    (["a", "b"], "b", "products/b/mkdocs.yml"),
    (["a", "b"], "", "core/mkdocs.yml"),
    ([], "", "core/mkdocs.yml"),
])
def test_doku_konfiguration_des_produkts(tmp_path, skript, produkte, angabe, erwartet):
    """`docs_config`: die Doku des Produkts, ohne Angabe die des einzigen Produkts, sonst die des Core."""
    import os
    import subprocess

    for name in produkte:
        (tmp_path / "products" / name).mkdir(parents=True)
        (tmp_path / "products" / name / "mkdocs.yml").write_text("site_name: x\n")
    text = (LINUX / skript).read_text()
    start = text.index("docs_config() {")
    funktion = text[start:text.index("\n}\n", start) + 3]
    lauf = subprocess.run(["bash", "-c", f'set -euo pipefail\nAPP="{tmp_path}"\n{funktion}docs_config "{angabe}"\n'],
                          capture_output=True, text=True, env={"PATH": os.environ["PATH"]})
    assert lauf.returncode == 0 and lauf.stdout.strip() == erwartet
