"""
Dokumente aus dem Nextcloud-Ordner der Organisation im Portal: nur der freigegebene Unterordner und
„Vom Kunden“, nie etwas ausserhalb des Kundenordners, je Unternehmen eingeschaltet, durch den Server
gereicht (nie als Seite), Uploads der Kunden dorthin - und aus heisst aus.
"""

import base64
import json
from urllib.parse import unquote

import httpx
import pytest
from django.apps import apps
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile

from core.backend.database.companies import first_company
from core.backend.outbound import client as outbound
from core.backend.platform.models import Company, Connection
from core.backend.platform.portal import create_portal_user

from . import nextcloud
from .models import DocumentSettings, PortalDocument
from .test_api import HTML, PASSWORD, PDF, login, medien, team_upload, welt  # noqa: F401 - Fixtures

DAV = "/remote.php/dav/files/cloud-user"
OrganizationFolder = apps.get_model("crm_nextcloud", "OrganizationFolder")


class Cloud:
    """Die Dateien des Benutzers `cloud-user` - WebDAV wie Nextcloud."""

    def __init__(self):
        self.folders = {"/", "/Kunden", "/Kunden/Acme", "/Kunden/Acme/Freigegeben", "/Kunden/Acme/Freigegeben/Alt",
                        "/Kunden/Fremd", "/Kunden/Fremd/Freigegeben"}
        self.files = {
            "/Kunden/Acme/Freigegeben/Vertrag 2026.pdf": PDF,
            "/Kunden/Acme/Freigegeben/seite.html": HTML,
            "/Kunden/Acme/Freigegeben/Alt/alt.pdf": PDF,
            "/Kunden/Acme/intern.txt": b"nur fuers Team",
            "/Kunden/Fremd/Freigegeben/fremd.pdf": PDF,
        }
        self.calls: list[tuple[str, str]] = []
        self.down = False

    def handler(self, request: httpx.Request):
        if self.down:
            raise httpx.ConnectError("weg", request=request)
        if request.headers.get("authorization") != httpx.BasicAuth("cloud-user", "app-pass")._auth_header:
            return httpx.Response(401)
        path = unquote(request.url.path)
        assert path.startswith(DAV), path
        target = path[len(DAV):].rstrip("/") or "/"
        assert ".." not in target.split("/"), target
        self.calls.append((request.method, target))
        parent = target.rsplit("/", 1)[0] or "/"
        if request.method == "PROPFIND":
            if target not in self.folders:
                return httpx.Response(404)
            out = [f"<d:response><d:href>{DAV}{target}/</d:href><d:propstat><d:prop><d:resourcetype><d:collection/>"
                   "</d:resourcetype></d:prop><d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>"]
            prefix = target + "/"
            for name in sorted(self.folders | set(self.files)):
                rest = name[len(prefix):]
                if name.startswith(prefix) and rest and "/" not in rest:
                    kind = "<d:collection/>" if name in self.folders else ""
                    size = len(self.files.get(name, b""))
                    out.append(f"<d:response><d:href>{DAV}{name.replace(' ', '%20')}</d:href><d:propstat><d:prop>"
                               f"<d:resourcetype>{kind}</d:resourcetype><d:getcontentlength>{size}</d:getcontentlength>"
                               "<d:getlastmodified>Wed, 28 Oct 2026 10:00:00 GMT</d:getlastmodified></d:prop>"
                               "<d:status>HTTP/1.1 200 OK</d:status></d:propstat></d:response>")
            body = '<?xml version="1.0"?><d:multistatus xmlns:d="DAV:">' + "".join(out) + "</d:multistatus>"
            return httpx.Response(207, content=body.encode())
        if request.method == "GET":
            if target not in self.files:
                return httpx.Response(404)
            return httpx.Response(200, content=self.files[target],
                                  headers={"Content-Length": str(len(self.files[target])), "Content-Type": "text/html"})
        if request.method == "MKCOL":
            if target in self.folders:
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
            return httpx.Response(201, headers={"OC-FileId": "00000042ocabc"})
        return httpx.Response(405)


