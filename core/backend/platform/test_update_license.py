"""
Business-Updates ueber den Lizenzserver: der Client in `update.sh` (`LICENSE_CLIENT`), gegen einen kleinen
Lizenzserver auf dieser Maschine. Der Code wird aus `update.sh` gelesen, nicht abgeschrieben.

Geprueft: neueste Version, Paket und Bundle mit Pruefsumme, abgelehnter Schluessel (4), kein Lizenzweg (3 -
dann wie bisher aus dem Repository), falsche Pruefsumme und fremde Adresse (1), der Schluessel nie in den
Argumenten.
"""

import hashlib
import json
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
UPDATE_SH = (ROOT / "core" / "deploy" / "linux" / "update.sh").read_text(encoding="utf-8")
CLIENT = re.search(r"^LICENSE_CLIENT='\n(.*?)\n'\n", UPDATE_SH, re.S | re.M).group(1)

KEY = "wsb1.nutzdaten.signatur"
SERVER_ID = "a1b2c3d4-0000-4000-8000-000000000002"
FILES = {"websuite-prebuilt.tar.gz": b"paket-inhalt", "websuite.bundle": b"bundle-inhalt"}


@pytest.fixture
def lizenzserver():
    """Ein Lizenzserver: Version, Download-Adressen, Dateien. `zustand` steuert Fehler."""
    zustand = {"anfragen": [], "summe_falsch": False, "fremd": False, "status": 200}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _json(self, status, body):
            data = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            zustand["anfragen"].append(("GET", self.path, self.headers.get("Authorization")))
            if self.path == "/api/lizenzen/v1/channel/business/latest":
                if zustand["status"] != 200:
                    return self._json(zustand["status"], {"reason": "revoked"})
                ok = self.headers.get("Authorization") == f"Bearer {KEY}"
                return self._json(200 if ok else 401, {"version": "1.3.2-beta.1", "released": "x", "security": False})
            if self.path.startswith("/api/lizenzen/v1/channel/beta/latest?"):
                ok = self.headers.get("Authorization") == f"Bearer {KEY}"
                test = self.path.endswith(f"?server_id={SERVER_ID}")
                return self._json(200 if ok and test else 403 if ok else 401,
                                  {"version": "1.3.3-beta.4", "released": "x", "security": False})
            name = self.path.rsplit("/", 1)[-1]
            if self.path.startswith("/api/lizenzen/v1/download/") and name in FILES:
                self.send_response(200)
                self.send_header("Content-Length", str(len(FILES[name])))
                self.end_headers()
                self.wfile.write(FILES[name])
                return
            self._json(404, {})

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            zustand["anfragen"].append(("POST", self.path, body))
            if body.get("key") != KEY:
                return self._json(401, {"valid": False})
            name = "websuite-prebuilt.tar.gz" if body.get("kind") == "package" else "websuite.bundle"
            summe = hashlib.sha256(FILES[name]).hexdigest()
            host = "evil.example" if zustand["fremd"] else f"127.0.0.1:{server.server_port}"
            self._json(200, {"url": f"http://{host}/api/lizenzen/v1/download/{name}",
                             "sha256": "0" * 64 if zustand["summe_falsch"] else summe, "expires_in": 300,
                             "signature": zustand.get("signatur")})

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    zustand["url"] = f"http://127.0.0.1:{server.server_port}/api/lizenzen"
    yield zustand
    server.shutdown()


def client(tmp_path, *args, url="", key=KEY, im_ordner=True, server_id=SERVER_ID):
    data = tmp_path / "data"
    data.mkdir(exist_ok=True)
    if im_ordner and key:
        (data / "edition.json").write_text(json.dumps({"key": key, "server_id": server_id}), encoding="utf-8")
    env = {"MODULSTACK_LICENSE_URL": url, "MODULSTACK_DATA_DIR": str(data), "PATH": "/usr/bin:/bin"}
    if not im_ordner and key:
        env["MODULSTACK_LICENSE_KEY"] = key
    return subprocess.run([sys.executable, "-I", "-c", CLIENT, *args], capture_output=True, text=True, env=env,
                          cwd=tmp_path, timeout=60)


