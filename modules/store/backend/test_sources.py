"""
Community-Quellen (Store 0.2, Core 1.3.9): Katalog-Adresse, Git-Repository, ZIP - und ihre Grenzen.

Jeder Test hier scheitert, wenn die Pruefung fehlt, die er nennt: Adresse ins eigene Netz,
Weiterleitung, Ausbruch aus dem Archiv, veraenderter Tag, fehlende Signatur, Name der WebSuite.
"""

import hashlib
import io
import json
import shutil
import socket
import subprocess
import zipfile

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.outbound import client as client_module
from core.backend.platform import modules_api
from modules.store.backend import sources

REPO = "https://code.example/anna/kunde"


def manifest(name="kunde", version="1.0.0", **extra):
    return {"name": name, "label": name.title(), "version": version, "requires_core": ">=1.0,<2.0", **extra}


def tag_archiv(name="kunde", version="1.0.0", ordner="kunde-v1.0.0", extra=None, roh=None):
    """Ein Archiv, wie Forgejo es fuer einen Tag baut: ein Ordner, darin das Repository."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        if roh:
            for inner, content in roh.items():
                z.writestr(inner, content)
        else:
            z.writestr(f"{ordner}/module.json", json.dumps(manifest(name, version)))
            z.writestr(f"{ordner}/frontend/module.ts", "export function register() {}\n")
            z.writestr(f"{ordner}/.github/workflows/x.yml", "versteckt")
            for inner, content in (extra or {}).items():
                z.writestr(f"{ordner}/{inner}", content)
    return out.getvalue()


@pytest.fixture(autouse=True)
def leer(settings, tmp_path, monkeypatch):
    settings.DATA_DIR = tmp_path
    monkeypatch.delenv("MODULSTACK_STORE_CATALOG", raising=False)
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def netz(monkeypatch):
    """Ein nachgebautes Internet: Pfad -> Antwort (bytes, dict/list als JSON, oder httpx.Response)."""
    seiten: dict = {}
    gesehen: list = []

    def antwort(request: httpx.Request):
        gesehen.append((str(request.url), request.headers.get("Authorization")))
        key = f"{request.url.host}{request.url.raw_path.decode()}"
        hit = seiten.get(key)
        if hit is None:
            return httpx.Response(404)
        if isinstance(hit, httpx.Response):
            return hit
        if isinstance(hit, (dict, list)):
            return httpx.Response(200, json=hit)
        return httpx.Response(200, content=hit)

    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(antwort))
    seiten["gesehen"] = gesehen
    return seiten


def forgejo(netz, archiv=None, tags=("v1.0.0",), name="kunde"):
    netz["code.example/api/v1/repos/anna/kunde/tags?limit=50"] = [{"name": t} for t in (*tags, "nicht-version")]
    for t in tags:
        netz[f"code.example/anna/kunde/raw/tag/{t}/module.json"] = manifest(name, t.lstrip("v"))
        netz[f"code.example/anna/kunde/archive/{t}.zip"] = archiv if archiv is not None else tag_archiv(name, t.lstrip("v"))


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    client.login(username="chefin", password="geheim123")
    return client


@pytest.fixture
def auftraege(monkeypatch):
    gestartet = []
    monkeypatch.setattr(modules_api, "start_job", gestartet.append)
    return gestartet


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


def items(client):
    return {i["key"]: i for i in client.get("/api/store/catalog").json()["items"]}


# --- Wer darf ------------------------------------------------------------------------------------


def test_quellen_nur_fuer_administratoren(client, db, netz):
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    assert client.get("/api/store/sources").status_code == 403
    assert post(client, "/api/store/sources", {"kind": "git", "url": REPO}).status_code == 403
    assert client.delete("/api/store/sources/s-1").status_code == 403
    assert post(client, "/api/store/builtin/crm/setup", {}).status_code == 403


def test_quellen_aendern_nur_frisch_angemeldet(admin, netz):
    forgejo(netz)
    session = admin.session
    session[SESSION_KEY] = 0
    session.save()
    for method, path in (("post", "/api/store/sources"), ("put", "/api/store/sources/s-1"),
                         ("delete", "/api/store/sources/s-1"), ("post", "/api/store/builtin/crm/setup")):
        antwort = getattr(admin, method)(path, data=json.dumps({"kind": "git", "url": REPO}), content_type="application/json")
        assert antwort.status_code == 403 and antwort.json().get("code") == "reauth_required", path
    assert sources.configured() == []


def test_der_store_ist_nur_mit_sitzung_erreichbar():
    """Kein API-Schluessel erreicht Store und Quellen - und eine Demo schreibt dort nichts."""
    from core.backend.platform.access import session_only_paths
    from core.backend.platform.demo_gate import allowed_for_demo

    assert any("/api/store/sources".startswith(p) for p in session_only_paths())
    assert not allowed_for_demo("/api/store/sources", "POST")
    assert not allowed_for_demo("/api/store/install", "POST")


# --- Adressen ------------------------------------------------------------------------------------


@pytest.mark.parametrize("url, meldung", [
    ("http://code.example/anna/kunde", "https"),
    ("https://anna:pw@code.example/anna/kunde", "Zugangsdaten"),
    ("https://code.example/anna", "besitzer/repository"),
    ("https://code.example/anna/../etc", "besitzer/repository"),
    ("https://code.example/anna/kunde?x=1", "?"),
])
def test_unsaubere_adressen_werden_abgelehnt(admin, netz, url, meldung):
    antwort = post(admin, "/api/store/sources", {"kind": "git", "url": url})
    assert antwort.status_code == 400 and meldung in antwort.json()["detail"]
    assert sources.configured() == []


def test_keine_quelle_im_eigenen_netz(admin, monkeypatch):
    """SSRF: ein Name, der auf 10.0.0.5 zeigt, wird nicht abgerufen - und die Quelle nicht gespeichert."""
    monkeypatch.setattr(client_module, "_transport", None)
    verbunden = []
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))])
    monkeypatch.setattr(socket.socket, "connect", lambda *a: verbunden.append(a))
    antwort = post(admin, "/api/store/sources", {"kind": "catalog", "url": "https://intern.example/katalog.json"})
    assert antwort.status_code == 400 and "interne Netz" in antwort.json()["detail"]
    assert verbunden == [] and sources.configured() == []


def test_weiterleitungen_folgt_der_store_nicht(admin, netz):
    netz["code.example/api/v1/repos/anna/kunde/tags?limit=50"] = httpx.Response(
        302, headers={"Location": "http://169.254.169.254/latest/meta-data"})
    antwort = post(admin, "/api/store/sources", {"kind": "git", "url": REPO})
    assert antwort.status_code == 400 and "leitet weiter" in antwort.json()["detail"]
    assert not any("169.254" in url for url, _ in netz["gesehen"])


def test_kein_token_an_community_quellen(admin, netz, monkeypatch):
    monkeypatch.setenv("MODULSTACK_FORGEJO_TOKEN", "geheim")
    forgejo(netz)
    assert post(admin, "/api/store/sources", {"kind": "git", "url": REPO}).status_code == 200
    assert all(auth is None for _, auth in netz["gesehen"])


# --- Git -----------------------------------------------------------------------------------------


def test_git_quelle_tags_als_versionen_und_installieren(admin, netz, auftraege, settings):
    forgejo(netz, tags=("v1.0.0", "v1.1.0-beta.1", "v0.9.0"))
    quelle = post(admin, "/api/store/sources", {"kind": "git", "url": REPO + ".git/", "label": "Annas Modul"}).json()
    assert quelle["url"] == REPO and quelle["forge"] == "forgejo"
    item = items(admin)["kunde"]
    # Kanal Release: die Beta gibt es nur im Kanal Beta.
    assert (item["state"], item["version"], item["community"]) == ("available", "1.0.0", True)
    assert item["origin"] == {"kind": "git", "source": quelle["id"], "label": "Annas Modul", "url": REPO}
    job = post(admin, "/api/store/install", {"key": "kunde", "source": quelle["id"]}).json()
    assert job["kind"] == "install" and auftraege == [job["id"]]
    paket = zipfile.ZipFile(settings.DATA_DIR / "jobs" / f"{job['id']}.zip")
    # Die Wurzel des Repositorys ist die Wurzel des Pakets; versteckte Dateien bleiben draussen.
    assert sorted(paket.namelist()) == ["frontend/module.ts", "module.json"]
    assert json.loads((settings.DATA_DIR / "jobs" / f"{job['id']}.json").read_text())["options"]["origin"]["source"] == quelle["id"]
    assert "v1.0.0" in sources.get(quelle["id"]).pins


def test_ein_veraenderter_tag_wird_abgelehnt(admin, netz, auftraege, settings):
    """Die Inhaltspruefsumme eines Tags wird beim ersten Einspielen gemerkt - danach gilt nur sie."""
    from core.backend.installer import jobs

    forgejo(netz)
    quelle = post(admin, "/api/store/sources", {"kind": "git", "url": REPO}).json()
    assert post(admin, "/api/store/install", {"key": "kunde", "source": quelle["id"]}).status_code == 200
    jobs.release(settings.DATA_DIR)
    netz["code.example/anna/kunde/archive/v1.0.0.zip"] = tag_archiv(extra={"backend/boese.py": "import os"})
    antwort = post(admin, "/api/store/install", {"key": "kunde", "source": quelle["id"]})
    assert antwort.status_code == 502 and "geändert" in antwort.json()["detail"]
    assert len(auftraege) == 1


@pytest.mark.parametrize("roh, meldung", [
    ({"kunde/module.json": "{}", "kunde/../../etc/passwd": "x"}, "herauszeigt"),
    ({"a/module.json": "{}", "b/module.json": "{}"}, "genau einen Ordner"),
    ({"kunde/README.md": "kein Modul"}, "module.json"),
])
def test_boese_archive_kommen_nicht_zum_installer(admin, netz, auftraege, roh, meldung):
    forgejo(netz, archiv=tag_archiv(roh=roh))
    quelle = post(admin, "/api/store/sources", {"kind": "git", "url": REPO}).json()
    antwort = post(admin, "/api/store/install", {"key": "kunde", "source": quelle["id"]})
    assert antwort.status_code == 502 and meldung in antwort.json()["detail"]
    assert auftraege == []


def test_zip_bombe_wird_vor_dem_entpacken_abgelehnt(admin, netz, auftraege):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("kunde/module.json", json.dumps(manifest()))
        z.writestr("kunde/leer.bin", b"\0" * (50 * 1024 * 1024))
    forgejo(netz, archiv=out.getvalue())
    quelle = post(admin, "/api/store/sources", {"kind": "git", "url": REPO}).json()
    antwort = post(admin, "/api/store/install", {"key": "kunde", "source": quelle["id"]})
    assert antwort.status_code == 502 and "komprimiert" in antwort.json()["detail"]
    assert auftraege == []


def test_ein_name_der_websuite_kommt_aus_keiner_quelle(admin, netz, auftraege):
    forgejo(netz, name="crm")
    quelle = post(admin, "/api/store/sources", {"kind": "git", "url": REPO}).json()
    item = items(admin)["crm"]
    assert item["builtin"] is True and item["state"] == "installed"
    antwort = post(admin, "/api/store/install", {"key": "crm", "source": quelle["id"]})
    assert antwort.status_code == 409 and "WebSuite" in antwort.json()["detail"]
    assert auftraege == []


@pytest.fixture
def schluessel(tmp_path):
    if not shutil.which("ssh-keygen"):
        pytest.skip("ssh-keygen fehlt")
    key = tmp_path / "anna"
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "anna", "-f", str(key)], check=True)

    def signiere(daten: bytes, namespace: str) -> bytes:
        datei = tmp_path / "zu-signieren"
        datei.write_bytes(daten)
        (tmp_path / "zu-signieren.sig").unlink(missing_ok=True)  # ssh-keygen ueberschreibt nicht
        subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", str(key), "-n", namespace, str(datei)],
                       check=True, capture_output=True)
        return (tmp_path / "zu-signieren.sig").read_bytes()

    signiere.oeffentlich = (tmp_path / "anna.pub").read_text().strip()
    return signiere


def test_git_mit_signatur(admin, netz, auftraege, schluessel, settings):
    """Verlangt die Quelle eine Signatur, gilt nur ein Tag mit gueltiger `.websuite/paket.sig`."""
    from core.backend.installer import jobs

    dateien = {"module.json": json.dumps(manifest()).encode(), "frontend/module.ts": b"export function register() {}\n"}
    inhalt = sources.content_manifest(dateien)
    falsch = schluessel(inhalt, "modulstack-katalog")  # falscher Zweck
    forgejo(netz, archiv=tag_archiv(roh={f"k/{n}": c for n, c in dateien.items()} | {"k/.websuite/paket.sig": falsch}))
    quelle = post(admin, "/api/store/sources", {"kind": "git", "url": REPO, "require_signature": True,
                                                 "signer": schluessel.oeffentlich}).json()
    antwort = post(admin, "/api/store/install", {"key": "kunde", "source": quelle["id"]})
    assert antwort.status_code == 502 and "nicht gültig signiert" in antwort.json()["detail"]
    richtig = schluessel(inhalt, sources.PACKAGE_NAMESPACE)
    netz["code.example/anna/kunde/archive/v1.0.0.zip"] = tag_archiv(
        roh={f"k/{n}": c for n, c in dateien.items()} | {"k/.websuite/paket.sig": richtig})
    antwort = post(admin, "/api/store/install", {"key": "kunde", "source": quelle["id"]})
    assert antwort.status_code == 200, antwort.json()
    jobs.release(settings.DATA_DIR)
    assert len(auftraege) == 1


def test_automatisch_nur_mit_signatur(admin, netz):
    forgejo(netz)
    antwort = post(admin, "/api/store/sources", {"kind": "git", "url": REPO, "auto": True})
    assert antwort.status_code == 400 and "Signatur" in antwort.json()["detail"]


def test_schluessel_nur_als_eine_zeile(admin, netz):
    forgejo(netz)
    boese = 'ssh-ed25519 AAAA cert-authority,namespaces="*"\nssh-ed25519 AAAA'
    antwort = post(admin, "/api/store/sources", {"kind": "git", "url": REPO, "signer": boese})
    assert antwort.status_code == 400 and sources.configured() == []


# --- Katalog -------------------------------------------------------------------------------------


def katalog_mit(url="kunde-1.0.0.zip", inhalt=b"PK-paket"):
    return {"catalog": 1, "channel": "community", "packages": [
        {"kind": "module", "name": "kunde", "label": "Kunde", "summary": "kurz",
         "versions": [{"version": "1.0.0", "requires_core": ">=1.0,<2.0", "url": url,
                       "sha256": hashlib.sha256(inhalt).hexdigest()}]},
        {"kind": "module", "name": "crm", "label": "CRM",
         "versions": [{"version": "9.0.0", "url": "crm.zip", "sha256": "0" * 64}]},
    ]}


def test_katalog_quelle_mit_und_ohne_signatur(admin, netz, auftraege, schluessel):
    roh = json.dumps(katalog_mit()).encode()
    netz["katalog.example/k/katalog.json"] = roh
    netz["katalog.example/k/kunde-1.0.0.zip"] = b"PK-paket"
    antwort = post(admin, "/api/store/sources", {"kind": "catalog", "url": "https://katalog.example/k/katalog.json",
                                                  "require_signature": True, "signer": schluessel.oeffentlich})
    assert antwort.status_code == 400 and "signiert" in antwort.json()["detail"]
    netz["katalog.example/k/katalog.json.sig"] = schluessel(roh, "modulstack-katalog")
    quelle = post(admin, "/api/store/sources", {"kind": "catalog", "url": "https://katalog.example/k/katalog.json",
                                                 "require_signature": True, "signer": schluessel.oeffentlich}).json()
    gefunden = items(admin)
    assert gefunden["kunde"]["origin"]["kind"] == "catalog" and gefunden["crm"]["builtin"] is True
    job = post(admin, "/api/store/install", {"key": "kunde", "source": quelle["id"]}).json()
    assert job["kind"] == "install" and len(auftraege) == 1


def test_katalog_quelle_nennt_keine_datei_auf_dem_server(admin, netz, auftraege):
    netz["katalog.example/katalog.json"] = katalog_mit(url="file:///etc/passwd")
    quelle = post(admin, "/api/store/sources", {"kind": "catalog", "url": "https://katalog.example/katalog.json"}).json()
    antwort = post(admin, "/api/store/install", {"key": "kunde", "source": quelle["id"]})
    assert antwort.status_code == 502 and "https" in antwort.json()["detail"]
    assert auftraege == []


def test_quelle_entfernen_laesst_installiertes(admin, netz):
    forgejo(netz)
    quelle = post(admin, "/api/store/sources", {"kind": "git", "url": REPO}).json()
    assert admin.get("/api/store/sources").json()["sources"][0]["id"] == quelle["id"]
    assert admin.delete(f"/api/store/sources/{quelle['id']}").status_code == 200
    assert sources.configured() == [] and admin.delete(f"/api/store/sources/{quelle['id']}").status_code == 404


# --- Eingebaute Module ---------------------------------------------------------------------------


def test_eingebautes_modul_wieder_einrichten(admin, auftraege, settings):
    import dataclasses

    assert post(admin, "/api/store/builtin/crm/setup", {}).status_code == 409  # laeuft schon
    assert post(admin, "/api/store/builtin/gibtsnicht/setup", {}).status_code == 404
    ohne = tuple(m for m in settings.PRODUCT.modules if m.name != "doku")
    settings.PRODUCT = dataclasses.replace(settings.PRODUCT, modules=ohne)
    assert items(admin)["doku"]["state"] == "available" and items(admin)["doku"]["builtin"] is True
    job = post(admin, "/api/store/builtin/doku/setup", {}).json()
    assert (job["kind"], job["module"]) == ("install", "doku") and auftraege == [job["id"]]
    assert json.loads((settings.DATA_DIR / "jobs" / f"{job['id']}.json").read_text())["options"] == {"builtin": True}


def test_hochgeladenes_traegt_seine_herkunft(admin, auftraege, settings):
    from django.core.files.uploadedfile import SimpleUploadedFile

    datei = SimpleUploadedFile("kunde.zip", b"PK-zip", content_type="application/zip")
    job = admin.post("/api/modules/install", {"file": datei}).json()
    assert json.loads((settings.DATA_DIR / "jobs" / f"{job['id']}.json").read_text())["options"]["origin"] == {"kind": "upload"}


def test_inhaltsliste_wie_das_werkzeug():
    """Derselbe Wert steht in `core/tools/packageModule.test.ts` - Signieren und Pruefen rechnen gleich."""
    files = {"module.json": b'{"name":"x"}', "a/b.txt": b"hi\n", "Z.md": b"z"}
    assert hashlib.sha256(sources.content_manifest(files)).hexdigest() == \
        "2171e9221444b3bacfa55b82f856422c7ac0cb19e4a71faa32af32c52a4f15ab"


def test_vom_werkzeug_signiert_vom_store_geprueft(admin, netz, auftraege, tmp_path, settings):
    """`npm run module:package -- <ordner> --sign` und die Pruefung einer Git-Quelle passen zusammen."""
    if not shutil.which("node") or not shutil.which("ssh-keygen"):
        pytest.skip("node oder ssh-keygen fehlt")
    key = tmp_path / "werkzeug"
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "w", "-f", str(key)], check=True)
    ordner = tmp_path / "kunde"
    (ordner / "frontend").mkdir(parents=True)
    (ordner / "module.json").write_text(json.dumps(manifest()))
    (ordner / "frontend" / "module.ts").write_text("export function register() {}\n")
    werkzeug = settings.BASE_DIR / "core" / "tools" / "package-module.mjs"
    subprocess.run(["node", str(werkzeug), str(ordner), "--sign"], check=True, capture_output=True, cwd=tmp_path,
                   env={**__import__("os").environ, "MODULSTACK_SIGNING_KEY": str(key)})
    roh = {f"kunde-v1.0.0/{p.relative_to(ordner).as_posix()}": p.read_bytes() for p in ordner.rglob("*") if p.is_file()}
    assert "kunde-v1.0.0/.websuite/paket.sig" in roh
    forgejo(netz, archiv=tag_archiv(roh=roh))
    quelle = post(admin, "/api/store/sources", {"kind": "git", "url": REPO, "require_signature": True,
                                                 "signer": (tmp_path / "werkzeug.pub").read_text().strip()}).json()
    antwort = post(admin, "/api/store/install", {"key": "kunde", "source": quelle["id"]})
    assert antwort.status_code == 200, antwort.json()


def test_was_an_quellen_klemmt_sieht_nur_ein_administrator(client, db, netz, monkeypatch):
    """Sicherheit: die Saetze nennen Rechner und Adressen der Quellen - nichts fuer jedes Konto."""
    sources._write([{"id": "s-1", "kind": "git", "url": REPO, "forge": "forgejo"}])
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    body = client.get("/api/store/catalog").json()
    assert body["problems"] == [] and body["error"] == ""
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    client.login(username="chef", password="geheim123")
    assert any("code.example" in p for p in client.get("/api/store/catalog").json()["problems"])