@pytest.fixture
def cloud(welt, monkeypatch):
    cache.clear()
    nextcloud._slots.clear()
    fake = Cloud()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    monkeypatch.setattr(outbound, "BACKOFF", (0, 0))
    verbindung = Connection.objects.create(kind="nextcloud", label="Cloud", url="https://cloud.example",
                                           secret="app-pass", options={"username": "cloud-user"})
    OrganizationFolder.objects.create(organization_id=welt["acme"].id, path="/Kunden/Acme",
                                      connection_id=str(verbindung.pk))
    OrganizationFolder.objects.create(organization_id=welt["fremd"].id, path="/Kunden/Fremd",
                                      connection_id=str(verbindung.pk))
    yield fake
    cache.clear()


def einschalten(company=None, **fields):
    settings = DocumentSettings.load(company or first_company())
    settings.nextcloud = True
    for name, value in fields.items():
        setattr(settings, name, value)
    settings.save()
    return settings


def liste(client):
    response = client.get("/api/portal/documents")
    assert response.status_code == 200, response.content
    return response.json()


def kennung(area, name):
    return "nc-" + area + "-" + base64.urlsafe_b64encode(name.encode()).decode().rstrip("=")


def test_aus_solange_das_unternehmen_es_nicht_einschaltet(cloud):
    assert [d["name"] for d in liste(login("chefin"))["documents"]] == []
    assert cloud.calls == []


def test_freigegebener_ordner_im_portal(cloud, welt):
    einschalten()
    team_upload(welt, welt["acme"], title="Lokal")
    answer = liste(login("ida"))
    names = {(d["name"], d["source"]) for d in answer["documents"]}
    # Nur Dateien des freigegebenen Ordners, eine Stufe: nicht der Unterordner, nicht der Kundenordner selbst.
    assert names == {("Vertrag 2026.pdf", "nextcloud"), ("seite.html", "nextcloud"), ("vertrag.pdf", "local")}
    assert answer["complete"] is True
    shared = next(d for d in answer["documents"] if d["name"] == "Vertrag 2026.pdf")
    assert shared["mine"] is False and shared["from_customer"] is False and shared["size"] == len(PDF)


def test_download_durch_den_server_nie_als_seite(cloud):
    einschalten()
    chefin = login("chefin")
    pdf = chefin.get(f"/api/portal/documents/{kennung('s', 'Vertrag 2026.pdf')}/file")
    assert pdf.status_code == 200 and b"".join(pdf.streaming_content) == PDF
    assert pdf["Content-Type"] == "application/pdf" and pdf["Content-Disposition"].startswith("inline")
    assert pdf["X-Content-Type-Options"] == "nosniff" and pdf["Content-Security-Policy"] == "sandbox"
    page = chefin.get(f"/api/portal/documents/{kennung('s', 'seite.html')}/file")
    assert page["Content-Type"] == "application/octet-stream" and page["Content-Disposition"].startswith("attachment")
    assert page["Content-Security-Policy"] == "sandbox"
    page.close()  # wie der Server am Ende jeder Antwort - der Platz fuer den Download wird frei
    forced = chefin.get(f"/api/portal/documents/{kennung('s', 'Vertrag 2026.pdf')}/file?download=true")
    assert forced["Content-Disposition"].startswith("attachment")


@pytest.mark.parametrize("name", ["../intern.txt", "Alt/alt.pdf", "..", ".", "intern.txt", "a\\..\\intern.txt",
                                  "x\x00.pdf", "/Kunden/Acme/intern.txt"])
def test_nie_ausserhalb_des_freigegebenen_ordners(cloud, name):
    einschalten()
    chefin = login("chefin")
    for area in ("s", "c"):
        assert chefin.get(f"/api/portal/documents/{kennung(area, name)}/file").status_code == 404
    assert not any(method == "GET" for method, _ in cloud.calls)


@pytest.mark.parametrize("document_id", ["nc-x-YQ", "nc-s-", "nc-s-%%%", "nc-s-" + "A" * 700, "nc-"])
def test_kaputte_kennungen(cloud, document_id):
    einschalten()
    assert login("chefin").get(f"/api/portal/documents/{document_id}/file").status_code == 404
    assert not any(method == "GET" for method, _ in cloud.calls)