def test_neueste_business_version(tmp_path, lizenzserver):
    lauf = client(tmp_path, "latest", url=lizenzserver["url"])
    # Version und ob es ein Sicherheitsupdate ist.
    assert (lauf.returncode, lauf.stdout.strip()) == (0, "1.3.2-beta.1 0")
    assert lizenzserver["anfragen"][0][2] == f"Bearer {KEY}"


def test_was_der_testserver_hatte(tmp_path, lizenzserver):
    data = tmp_path / "data"
    data.mkdir()
    for inhalt, erwartet in [({"test_server": {"version": "1.3.2-beta.3"}}, "1.3.2-beta.3"),
                             ({"test_server": {"version": "1.3.2; boom"}}, ""), ({"test_server": "x"}, ""), ([], "")]:
        (data / "edition.json").write_text(json.dumps(inhalt), encoding="utf-8")
        lauf = subprocess.run([sys.executable, "-I", "-c", CLIENT, "tested"], capture_output=True, text=True,
                              env={"MODULSTACK_DATA_DIR": str(data), "PATH": "/usr/bin:/bin"}, timeout=60)
        assert (lauf.returncode, lauf.stdout.strip()) == (0, erwartet), inhalt


def test_schluessel_aus_der_einstellungsdatei(tmp_path, lizenzserver):
    assert client(tmp_path, "latest", url=lizenzserver["url"], im_ordner=False).returncode == 0


def test_paket_und_code_mit_pruefsumme(tmp_path, lizenzserver):
    ziel = tmp_path / "pkg"
    lauf = client(tmp_path, "download", "1.3.2-beta.1", str(ziel), url=lizenzserver["url"])
    assert lauf.returncode == 0, lauf.stderr
    assert {p.name: p.read_bytes() for p in ziel.iterdir()} == FILES
    arten = [a[2]["kind"] for a in lizenzserver["anfragen"] if a[0] == "POST"]
    assert arten == ["package", "source"]


def test_beta_mit_der_kennung_des_servers(tmp_path, lizenzserver):
    """Beta fragt mit der Kennung aus edition.json - der Lizenzserver gibt es nur dem gemeldeten Testserver."""
    lauf = client(tmp_path, "latest", "beta", url=lizenzserver["url"])
    assert (lauf.returncode, lauf.stdout.strip()) == (0, "1.3.3-beta.4 0")
    assert lizenzserver["anfragen"][-1][1].endswith(f"?server_id={SERVER_ID}")
    # Eine andere Kennung: abgelehnt (4); eine kaputte geht gar nicht erst mit.
    assert client(tmp_path, "latest", "beta", url=lizenzserver["url"], server_id="a1b2c3d4-fremd").returncode == 4
    assert client(tmp_path, "latest", "beta", url=lizenzserver["url"], server_id="x&key=1").returncode == 4
    assert lizenzserver["anfragen"][-1][1].endswith("?server_id=")
    # Alpha ist rein intern - der Lizenz-Client kennt es nicht.
    for kanal in ("alpha", "gold"):
        assert client(tmp_path, "latest", kanal, url=lizenzserver["url"]).returncode == 2


def test_download_nennt_die_kennung(tmp_path, lizenzserver):
    client(tmp_path, "download", "1.3.3-beta.4", str(tmp_path / "pkg"), url=lizenzserver["url"])
    assert {a[2]["server_id"] for a in lizenzserver["anfragen"] if a[0] == "POST"} == {SERVER_ID}


