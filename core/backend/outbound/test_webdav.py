"""Der WebDAV-Client des Core: Pfade, sicheres XML, PROPFIND, PUT ohne Ueberschreiben, GET mit Grenzen."""

from urllib.parse import unquote

import httpx
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from core.backend.outbound import client as outbound
from core.backend.outbound import webdav as dav
from core.backend.outbound.webdav import PathError, WebDav, WebDavError

ROOT = "/remote.php/dav/files/anna"


def multistatus(*responses: str) -> bytes:
    return ('<?xml version="1.0"?><d:multistatus xmlns:d="DAV:" xmlns:oc="http://owncloud.org/ns">'
            + "".join(responses) + "</d:multistatus>").encode()


def entry(href: str, *, folder=False, size=None, file_id=None, status="HTTP/1.1 200 OK") -> str:
    props = "<d:resourcetype>" + ("<d:collection/>" if folder else "") + "</d:resourcetype>"
    if size is not None:
        props += f"<d:getcontentlength>{size}</d:getcontentlength>"
    if file_id is not None:
        props += f"<oc:fileid>{file_id}</oc:fileid>"
    props += "<d:getlastmodified>Wed, 28 Oct 2026 10:00:00 GMT</d:getlastmodified>"
    return (f"<d:response><d:href>{href}</d:href><d:propstat><d:prop>{props}</d:prop>"
            f"<d:status>{status}</d:status></d:propstat></d:response>")


class Cloud:
    """Eine Ablage wie Nextcloud - Ordner, Dateien, PROPFIND, MKCOL, PUT, GET, DELETE, MOVE."""

    def __init__(self):
        self.folders = {"/", "/Kunden", "/Kunden/Acme", "/Kunden/Acme/Freigegeben"}
        self.files = {"/Kunden/Acme/Freigegeben/Vertrag 2026.pdf": b"%PDF-1.7 vertrag",
                      "/Kunden/Acme/geheim.txt": b"nicht freigegeben"}
        self.calls: list[tuple[str, str, dict]] = []
        self.next_id = 100

    def handler(self, request: httpx.Request):
        if request.headers.get("authorization") != httpx.BasicAuth("anna", "app-pass")._auth_header:
            return httpx.Response(401)
        path = unquote(request.url.path)
        assert path.startswith(ROOT), path
        target = path[len(ROOT):].rstrip("/") or "/"
        self.calls.append((request.method, target, dict(request.headers)))
        parent = target.rsplit("/", 1)[0] or "/"
        if request.method == "PROPFIND":
            if target in self.files:
                return httpx.Response(207, content=multistatus(entry(path, size=len(self.files[target]), file_id=7)))
            if target not in self.folders:
                return httpx.Response(404)
            parts = [entry(path + "/", folder=True)]
            if request.headers["Depth"] == "1":
                prefix = target.rstrip("/") + "/"
                for name in sorted(self.folders | set(self.files)):
                    rest = name[len(prefix):]
                    if name.startswith(prefix) and rest and "/" not in rest:
                        parts.append(entry(ROOT + name.replace(" ", "%20"), folder=name in self.folders,
                                           size=len(self.files.get(name, b"")), file_id=8))
            return httpx.Response(207, content=multistatus(*parts))
        if request.method == "MKCOL":
            if target in self.folders or target in self.files:
                return httpx.Response(405)
            if parent not in self.folders:
                return httpx.Response(409)
            self.folders.add(target)
            return httpx.Response(201)
        if request.method == "PUT":
            if parent not in self.folders:
                return httpx.Response(409)
            if request.headers.get("If-None-Match") == "*" and target in self.files:
                return httpx.Response(412)
            self.files[target] = request.read()
            self.next_id += 1
            return httpx.Response(201, headers={"OC-FileId": f"{self.next_id:08d}ocabc"})
        if request.method == "GET":
            if target not in self.files:
                return httpx.Response(404)
            data = self.files[target]
            return httpx.Response(200, content=data, headers={"Content-Length": str(len(data))})
        if request.method == "DELETE":
            return httpx.Response(204 if self.files.pop(target, None) is not None else 404)
        if request.method == "MOVE":
            destination = unquote(httpx.URL(request.headers["Destination"]).path)[len(ROOT):]
            if destination in self.files and request.headers.get("Overwrite") == "F":
                return httpx.Response(412)
            self.files[destination] = self.files.pop(target)
            return httpx.Response(201)
        return httpx.Response(405)


