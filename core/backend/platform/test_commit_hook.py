"""
Der Haken vor jedem Commit (`.githooks/pre-commit`): Geheimnisse und Daten kommen nicht ins Repository.

Jeder Fall in einem Wegwerf-Repository: Datei vormerken, Haken ausfuehren. gitleaks wird hier nicht
gebraucht - die Muster im Haken muessen allein reichen (PATH ohne gitleaks).
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).resolve().parents[3] / ".githooks" / "pre-commit"
ROOT = HOOK.parents[1]


@pytest.fixture
def repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return tmp_path


def lauf(repo: Path, dateien: dict[str, str]):
    for name, inhalt in dateien.items():
        pfad = repo / name
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(inhalt)
        subprocess.run(["git", "-C", str(repo), "add", "-f", name], check=True)
    # Ohne gitleaks im Pfad: nur die eigenen Muster des Hakens.
    pfad = ":".join(p for p in os.environ["PATH"].split(":") if not (Path(p) / "gitleaks").exists())
    return subprocess.run(["bash", str(HOOK)], cwd=repo, capture_output=True, text=True, env={**os.environ, "PATH": pfad})


@pytest.mark.parametrize("name", [
    ".env", "products/websuite/docker/.env", ".env.local", "core/data/db.sqlite3", "x/db.sqlite", "dump.db",
    "server.key", "cert.pem", "id_rsa", "id_ed25519.pub", "core/data/secret", "data/edition.json",
    "edition.json", "tresor.kdbx", ".netrc",
])
def test_verbotene_dateien(repo, name):
    ergebnis = lauf(repo, {name: "x\n"})
    assert ergebnis.returncode == 1, name
    assert "gehoert nicht ins Repository" in ergebnis.stderr


@pytest.mark.parametrize("name", [".env.example", "products/websuite/docker/.env.example", "README.md",
                                  "core/backend/platform/edition.py", "docs/data.md", "keyboard.ts"])
def test_erlaubte_dateien(repo, name):
    assert lauf(repo, {name: "harmlos\n"}).returncode == 0, name


@pytest.mark.parametrize("zeile", [
    "-----BEGIN OPENSSH PRIVATE KEY-----",  # gitleaks:allow - Testfall
    "-----BEGIN RSA PRIVATE KEY-----",  # gitleaks:allow - Testfall
    "KEY=AKIA" + "ABCDEFGHIJKLMNOP",
    "token = 'ghp_" + "a" * 36 + "'",
    "ANTHROPIC=sk-ant-" + "a1" * 15,
    "SLACK=xoxb-" + "1234567890-abc",
    "LICENSE=wsb1." + "A" * 30 + "." + "B" * 60,
])
def test_geheimnisse_in_neuen_zeilen(repo, zeile):
    ergebnis = lauf(repo, {"config.py": f"x = 1\n{zeile}\n"})
    assert ergebnis.returncode == 1, zeile
    assert "Geheimnis" in ergebnis.stderr
    # Das Geheimnis wird nicht noch einmal ganz ausgegeben.
    assert zeile not in ergebnis.stderr or len(zeile) <= 40


def test_markiertes_testbeispiel_ist_erlaubt(repo):
    zeile = 'lines = ["-----BEGIN RSA PRIVATE KEY-----", "MIIEabc"]  # gitleaks:allow - Testbeispiel'
    assert lauf(repo, {"test_x.py": zeile + "\n"}).returncode == 0


def test_eingeschaltet_ueber_npm_install():
    import json

    prepare = json.loads((ROOT / "package.json").read_text())["scripts"]["prepare"]
    assert "git config core.hooksPath .githooks" in prepare
    assert os.access(HOOK, os.X_OK)


@pytest.mark.parametrize("mit_git", [True, False])
def test_prepare_scheitert_nie(tmp_path, mit_git):
    """`npm ci` fuehrt prepare ueberall aus - auch im Docker-Bau ohne git und ausserhalb eines Repositorys."""
    import json

    prepare = json.loads((ROOT / "package.json").read_text())["scripts"]["prepare"]
    pfad = os.environ["PATH"] if mit_git else str(tmp_path / "leer")
    (tmp_path / "leer").mkdir(exist_ok=True)
    lauf = subprocess.run(["/bin/sh", "-c", prepare], cwd=tmp_path, capture_output=True, text=True, env={"PATH": pfad})
    assert lauf.returncode == 0, lauf.stderr


@pytest.mark.skipif(shutil.which("git") is None, reason="git fehlt")
def test_das_repository_selbst_ist_sauber():
    """Kein versionierter Pfad, den der Haken heute sperren wuerde (ausser markierten Beispielen)."""
    import re

    text = HOOK.read_text()
    verboten = re.search(r"VERBOTEN='([^']+)'", text).group(1)
    erlaubt = re.search(r"ERLAUBT='([^']+)'", text).group(1)
    dateien = subprocess.run(["git", "-C", str(ROOT), "ls-files"], capture_output=True, text=True).stdout.split("\n")
    treffer = [d for d in dateien if d and re.search(verboten, d) and not re.search(erlaubt, d)]
    assert treffer == []