@pytest.mark.parametrize("folder", ["..", "../Fremd", "a/../../x", "", "/", "a\\b"])
def test_unterordner_nur_gesaeubert(cloud, folder):
    team = login("team")
    answer = team.put("/api/kundenportal-dokumente/settings", data=json.dumps({"nextcloud_folder": folder}),
                      content_type="application/json")
    assert answer.status_code == 400
    assert DocumentSettings.load(first_company()).nextcloud_folder == "Freigegeben"


def test_einstellungen_speichern(cloud):
    team = login("team")
    answer = team.put("/api/kundenportal-dokumente/settings", content_type="application/json",
                      data=json.dumps({"nextcloud": True, "nextcloud_folder": " Kunde/Portal/ ",
                                       "nextcloud_upload_folder": "Eingang"}))
    assert answer.status_code == 200, answer.content
    assert answer.json() | {"company_id": ""} == {"customer_upload": False, "nextcloud": True,
                                                  "nextcloud_folder": "Kunde/Portal",
                                                  "nextcloud_upload_folder": "Eingang", "company_id": ""}
    assert team.get("/api/kundenportal-dokumente/settings").json()["nextcloud_folder"] == "Kunde/Portal"


def test_alter_ordner_im_wert_wird_nicht_genommen(cloud):
    """Steht (etwa nach einem Einspielen) doch `..` in der Zeile, gilt der Ordner nicht."""
    einschalten(nextcloud_folder="../Fremd/Freigegeben")
    assert liste(login("chefin"))["documents"] == []
    assert cloud.calls == []


def test_fremde_organisation_und_fremdes_unternehmen(cloud, welt):
    einschalten()
    # Eine andere Organisation sieht ihren eigenen Ordner - nie den von Acme.
    otto = login("otto")
    assert {d["name"] for d in liste(otto)["documents"]} == {"fremd.pdf"}
    assert otto.get(f"/api/portal/documents/{kennung('s', 'Vertrag 2026.pdf')}/file").status_code == 404
    other = Company.objects.create(name="Zweite", short="ZW")
    create_portal_user(username="zweit", email="z@example.org", password=PASSWORD, module="kundenportal",
                       subject=str(welt["acme"].id), company=other)
    zweit = login("zweit")
    assert liste(zweit)["documents"] == []
    assert zweit.get(f"/api/portal/documents/{kennung('s', 'Vertrag 2026.pdf')}/file").status_code == 404
    # Schaltet das zweite Unternehmen es ein, sieht der Zugang den Ordner seiner Organisation - nie den fremden.
    einschalten(other)
    assert {d["name"] for d in liste(zweit)["documents"]} == {"Vertrag 2026.pdf", "seite.html"}
    assert zweit.get(f"/api/portal/documents/{kennung('s', 'fremd.pdf')}/file").status_code == 404


def test_uploads_der_kunden_nach_vom_kunden(cloud):
    einschalten(customer_upload=True)
    chefin = login("chefin")
    first = chefin.post("/api/portal/documents", {"file": SimpleUploadedFile("../../beleg.pdf", PDF)})
    assert first.status_code == 200, first.content
    second = chefin.post("/api/portal/documents", {"file": SimpleUploadedFile("beleg.pdf", PDF)})
    assert (first.json()["name"], second.json()["name"]) == ("beleg.pdf", "beleg (2).pdf")
    assert {"/Kunden/Acme/Vom Kunden/beleg.pdf", "/Kunden/Acme/Vom Kunden/beleg (2).pdf"} <= set(cloud.files)
    assert not PortalDocument.objects.exists()
    # Gleich in der Liste (der Zwischenspeicher ist geleert), als „vom Kunden“, nicht löschbar.
    mine = [d for d in liste(chefin)["documents"] if d["from_customer"]]
    assert {d["name"] for d in mine} == {"beleg.pdf", "beleg (2).pdf"} and not any(d["mine"] for d in mine)
    # Nur lesen: kein Upload.
    assert login("leser").post("/api/portal/documents", {"file": SimpleUploadedFile("x.pdf", PDF)}).status_code == 403