@pytest.fixture
def cloud(db, monkeypatch):
    fake = Cloud()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    monkeypatch.setattr(outbound, "BACKOFF", (0, 0))
    return fake


@pytest.fixture
def client(cloud):
    return WebDav.nextcloud("https://cloud.example/", "anna", "app-pass", purpose="test.webdav")


# --- Pfade -----------------------------------------------------------------------------------------


@pytest.mark.parametrize("value,result", [
    ("Kunden//Acme/", "/Kunden/Acme"), (" /Kunden/ Acme ", "/Kunden/Acme"), ("", ""),
])
def test_clean_path(value, result):
    assert dav.clean_path(value) == result


@pytest.mark.parametrize("value", ["/", "/Kunden/../etc", "/a/./b", "/a\\b", "/a\nb", "/" + "x" * 201])
def test_clean_path_lehnt_ab(value):
    with pytest.raises(PathError):
        dav.clean_path(value)


@pytest.mark.parametrize("value", ["..", "a/../b", "a\\b", "a\x00b", "x" * 101])
def test_clean_folder_lehnt_ab(value):
    with pytest.raises(ValueError):
        dav.clean_folder(value)


def test_clean_name():
    assert dav.clean_name("../../etc/passwd") == "passwd"
    assert dav.clean_name("C:\\Users\\x\\a:b*c?.pdf", prefix="O1T4") == "O1T4 a_b_c_.pdf"
    assert dav.clean_name(".htaccess") == "htaccess"
    assert dav.clean_name("") == "datei"
    long = dav.clean_name("x" * 300 + ".jpeg")
    assert len(long) == 200 and long.endswith(".jpeg")


@pytest.mark.parametrize("parts", [("..",), ("Freigegeben", ".."), ("a/../..",), ("\\..",)])
def test_join_bleibt_unter_dem_ordner(parts):
    with pytest.raises(PathError):
        dav.join("/Kunden/Acme", *parts)


def test_join_setzt_stufen_zusammen():
    assert dav.join("/Kunden/Acme", "Freigegeben", "") == "/Kunden/Acme/Freigegeben"
    assert dav.join("/Kunden/Acme/", "Eingang/Portal") == "/Kunden/Acme/Eingang/Portal"
    assert dav.inside(dav.join("/Kunden/Acme", "x"), "/Kunden/Acme")
    assert not dav.inside("/Kunden/AcmeX/a", "/Kunden/Acme")


@pytest.mark.parametrize("path", ["relativ", "/a/../b", "/a/./b", "/a\\b", "/a\rb"])
def test_unsichere_pfade_gehen_nie_hinaus(client, cloud, path):
    with pytest.raises(WebDavError):
        client.kind(path)
    assert cloud.calls == []


# --- XML -------------------------------------------------------------------------------------------


BOMB = b"""<?xml version="1.0"?><!DOCTYPE lolz [<!ENTITY lol "lol"><!ENTITY lol2 "&lol;&lol;&lol;&lol;">]>
<d:multistatus xmlns:d="DAV:"><d:response><d:href>&lol2;</d:href></d:response></d:multistatus>"""
EXTERNAL = b"""<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///etc/passwd">]>
<d:multistatus xmlns:d="DAV:"><d:response><d:href>&e;</d:href></d:response></d:multistatus>"""


@pytest.mark.parametrize("body", [BOMB, EXTERNAL, b"<! doctype x><a/>", b"<a><b></a>", b"x" * (dav.MAX_XML + 1)])
def test_xml_ohne_entitaeten_und_begrenzt(body):
    with pytest.raises(ValueError):
        dav.parse_xml(body)