def test_falsche_pruefsumme_scheitert(tmp_path, lizenzserver):
    lizenzserver["summe_falsch"] = True
    lauf = client(tmp_path, "download", "1.3.2-beta.1", str(tmp_path / "pkg"), url=lizenzserver["url"])
    assert lauf.returncode == 1 and "Pruefsumme" in lauf.stderr


def test_fremde_adresse_gilt_nicht(tmp_path, lizenzserver):
    lizenzserver["fremd"] = True
    lauf = client(tmp_path, "download", "1.3.2-beta.1", str(tmp_path / "pkg"), url=lizenzserver["url"])
    assert lauf.returncode == 1 and "fremde Adresse" in lauf.stderr


@pytest.mark.parametrize("status", [401, 403])
def test_abgelehnt_ist_4(tmp_path, lizenzserver, status):
    lizenzserver["status"] = status
    assert client(tmp_path, "latest", url=lizenzserver["url"]).returncode == 4
    assert client(tmp_path, "latest", url=lizenzserver["url"], key="falsch").returncode in (4,)


@pytest.mark.parametrize("url,key", [("", KEY), ("https://lizenz.example/api/lizenzen", ""),
                                     ("http://lizenz.example/api/lizenzen", KEY)])
def test_ohne_lizenzweg_ist_3(tmp_path, url, key):
    """Keine Adresse, kein Schluessel, oder http zu einem fremden Rechner: dann wie bisher aus dem Repository."""
    assert client(tmp_path, "latest", url=url, key=key).returncode == 3


def test_nicht_erreichbar_ist_1(tmp_path):
    assert client(tmp_path, "latest", url="http://127.0.0.1:9/api/lizenzen").returncode == 1


def test_update_sh_holt_den_code_aus_dem_bundle():
    """Der Weg in update.sh: mit Lizenz kein Fetch aus dem Repository, der Tag kommt aus dem Bundle."""
    assert 'refs/snapshots/$TARGET:refs/tags/$TARGET' in UPDATE_SH
    assert '[ "${LICENSED:-0}" = 1 ] || ugit fetch --quiet --tags origin' in UPDATE_SH
    assert "license_client latest" in UPDATE_SH and 'license_client download "$LICENSED_VERSION" "$PKG"' in UPDATE_SH


def _suche(rc: int, version: str = "1.3.2-beta.1", channel: str = "business", trigger: str = "auto",
           want: str = "-", security: str = "0", policy: tuple[str, str] = ("-", "-"), tested: str = ""):
    """Der Abschnitt „Suche die neueste Version“ aus update.sh, mit Ersatz fuer Client, git und Stand."""
    import os

    start = UPDATE_SH.index("  LICENSED=0\n")
    ende = UPDATE_SH.index('\n  if ! channels newer "$TARGET" "$RUNNING"', start)
    harness = (
        "set -euo pipefail\n"
        f'CHANNEL="{channel}"\nRULE=beta\nTRIGGER="{trigger}"\nWANT_TARGET="{want}"\n'
        f'WANT_SECURITY="{policy[0]}"\nWANT_FEATURES="{policy[1]}"\n'
        'm() { printf "%s" "$1"; }\n'
        'status() { echo "STATUS $1: $2"; }\n'
        f'license_client() {{ [ "$1" = tested ] && {{ echo "{tested}"; return 0; }}; [ "$1 ${{2:-}}" = "latest $CHANNEL" ] || exit 9;'
        f' echo "{version} {security}"; return {rc}; }}\n'
        'ugit() { case "$1" in fetch) echo FETCH-ORIGIN ;; describe) echo v1.3.1 ;; tag) printf "v1.3.1\\nv1.3.3-beta.2\\n" ;;'
        ' rev-parse) [ "$3" = "refs/tags/v1.3.3-beta.2^{commit}" ] ;; esac; }\n'
        f'channels() {{ "{sys.executable}" -I "{ROOT / "core/backend/platform/channels.py"}" "$@"; }}\n'
        + UPDATE_SH[start:ende]
        + '\necho "TARGET=$TARGET LICENSED=$LICENSED RUNNING=$RUNNING"\n'
    )
    return subprocess.run(["bash", "-c", harness], capture_output=True, text=True, env={"PATH": os.environ["PATH"]})