def test_zwischenspeicher_mit_frist(cloud, monkeypatch):
    einschalten()
    chefin = login("chefin")
    liste(chefin)
    before = len(cloud.calls)
    liste(chefin)
    assert len(cloud.calls) == before  # aus dem Zwischenspeicher
    cache.clear()  # die Frist ist um
    liste(chefin)
    assert len(cloud.calls) > before


def test_nextcloud_weg_der_rest_bleibt(cloud, welt):
    einschalten()
    team_upload(welt, welt["acme"], title="Lokal")
    cloud.down = True
    answer = liste(login("chefin"))
    assert [d["source"] for d in answer["documents"]] == ["local"] and answer["complete"] is False
    failed = login("chefin").get(f"/api/portal/documents/{kennung('s', 'Vertrag 2026.pdf')}/file")
    assert failed.status_code == 502
    assert "cloud.example" not in failed.content.decode() and "Kunden" not in failed.content.decode()


def test_zu_grosse_dateien_fehlen(cloud, monkeypatch):
    monkeypatch.setattr(nextcloud, "MAX_DOWNLOAD", 10)
    einschalten()
    assert liste(login("chefin"))["documents"] == []


def test_aus_heisst_aus(cloud, settings):
    from core.backend.registry.state import ModuleState, write_state

    einschalten(customer_upload=True)
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"crm.nextcloud"})))
    chefin = login("chefin")
    assert liste(chefin)["documents"] == []
    assert chefin.get(f"/api/portal/documents/{kennung('s', 'Vertrag 2026.pdf')}/file").status_code == 404
    # Der Upload geht dann wie bisher auf den Server.
    assert chefin.post("/api/portal/documents", {"file": SimpleUploadedFile("b.pdf", PDF)}).status_code == 200
    assert PortalDocument.objects.count() == 1
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"kundenportal.dokumente"})))
    assert chefin.get(f"/api/portal/documents/{kennung('s', 'Vertrag 2026.pdf')}/file").status_code == 404
    assert cloud.calls == []


def test_gleichzeitige_downloads_begrenzt(cloud, monkeypatch):
    """
    Sicherheit (Runde Kunden-Portal 30.10.2026): ein Download aus Nextcloud belegt einen Thread, solange
    der Browser liest. Je Zugang und je Prozess laufen nur wenige gleichzeitig; ist einer fertig oder
    abgebrochen, ist der Platz wieder frei.
    """
    einschalten()
    url = f"/api/portal/documents/{kennung('s', 'Vertrag 2026.pdf')}/file"
    chefin, ida, leser = login("chefin"), login("ida"), login("leser")
    assert (nextcloud.STREAMS_PER_ACCESS, nextcloud.STREAMS_PER_PROCESS) == (1, 2)
    erster = chefin.get(url)
    assert erster.status_code == 200
    # Derselbe Zugang - auch aus einer zweiten Sitzung - wartet, bis sein Download endet.
    zweiter = login("chefin").get(url)
    assert zweiter.status_code == 429 and "Downloads" in zweiter.json()["detail"]
    # Ein anderer Zugang darf, bis der Prozess voll ist.
    anderer = ida.get(url)
    assert anderer.status_code == 200
    assert leser.get(url).status_code == 429
    # Fertig gelesen gibt den Platz frei, abgebrochen (`close`, wie der Server am Ende jeder Antwort) ebenso.
    assert b"".join(erster.streaming_content) == PDF
    dritter = leser.get(url)
    assert dritter.status_code == 200
    anderer.close()
    assert ida.get(url).status_code == 200
    assert chefin.get(url).status_code == 429
    # Ein Platz, den nie jemand freigab, zaehlt nach der Frist nicht mehr.
    monkeypatch.setattr(nextcloud, "STREAM_MAX_SECONDS", 0)
    assert chefin.get(url).status_code == 200