def test_boeses_xml_wird_zur_meldung(client, monkeypatch):
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(lambda r: httpx.Response(207, content=BOMB)))
    with pytest.raises(WebDavError, match="lesbarem WebDAV"):
        client.list("/Kunden")


def test_zu_grosse_antwort_wird_nicht_ganz_gelesen(client, monkeypatch):
    chunks = []

    def endless():
        for _ in range(100):
            chunks.append(1)
            yield b"<" + b"x" * (1024 * 1024)

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(
        lambda r: httpx.Response(207, content=endless())))
    with pytest.raises(WebDavError, match="zu viel"):
        client.list("/Kunden")
    assert len(chunks) < 10


# --- PROPFIND --------------------------------------------------------------------------------------


def test_kind_und_stat(client):
    assert client.kind("/Kunden/Acme") == dav.FOLDER
    assert client.kind("/Kunden/Acme/geheim.txt") == dav.FILE
    assert client.kind("/Kunden/Fehlt") == dav.MISSING
    found = client.stat("/Kunden/Acme/Freigegeben/Vertrag 2026.pdf")
    assert (found.name, found.size, found.file_id, found.folder) == ("Vertrag 2026.pdf", 16, 7, False)
    assert found.modified.startswith("2026-10-28T10:00")


def test_list_nur_eine_stufe_darunter(client, cloud, monkeypatch):
    cloud.folders.add("/Kunden/Acme/Freigegeben/Alt")
    entries = client.list("/Kunden/Acme/Freigegeben")
    assert [(e.name, e.folder, e.path) for e in entries] == [
        ("Alt", True, "/Kunden/Acme/Freigegeben/Alt"),
        ("Vertrag 2026.pdf", False, "/Kunden/Acme/Freigegeben/Vertrag 2026.pdf")]
    assert cloud.calls[-1][2]["depth"] == "1"
    assert client.list("/Kunden/Fehlt") is None


def test_list_ignoriert_eintraege_ausserhalb(client, monkeypatch):
    """Nennt die Gegenseite fremde Pfade (anderer Benutzer, `..`, tiefer), fallen sie weg."""
    body = multistatus(entry(ROOT + "/Kunden/Acme/"), entry("/remote.php/dav/files/bob/x.pdf"),
                       entry(ROOT + "/Kunden/Acme/../geheim.txt"), entry(ROOT + "/Kunden/Acme/a/b.pdf"),
                       entry("https://cloud.example" + ROOT + "/Kunden/Acme/ok.pdf", size=3),
                       entry(ROOT + "/Kunden/Acme/kaputt.pdf", status="HTTP/1.1 404 Not Found"))
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(lambda r: httpx.Response(207, content=body)))
    assert [(e.name, e.size) for e in client.list("/Kunden/Acme")] == [("ok.pdf", 3), ("kaputt.pdf", 0)]


def test_anmeldung_falsch(cloud):
    other = WebDav.nextcloud("https://cloud.example", "anna", "falsch", purpose="test.webdav", service="Nextcloud")
    with pytest.raises(WebDavError, match="lehnt den Zugang ab") as error:
        other.kind("/")
    assert error.value.status == 401


def test_eigene_fehlerart(cloud):
    class Eigener(WebDavError):
        pass

    other = WebDav.nextcloud("https://cloud.example", "anna", "falsch", purpose="test.webdav", error=Eigener)
    with pytest.raises(Eigener):
        other.make_folders("/x")


# --- Schreiben -------------------------------------------------------------------------------------


def test_make_folders_je_stufe(client, cloud):
    client.make_folders("/Kunden/Acme/Vom Kunden/2026")
    assert {"/Kunden/Acme/Vom Kunden", "/Kunden/Acme/Vom Kunden/2026"} <= cloud.folders
    assert [c[0] for c in cloud.calls] == ["MKCOL"] * 4