def test_mit_lizenz_kommt_die_version_vom_lizenzserver():
    lauf = _suche(0)
    assert lauf.returncode == 0 and "FETCH-ORIGIN" not in lauf.stdout
    assert "TARGET=v1.3.2-beta.1 LICENSED=1 RUNNING=v1.3.1" in lauf.stdout


def test_ohne_lizenzweg_wie_bisher_aus_dem_repository():
    lauf = _suche(3)
    assert lauf.returncode == 0 and "FETCH-ORIGIN" in lauf.stdout and "LICENSED=0" in lauf.stdout


def test_community_fragt_den_lizenzserver_nie():
    lauf = _suche(0, channel="community")
    assert "LICENSED=0" in lauf.stdout and "FETCH-ORIGIN" in lauf.stdout


@pytest.mark.parametrize("rc,want,trigger,erwartet", [
    (0, "v1.3.2-beta.3", "request", "TARGET=v1.3.2-beta.3 LICENSED=1"),  # vom Testserver uebernehmen
    (0, "v1.3.2-beta.3", "auto", "TARGET=v1.3.2-beta.1 LICENSED=1"),     # nachts nie
    (0, "v1.3.1", "request", "TARGET=v1.3.2-beta.1 LICENSED=1"),         # aelter als der Kanal: nichts
    (0, "v1.3.2-alpha.9", "request", "TARGET=v1.3.2-beta.1 LICENSED=1"),  # Alpha nie
    (3, "v1.3.3-beta.2", "request", "TARGET=v1.3.3-beta.2 LICENSED=0"),  # ohne Lizenz: nur ein vorhandener Tag
    (3, "v1.3.9-beta.1", "request", "TARGET=v1.3.3-beta.2 LICENSED=0"),
])
def test_version_vom_testserver_uebernehmen(rc, want, trigger, erwartet):
    lauf = _suche(rc, trigger=trigger, want=want)
    assert lauf.returncode == 0, lauf.stderr
    assert erwartet in lauf.stdout


@pytest.mark.parametrize("security,policy,tested,channel,erwartet", [
    ("0", ("-", "-"), "", "business", "TARGET=v1.3.2 "),                         # Vorgabe: direkt
    ("0", ("direct", "test"), "", "business", "STATUS waiting: v1.3.2 wartet auf den Testserver"),
    ("1", ("direct", "test"), "", "business", "TARGET=v1.3.2 "),                 # Sicherheit direkt
    ("1", ("test", "direct"), "", "business", "STATUS waiting"),                 # Sicherheit erst ueber Test
    ("0", ("direct", "test"), "1.3.2", "business", "TARGET=v1.3.2 "),            # Test hatte sie
    ("0", ("direct", "test"), "1.3.3-beta.1", "business", "TARGET=v1.3.2 "),     # Test ist weiter
    ("0", ("direct", "test"), "1.3.1-beta.2", "business", "STATUS waiting"),     # Beta nicht nach Business
    ("0", ("direct", "test"), "1.3.2-beta.4", "beta", "TARGET=v1.3.2-beta.4 "),   # im Kanal Beta schon
])
def test_direkt_oder_ueber_den_testserver(security, policy, tested, channel, erwartet):
    lauf = _suche(0, version="1.3.2", channel=channel, security=security, policy=policy, tested=tested)
    if channel == "beta" and tested:
        # Der Kanal Beta nennt 1.3.2 als neueste; der Test hatte 1.3.2-beta.4 - aelter, aber neuer als die laufende.
        assert "TARGET=v1.3.2-beta.4" in lauf.stdout, lauf.stdout + lauf.stderr
        return
    assert erwartet in lauf.stdout, lauf.stdout + lauf.stderr


