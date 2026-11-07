"""
Das Add-on fuer Libre Workspace (`build_addon.py`): Aufbau des Pakets, Konfiguration, Skripte.

Gebaut wird hier mit Platzhaltern statt Bundle und Oberflaeche - das echte Paket und die echte
Installation prueft der Ende-zu-Ende-Test in OrbStack (`test/e2e-orbstack.sh`).
"""

import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("build_addon", HERE / "build_addon.py")
build_addon = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build_addon)

PREFIX = "./usr/lib/libre-workspace/modules/websuite/"


@pytest.fixture(scope="module")
def deb(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("addon")
    bundle = tmp / "websuite.bundle"
    bundle.write_bytes(b"bundle")
    prebuilt = tmp / "websuite-prebuilt.tar.gz"
    prebuilt.write_bytes(b"prebuilt")
    return build_addon.build_deb(tmp / "out", "0.8.1+42", {"websuite.bundle": bundle, "websuite-prebuilt.tar.gz": prebuilt})


@pytest.fixture(scope="module")
def members(deb):
    return build_addon.read_ar(deb)


def test_name_und_aufbau_wie_dpkg_es_will(deb, members):
    assert deb.name == "libre-workspace-module-websuite_0.8.1+42_all.deb"
    assert list(members) == ["debian-binary", "control.tar.gz", "data.tar.gz"]
    assert members["debian-binary"] == b"2.0\n"


def test_zip_zum_hochladen_enthaelt_nur_das_paket(deb):
    """Libre Workspace packt eine hochgeladene ZIP aus und installiert jedes .deb darin mit apt."""
    import zipfile

    archive = build_addon.build_zip(deb)
    assert archive.name == "websuite-libre-workspace-addon_0.8.1+42.zip"
    with zipfile.ZipFile(archive) as z:
        assert z.namelist() == [deb.name]
        assert z.read(deb.name) == deb.read_bytes()


def test_control(members):
    control = build_addon.gunzip_tar(members["control.tar.gz"])
    text = control.extractfile("./control").read().decode()
    felder = dict(line.split(": ", 1) for line in text.splitlines() if line and not line.startswith(" "))
    assert felder["Package"] == "libre-workspace-module-websuite"
    assert felder["Version"] == "0.8.1+42"
    assert felder["Architecture"] == "all"
    assert "libre-workspace-portal" in felder["Depends"] and "git" in felder["Depends"]
    for hook in ("./postinst", "./postrm"):
        assert control.getmember(hook).mode == 0o755


def test_inhalt_rechte_und_besitzer(members):
    data = build_addon.gunzip_tar(members["data.tar.gz"])
    names = {m.name: m for m in data.getmembers()}
    for datei in ("websuite.conf", "websuite.png", "dashboard_card.py", "LICENSE", "payload/websuite.bundle", "payload/websuite-prebuilt.tar.gz"):
        assert names[PREFIX + datei].mode == 0o644, datei
    for script in build_addon.SCRIPTS:
        assert names[PREFIX + script].mode == 0o755, script
    assert all(m.uid == 0 and m.gid == 0 and m.uname == "root" for m in names.values())
    # Dateien nur im Ordner des Add-ons, nichts anderes im System.
    dateien = [m.name for m in data.getmembers() if m.isfile()]
    assert dateien and all(n.startswith(PREFIX) for n in dateien)


def test_konfiguration_hat_die_pflichtfelder():
    conf = dict(
        line.split("=", 1) for line in (HERE / "websuite" / "websuite.conf").read_text().splitlines() if "=" in line
    )
    conf = {k: v.strip('"') for k, v in conf.items()}
    assert conf["id"] == "websuite" and conf["name"] == "WebSuite" and conf["url"] == "websuite"
    for feld in ("description", "author", "root_disk_space_mb", "ram_mb", "disable_iframe"):
        assert feld in conf, feld
    assert int(conf["ram_mb"]) >= 1024 and int(conf["root_disk_space_mb"]) >= 3000


@pytest.mark.parametrize("datei", [*(f"websuite/{s}" for s in build_addon.SCRIPTS), "debian/postinst", "debian/postrm"])
def test_skripte_sind_gueltiges_bash(datei):
    assert subprocess.run(["bash", "-n", str(HERE / datei)]).returncode == 0


def test_postinst_reiht_nur_ein_und_fuehrt_die_einrichtung_nicht_selbst_aus():
    """Die Einrichtung ruft apt-get auf - im postinst hielte apt seine Sperre."""
    postinst = (HERE / "debian" / "postinst").read_text()
    assert "unix.setup_module('websuite')" in postinst
    assert "setup_websuite.sh" not in postinst
    assert "setup-modulstack" not in postinst


def test_einrichtung_nimmt_alles_aus_dem_paket_und_meldet_sich_installiert():
    setup = (HERE / "websuite" / "setup_websuite.sh").read_text()
    code = "\n".join(z for z in setup.splitlines() if not z.lstrip().startswith("#"))
    assert '--source "$PAYLOAD/websuite.bundle"' in setup and '--prebuilt "$WORK/prebuilt"' in setup
    assert "forgejo" not in code.lower() and "WEBSUITE_TOKEN" not in code
    # Erst nach erfolgreicher Einrichtung als installiert gelten (`set -e` bricht vorher ab).
    assert "set -euo pipefail" in setup
    assert setup.index("setup-modulstack") < setup.index("mkdir -p /root/websuite")


def test_nachts_ohne_installation_nichts_tun(tmp_path):
    """update_everything.sh ruft jedes Add-on, auch nicht installierte, ohne dessen Ordner als Arbeitsverzeichnis."""
    lauf = subprocess.run(["bash", str(HERE / "websuite" / "update_websuite.sh")], cwd=tmp_path)
    assert lauf.returncode == 0


def test_deinstallieren_raeumt_auf():
    remove = (HERE / "websuite" / "remove_websuite.sh").read_text()
    assert "remove-modulstack" in remove and "--purge" not in remove.split("\n\n", 1)[1]
    assert 'libre-workspace-remove-oidc-client "WebSuite"' in remove
    assert "rm -rf /root/websuite" in remove


def test_remove_modulstack_nimmt_die_erweiterung_mit():
    """Die Erweiterung laeuft als root - ohne WebSuite darf sie nicht weiterlaufen."""
    remove = (HERE.parent / "server" / "bin" / "remove-modulstack").read_text()
    assert "systemctl disable --now libreworkspace-modulstack-ext.service" in remove
    assert "rm -rf /usr/lib/libre-workspace-modulstack" in remove


def _docker_bereit() -> bool:
    return shutil.which("docker") is not None and subprocess.run(
        ["docker", "info"], capture_output=True).returncode == 0


@pytest.mark.skipif(not _docker_bereit(), reason="Docker laeuft nicht")
def test_dpkg_liest_das_paket(deb):
    """Das selbst geschriebene ar/tar ist ein gueltiges Debian-Paket - geprueft mit dpkg-deb."""
    lauf = subprocess.run(
        ["docker", "run", "--rm", "-v", f"{deb.parent}:/p:ro", "debian:trixie-slim", "sh", "-c",
         f"dpkg-deb --info /p/{deb.name} && dpkg-deb --contents /p/{deb.name} && dpkg-deb --field /p/{deb.name} Version"],
        capture_output=True, text=True)
    assert lauf.returncode == 0, lauf.stderr
    assert "libre-workspace-module-websuite" in lauf.stdout
    assert "./usr/lib/libre-workspace/modules/websuite/setup_websuite.sh" in lauf.stdout
    assert lauf.stdout.strip().endswith("0.8.1+42")