def test_put_new_ueberschreibt_nie(client, cloud):
    first = client.put_new("/Kunden/Acme/Freigegeben", "Vertrag 2026.pdf", b"neu", content_type="application/pdf")
    assert first == {"path": "/Kunden/Acme/Freigegeben/Vertrag 2026 (2).pdf", "name": "Vertrag 2026 (2).pdf",
                     "file_id": 101}
    assert cloud.files["/Kunden/Acme/Freigegeben/Vertrag 2026.pdf"] == b"%PDF-1.7 vertrag"
    assert all(c[2]["if-none-match"] == "*" for c in cloud.calls if c[0] == "PUT")


def test_put_new_gestreamt_mit_laenge(client, cloud):
    upload = SimpleUploadedFile("a.bin", b"x" * 5000)
    client.put_new("/Kunden/Acme", "a.bin", upload, size=5000)
    assert cloud.files["/Kunden/Acme/a.bin"] == b"x" * 5000
    assert cloud.calls[-1][2]["content-length"] == "5000"


def test_put_new_name_mit_schraegstrich(client, cloud):
    with pytest.raises(WebDavError):
        client.put_new("/Kunden/Acme", "../x", b"x")
    assert not cloud.calls


def test_delete_und_move(client, cloud):
    client.move("/Kunden/Acme/geheim.txt", "/Kunden/Acme/Freigegeben/geheim.txt")
    assert cloud.calls[-1][2]["overwrite"] == "F"
    assert client.delete("/Kunden/Acme/Freigegeben/geheim.txt") is True
    assert client.delete("/Kunden/Acme/Freigegeben/geheim.txt") is False


# --- Lesen -----------------------------------------------------------------------------------------


def test_open_gestreamt(client):
    response, chunks = client.open("/Kunden/Acme/Freigegeben/Vertrag 2026.pdf")
    assert response.status_code == 200 and b"".join(chunks) == b"%PDF-1.7 vertrag"


def test_open_grenzen(client, cloud, monkeypatch):
    with pytest.raises(WebDavError, match="zu groß"):
        client.open("/Kunden/Acme/Freigegeben/Vertrag 2026.pdf", max_bytes=4)
    with pytest.raises(WebDavError, match="nicht mehr"):
        client.open("/Kunden/Acme/fehlt.pdf")
    # Ohne Laenge im Kopf: abgebrochen, sobald mehr kommt.
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(
        lambda r: httpx.Response(200, content=iter([b"x" * 10, b"y" * 10]))))
    _, chunks = client.open("/a", max_bytes=15)
    with pytest.raises(outbound.OutboundError):
        b"".join(chunks)
    _, chunks = client.open("/a", max_bytes=20)
    assert b"".join(chunks) == b"x" * 10 + b"y" * 10


def test_keine_weiterleitung(client, monkeypatch):
    seen = []

    def handler(request):
        seen.append(request.url.host)
        return httpx.Response(302, headers={"Location": "https://boese.example/x"})

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    with pytest.raises(WebDavError):
        client.open("/a")
    with pytest.raises(WebDavError):
        client.put_new("/Kunden", "a.txt", b"x")
    assert set(seen) == {"cloud.example"}


def test_demo_sperre(client, cloud, settings):
    settings.DEMO, settings.DEMO_OUTBOUND = True, False
    with pytest.raises(WebDavError, match="Demo"):
        client.list("/Kunden")
    assert cloud.calls == []


def test_link(client):
    assert client.link("/Kunden/Acme", 12) == "https://cloud.example/index.php/f/12"
    assert client.link("/Kunden/A b") == "https://cloud.example/index.php/apps/files/?dir=/Kunden/A%20b"


@pytest.mark.parametrize("encoding", ["utf-16", "utf-16-be", "utf-32"])
def test_xml_in_utf16_schmuggelt_keine_entitaeten(encoding):
    """Die Pruefung auf DOCTYPE liest Bytes - in UTF-16 stuende zwischen den Zeichen je ein Nullbyte."""
    body = BOMB.decode().replace('<?xml version="1.0"?>', f'<?xml version="1.0" encoding="{encoding}"?>')
    with pytest.raises(ValueError):
        dav.parse_xml(body.encode(encoding))