def test_aus_der_app_gilt_die_einstellung_nicht():
    lauf = _suche(0, version="1.3.2", trigger="request", policy=("test", "test"))
    assert "TARGET=v1.3.2 " in lauf.stdout


def test_beta_ueber_den_lizenzserver():
    lauf = _suche(0, version="1.3.3-beta.4", channel="beta")
    assert "TARGET=v1.3.3-beta.4 LICENSED=1" in lauf.stdout and "FETCH-ORIGIN" not in lauf.stdout


def test_alpha_fragt_den_lizenzserver_nie():
    """Alpha ist rein intern: immer aus dem Repository, auch mit Schluessel."""
    lauf = _suche(0, channel="alpha")
    assert "LICENSED=0" in lauf.stdout and "FETCH-ORIGIN" in lauf.stdout


def test_beta_abgelehnt_nennt_den_grund():
    lauf = _suche(4, channel="beta")
    assert lauf.returncode == 1 and "nur einem gemeldeten Server" in lauf.stdout and "FETCH-ORIGIN" not in lauf.stdout


@pytest.mark.parametrize("rc,text", [(4, "lehnt den Schluessel ab"), (1, "nicht erreichbar")])
def test_abgelehnt_oder_weg_bricht_ab_ohne_aenderung(rc, text):
    lauf = _suche(rc)
    assert lauf.returncode == 1 and "STATUS failed" in lauf.stdout and text in lauf.stdout
    assert "FETCH-ORIGIN" not in lauf.stdout


# --- Signierte Releases (Zweck websuite-release) ----------------------------------------------------

import os  # noqa: E402
import shutil  # noqa: E402
import tarfile  # noqa: E402

needs_ssh = pytest.mark.skipif(not shutil.which("ssh-keygen"), reason="ssh-keygen fehlt")


def _schluessel(ordner: Path, name: str) -> Path:
    key = ordner / name
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", name, "-f", str(key)], check=True)
    return key


def _signiere(key: Path, datei: Path, zweck: str = "websuite-release") -> Path:
    Path(f"{datei}.sig").unlink(missing_ok=True)
    subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", str(key), "-n", zweck, str(datei)], check=True,
                   capture_output=True)
    return Path(f"{datei}.sig")


def _vertraut(ordner: Path, key: Path, zwecke: str = "modulstack-katalog,websuite-release") -> Path:
    liste = ordner / "allowed_signers"
    liste.write_text(f'release namespaces="{zwecke}" {" ".join(key.with_suffix(".pub").read_text().split()[:2])}\n')
    return liste


def _pruefe(liste: Path, datei: Path, sig: Path) -> tuple[bool, bool]:
    """`signing_required` und `verify_release` aus update.sh - mit Ersatz fuer as_user und root_owned."""
    start = UPDATE_SH.index('TRUSTED="$LIB/allowed_signers"')
    ende = UPDATE_SH.index("\n}\n", UPDATE_SH.index("verify_release() {")) + 3
    harness = (f'root_owned() {{ return 0; }}\nas_user() {{ "$@"; }}\nLIB="{liste.parent}"\n' + UPDATE_SH[start:ende]
               + f'\nsigning_required && echo PFLICHT\nverify_release "{datei}" "{sig}" && echo GUELTIG\n')
    out = subprocess.run(["bash", "-c", harness], capture_output=True, text=True, env={"PATH": os.environ["PATH"]}).stdout
    return "PFLICHT" in out, "GUELTIG" in out


@needs_ssh
def test_signatur_des_herstellers_wird_geprueft(tmp_path):
    key, fremd = _schluessel(tmp_path, "release"), _schluessel(tmp_path, "fremd")
    liste = _vertraut(tmp_path, key)
    paket = tmp_path / "websuite-prebuilt.tar.gz"
    paket.write_bytes(b"paket")
    assert _pruefe(liste, paket, _signiere(key, paket)) == (True, True)
    paket.write_bytes(b"veraendert")
    assert _pruefe(liste, paket, Path(f"{paket}.sig")) == (True, False)
    paket.write_bytes(b"paket")
    assert _pruefe(liste, paket, _signiere(fremd, paket)) == (True, False)
    assert _pruefe(liste, paket, _signiere(key, paket, "anderer-zweck")) == (True, False)
    assert _pruefe(liste, paket, tmp_path / "fehlt.sig") == (True, False)


@needs_ssh
def test_ohne_schluessel_fuer_releases_keine_pflicht(tmp_path):
    key = _schluessel(tmp_path, "release")
    liste = _vertraut(tmp_path, key, "modulstack-katalog,websuite-release-alt")
    paket = tmp_path / "p"
    paket.write_bytes(b"x")
    assert _pruefe(liste, paket, _signiere(key, paket))[0] is False
    (tmp_path / "allowed_signers").write_text("# nur Kommentare\n")
    assert _pruefe(liste, paket, Path(f"{paket}.sig"))[0] is False


def test_der_lizenz_client_schreibt_die_signatur(tmp_path, lizenzserver, monkeypatch):
    signatur = "-----BEGIN SSH SIGNATURE-----\nABC\n-----END SSH SIGNATURE-----\n"
    lizenzserver["signatur"] = signatur
    ziel = tmp_path / "pkg"
    lauf = client(tmp_path, "download", "1.3.2-beta.1", str(ziel), url=lizenzserver["url"])
    assert lauf.returncode == 0, lauf.stderr
    assert (ziel / "websuite-prebuilt.tar.gz.sig").read_text() == signatur


@needs_ssh
def test_weg_ueber_das_repository_entpackt_nur_signiert(tmp_path):
    """Der Abschnitt aus update.sh, der Paket, Pruefsumme und Signatur laedt - gegen einen kleinen HTTP-Server."""
    import http.server

    key, fremd = _schluessel(tmp_path, "release"), _schluessel(tmp_path, "fremd")
    liste = _vertraut(tmp_path, key)
    web = tmp_path / "web" / "v1.3.2"
    web.mkdir(parents=True)
    quelle = tmp_path / "quelle" / "app"
    quelle.mkdir(parents=True)
    (quelle / "index.html").write_text("<html>")
    paket = web / "websuite-prebuilt.tar.gz"
    with tarfile.open(paket, "w:gz") as tar:
        tar.add(quelle, arcname="app")
    (web / "websuite-prebuilt.tar.gz.sha256").write_text(f"{hashlib.sha256(paket.read_bytes()).hexdigest()}  websuite-prebuilt.tar.gz\n")

    handler = lambda *a, **k: http.server.SimpleHTTPRequestHandler(*a, directory=str(tmp_path / "web"), **k)  # noqa: E731
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    server.RequestHandlerClass.log_message = lambda *a: None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    start = UPDATE_SH.index("<<'SH'\nset -euo pipefail\napp=") + len("<<'SH'\n")
    skript = UPDATE_SH[start:UPDATE_SH.index("\nSH\n", start)]

    def lauf(signierer):
        _signiere(signierer, paket)
        ziel = tmp_path / f"pkg-{signierer.name}"
        r = subprocess.run(["bash", "-s", "--", str(tmp_path), "v1.3.2", str(ziel), "websuite-prebuilt.tar.gz",
                            f"http://127.0.0.1:{server.server_port}", "1", str(liste)],
                           input=skript, capture_output=True, text=True, env={"PATH": os.environ["PATH"]})
        return r.returncode, (ziel / "x" / "app" / "index.html").exists()

    try:
        assert lauf(key) == (0, True)
        rc, entpackt = lauf(fremd)
        assert rc != 0 and not entpackt
    finally:
        server.shutdown()
