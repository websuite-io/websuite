"""Nextcloud-Ordner an der Organisation: Pfad, WebDAV (PROPFIND/MKCOL), Rechte, Anbieter, aus heisst aus."""

import json
from urllib.parse import unquote

import httpx
import pytest
from django.contrib.auth import get_user_model

from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from core.backend.registry import CONNECTION_KINDS
from core.backend.registry.access import write_access
from core.backend.registry.state import ModuleState, write_state
from modules.crm.public import Organization, organization_folder

from .backup_io import NextcloudFolderBackup
from .folders import PathError, clean_path
from .models import OrganizationFolder

PASSWORD = "ein-langes-Passwort-17"
DAV = "/remote.php/dav/files/cloud-user"


class FakeFiles:
    """Die Dateien eines Benutzers - nur WebDAV, wie Nextcloud antwortet."""

    def __init__(self):
        self.folders = {"/", "/Kunden"}
        self.files: dict[str, bytes] = {}
        self.calls: list[tuple[str, str]] = []

    def handler(self, request: httpx.Request):
        if request.headers.get("authorization") != httpx.BasicAuth("cloud-user", "app-pass")._auth_header:
            return httpx.Response(401)
        path = unquote(request.url.path)
        assert path.startswith(DAV), path
        target = path[len(DAV):].rstrip("/") or "/"
        self.calls.append((request.method, target))
        if request.method == "PROPFIND":
            assert request.headers["Depth"] == "0"
            if target in self.folders:
                return httpx.Response(207, content=f'<d:multistatus xmlns:d="DAV:"><d:response><d:href>{path}</d:href>'
                                      '<d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop>'
                                      '</d:propstat></d:response></d:multistatus>'.encode())
            if target in self.files:
                return httpx.Response(207, content=b'<d:multistatus xmlns:d="DAV:"><d:response><d:href>/x/collection.txt'
                                      b'</d:href><d:propstat><d:prop><d:resourcetype/></d:prop></d:propstat></d:response>'
                                      b'</d:multistatus>')
            return httpx.Response(404)
        if request.method == "MKCOL":
            if target in self.folders or target in self.files:
                return httpx.Response(405)
            if (target.rsplit("/", 1)[0] or "/") not in self.folders:
                return httpx.Response(409)  # die Stufe davor fehlt
            self.folders.add(target)
            return httpx.Response(201)
        return httpx.Response(405)


@pytest.fixture
def cloud(monkeypatch):
    fake = FakeFiles()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    return fake


@pytest.fixture
def welt(db, cloud):
    User = get_user_model()
    anna = User.objects.create_user("anna", password=PASSWORD)
    baeckerei = Organization.objects.create(user=anna, name="Bäckerei Sonnenschein")
    verbindung = Connection.objects.create(kind="nextcloud", label="Cloud", url="https://cloud.example",
                                           secret="app-pass", options={"username": "cloud-user"})
    return {"anna": anna, "org": baeckerei, "verbindung": verbindung}


@pytest.fixture
def anna(client, welt):
    """Ein Konto mit Zugang zum CRM, ohne Adminrecht - sieht den Ordner, setzt ihn nicht."""
    assert client.login(username="anna", password=PASSWORD)
    return client


@pytest.fixture
def chef(welt):
    """Ein Administrator - setzt, aendert und legt Ordner an."""
    from django.test import Client

    get_user_model().objects.create_user("chef", password=PASSWORD, is_staff=True)
    c = Client()
    assert c.login(username="chef", password=PASSWORD)
    return c


def url(org) -> str:
    return f"/api/crm/nextcloud/organizations/{org.id}/folder"


def put(client, address, body):
    return client.put(address, data=json.dumps(body), content_type="application/json")


# --- Pfad ------------------------------------------------------------------------


@pytest.mark.parametrize("eingabe, pfad", [
    ("/Kunden/Bäckerei Sonnenschein", "/Kunden/Bäckerei Sonnenschein"),
    ("Kunden/Bäckerei", "/Kunden/Bäckerei"),
    ("  //Kunden//Acme/ ", "/Kunden/Acme"),
    ("", ""),
])
def test_pfad_wird_gesaeubert(eingabe, pfad):
    assert clean_path(eingabe) == pfad


@pytest.mark.parametrize("eingabe", [
    "/Kunden/../Chef", "..", "/Kunden/./x", "/Kunden/a\x00b", "/Kunden/a\nb", "/Kunden/a\tb", "/Kunden/a\x85b",
    "C:\\Kunden", "/", "///", "/" + "x" * 201, "/a" * 201,
])
def test_pfad_wird_abgelehnt(eingabe):
    with pytest.raises(PathError):
        clean_path(eingabe)


# --- Endpunkte -----------------------------------------------------------------------


def test_ordner_eintragen_pruefen_anlegen_oeffnen(chef, welt, cloud):
    leer = chef.get(url(welt["org"])).json()
    assert (leer["status"], leer["path"], leer["connections"]) == ("none", "", [{"id": str(welt["verbindung"].id), "label": "Cloud"}])

    stand = put(chef, url(welt["org"]), {"path": "Kunden//Bäckerei Sonnenschein/"}).json()
    assert (stand["path"], stand["status"]) == ("/Kunden/Bäckerei Sonnenschein", "missing")
    assert stand["url"] == "https://cloud.example/index.php/apps/files/?dir=/Kunden/B%C3%A4ckerei%20Sonnenschein"
    assert OrganizationFolder.objects.get().user.username == "chef"

    angelegt = chef.post(url(welt["org"]) + "/create").json()
    assert angelegt["status"] == "folder"
    assert ("MKCOL", "/Kunden/Bäckerei Sonnenschein") in cloud.calls
    # Die Stufe davor gab es schon - 405 ist kein Fehler.
    assert ("MKCOL", "/Kunden") in cloud.calls

    # Schon da: kein zweites MKCOL.
    cloud.calls.clear()
    chef.post(url(welt["org"]) + "/create")
    assert not [c for c in cloud.calls if c[0] == "MKCOL"]

    # Leer: entfernt (in Nextcloud bleibt der Ordner).
    assert put(chef, url(welt["org"]), {"path": ""}).json()["status"] == "none"
    assert not OrganizationFolder.objects.exists()


def test_tiefer_pfad_legt_alle_stufen_an(chef, welt, cloud):
    put(chef, url(welt["org"]), {"path": "/Kunden/2026/Bäckerei"})
    assert chef.post(url(welt["org"]) + "/create").json()["status"] == "folder"
    assert {"/Kunden/2026", "/Kunden/2026/Bäckerei"} <= cloud.folders


def test_datei_statt_ordner_und_falscher_zugang(chef, welt, cloud):
    cloud.files["/Kunden/Bäckerei"] = b"x"
    assert put(chef, url(welt["org"]), {"path": "/Kunden/Bäckerei"}).json()["status"] == "file"
    Connection.objects.filter(pk=welt["verbindung"].pk).update(secret="falsch")
    stand = chef.get(url(welt["org"])).json()
    assert stand["status"] == "error" and "App-Passwort" in stand["detail"]
    assert chef.post(url(welt["org"]) + "/create").status_code == 502


@pytest.mark.parametrize("pfad", ["/Kunden/../../etc", "/Kunden/a\x00", "/Kunden\\x"])
def test_boeser_pfad_wird_nicht_gespeichert(chef, welt, cloud, pfad):
    assert put(chef, url(welt["org"]), {"path": pfad}).status_code == 400
    assert not OrganizationFolder.objects.exists()
    assert not cloud.calls


def test_unbekanntes_und_fremde_verbindung(chef, welt):
    assert chef.get("/api/crm/nextcloud/organizations/00000000-0000-0000-0000-000000000000/folder").status_code == 404
    assert chef.get("/api/crm/nextcloud/organizations/quatsch/folder").status_code == 404
    andere = Connection.objects.create(kind="nocodb", label="NocoDB", url="https://db.example", secret="x")
    assert put(chef, url(welt["org"]), {"path": "/Kunden/A", "connection_id": str(andere.id)}).status_code == 400
    assert chef.post(url(welt["org"]) + "/create").status_code == 409  # noch kein Pfad


def test_anlegen_nur_am_gespeicherten_pfad_einer_bekannten_organisation(chef, welt, cloud):
    org = welt["org"]
    put(chef, url(org), {"path": "/Kunden/Bäckerei"})
    cloud.calls.clear()
    # Unbekannte oder kaputte Kennung: 404, nichts in Nextcloud.
    for unknown in ("00000000-0000-0000-0000-000000000000", "quatsch"):
        assert chef.post(f"/api/crm/nextcloud/organizations/{unknown}/folder/create").status_code == 404
    assert not cloud.calls
    # Ein Pfad in der Anfrage zaehlt nicht - angelegt wird nur der gespeicherte.
    response = chef.post(f"/api/crm/nextcloud/organizations/{org.id}/folder/create",
                         data=json.dumps({"path": "/Anderswo"}), content_type="application/json")
    assert response.status_code == 200 and response.json()["status"] == "folder"
    assert [c for c in cloud.calls if c[0] == "MKCOL"] == [("MKCOL", "/Kunden"), ("MKCOL", "/Kunden/Bäckerei")]
    assert "/Anderswo" not in cloud.folders


def test_ohne_verbindung(chef, welt):
    Connection.objects.all().delete()
    assert put(chef, url(welt["org"]), {"path": "/Kunden/A"}).json()["status"] == "no_connection"
    assert organization_folder(welt["org"].id) is None


# --- Rechte ------------------------------------------------------------------------


def test_nur_wer_das_crm_sehen_darf(anna, welt, cloud, settings):
    write_access(settings.DATA_DIR, {"crm": ("vertrieb",)})  # anna ist nicht in „vertrieb“
    assert anna.get(url(welt["org"])).status_code == 403
    assert put(anna, url(welt["org"]), {"path": "/Kunden/A"}).status_code == 403
    assert anna.post(url(welt["org"]) + "/create").status_code == 403
    assert not OrganizationFolder.objects.exists() and not cloud.calls


def test_ohne_anmeldung(client, welt):
    assert client.get(url(welt["org"])).status_code in (401, 403)
    assert put(client, url(welt["org"]), {"path": "/Kunden/A"}).status_code in (401, 403)


def test_nur_lesen_ueber_db(anna, welt):
    """Die Tabelle ist nur lesbar - am Pfad vorbei laesst sich nichts schreiben."""
    antwort = anna.post("/api/db/crm_nextcloud_folders", data=json.dumps(
        {"organization_id": str(welt["org"].id), "path": "/../x"}), content_type="application/json")
    assert antwort.status_code in (403, 405)
    assert not OrganizationFolder.objects.exists()


# --- Fuer andere Module, aus heisst aus ----------------------------------------------------


def test_anbieter_fuer_andere_module(chef, welt, settings):
    assert organization_folder(welt["org"].id) is None
    put(chef, url(welt["org"]), {"path": "/Kunden/Bäckerei"})
    assert organization_folder(welt["org"].id) == {
        "connection_id": str(welt["verbindung"].id), "path": "/Kunden/Bäckerei",
        "url": "https://cloud.example/index.php/apps/files/?dir=/Kunden/B%C3%A4ckerei"}
    assert organization_folder("quatsch") is None

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"crm.nextcloud"})))
    assert organization_folder(welt["org"].id) is None
    assert chef.get(url(welt["org"])).status_code == 404
    assert OrganizationFolder.objects.exists()  # die Daten bleiben


def test_eine_verbindungsart_fuer_crm_und_deck(db):
    assert {"crm.nextcloud", "tickets.nextcloud_deck"} <= set(CONNECTION_KINDS["nextcloud"].modules)


def test_sicherung_nimmt_nur_saubere_pfade(welt):
    zweite = Organization.objects.create(user=welt["anna"], name="Zweite")
    dritte = Organization.objects.create(user=welt["anna"], name="Dritte")
    OrganizationFolder.objects.create(organization=welt["org"], path="/Kunden/Bleibt")
    daten = {"crm_nextcloud_folders": [
        {"organization_id": str(welt["org"].id), "path": "/Kunden/Ueberschrieben"},
        {"organization_id": str(zweite.id), "path": "Kunden//Zweite/"},
        {"organization_id": str(dritte.id), "path": "/Kunden/../etc"},
        {"organization_id": "00000000-0000-0000-0000-000000000000", "path": "/Kunden/Weg"},
    ]}
    assert NextcloudFolderBackup().restore(welt["anna"], daten, None, set()) == {"crm_nextcloud_folders": 1}
    assert dict(OrganizationFolder.objects.values_list("organization__name", "path")) == {
        "Bäckerei Sonnenschein": "/Kunden/Bleibt", "Zweite": "/Kunden/Zweite"}


# --- Nur Administratoren setzen Ordner, unter dem Wurzelordner ------------------------------


def settings_put(client, body):
    return client.put("/api/crm/nextcloud/settings", data=json.dumps(body), content_type="application/json")


def test_ohne_adminrecht_nur_lesen(anna, chef, welt, cloud):
    """Setzen, Aendern und Anlegen nur fuer Administratoren; den Stand sieht jedes Konto mit CRM."""
    assert put(anna, url(welt["org"]), {"path": "/Kunden/A"}).status_code == 403
    assert not OrganizationFolder.objects.exists()
    put(chef, url(welt["org"]), {"path": "/Kunden/A"})
    assert anna.get(url(welt["org"])).json()["status"] == "missing"
    assert put(anna, url(welt["org"]), {"path": ""}).status_code == 403
    assert anna.post(url(welt["org"]) + "/create").status_code == 403
    assert OrganizationFolder.objects.get().path == "/Kunden/A"
    assert not [c for c in cloud.calls if c[0] == "MKCOL"]


def test_lesen_prueft_nur_den_gespeicherten_pfad(anna, chef, welt, cloud):
    put(chef, url(welt["org"]), {"path": "/Kunden/A"})
    cloud.calls.clear()
    anna.get(url(welt["org"]), {"path": "/Privat"})
    assert cloud.calls == [("PROPFIND", "/Kunden/A")]


def test_wurzelordner(anna, chef, welt, cloud):
    assert settings_put(anna, {"root": "/Kunden"}).status_code == 403
    assert anna.get("/api/crm/nextcloud/settings").status_code == 403
    assert chef.get("/api/crm/nextcloud/settings").json() == {"root": ""}
    assert settings_put(chef, {"root": "Kunden/"}).json() == {"root": "/Kunden"}
    assert settings_put(chef, {"root": "/Kunden/../x"}).status_code == 400
    # Darunter geht, daneben und die Wurzel selbst nicht.
    assert put(chef, url(welt["org"]), {"path": "/Kunden/A"}).status_code == 200
    for pfad in ("/Privat/A", "/Kundenx/A", "/Kunden"):
        assert put(chef, url(welt["org"]), {"path": pfad}).status_code == 400, pfad
    # Ein Ordner von vorher ausserhalb wird nicht angelegt.
    OrganizationFolder.objects.filter(organization=welt["org"]).update(path="/Privat/A")
    assert chef.post(url(welt["org"]) + "/create").status_code == 400
    assert not [c for c in cloud.calls if c[0] == "MKCOL"]


def test_sicherung_achtet_den_wurzelordner(welt):
    from .models import FolderSettings

    FolderSettings.objects.update_or_create(pk=1, defaults={"root": "/Kunden"})
    zweite = Organization.objects.create(user=welt["anna"], name="Zweite")
    daten = {"crm_nextcloud_folders": [
        {"organization_id": str(welt["org"].id), "path": "/Privat/A"},
        {"organization_id": str(zweite.id), "path": "/Kunden/Zweite"},
    ]}
    assert NextcloudFolderBackup().restore(welt["anna"], daten, None, set()) == {"crm_nextcloud_folders": 1}


def test_mit_api_schluessel_abgewiesen(chef, welt):
    from django.test import RequestFactory

    from core.backend.platform.access import ApiKeyAuth, digest, new_secret
    from core.backend.platform.models import ApiKey

    secret = new_secret()
    ApiKey.objects.create(user=get_user_model().objects.get(username="chef"), name="Skript", scope=ApiKey.WRITE,
                          kind=ApiKey.KEY, prefix=secret[:10], key_hash=digest(secret))
    assert ApiKeyAuth().authenticate(RequestFactory().get(url(welt["org"])), secret) is None


def test_werkzeug_listet_den_ordner_der_organisation(welt, monkeypatch):
    """`crm_nextcloud_files` fuer KI-Chat und MCP: nur Namen, nur im Ordner der Organisation, nie darueber."""
    from core.backend.platform import local_tools
    from core.backend.registry import MCP_TOOLS

    gesehen = []

    def handler(request: httpx.Request):
        target = unquote(request.url.path)[len(DAV):].rstrip("/")
        gesehen.append((request.method, request.headers.get("Depth"), target))
        base = f"{DAV}/Kunden/Bäckerei Sonnenschein"
        eintraege = "".join(
            f'<d:response><d:href>{href}</d:href><d:propstat><d:prop>{typ}<d:getcontentlength>{groesse}'
            '</d:getcontentlength></d:prop></d:propstat></d:response>'
            for href, typ, groesse in ((base + "/", "<d:resourcetype><d:collection/></d:resourcetype>", 0),
                                       (base + "/Vertrag.pdf", "<d:resourcetype/>", 1234),
                                       (base + "/Fotos/", "<d:resourcetype><d:collection/></d:resourcetype>", 0)))
        return httpx.Response(207, content=f'<d:multistatus xmlns:d="DAV:">{eintraege}</d:multistatus>'.encode())

    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(handler))
    OrganizationFolder.objects.create(organization=welt["org"], path="/Kunden/Bäckerei Sonnenschein")
    tool = MCP_TOOLS["crm_nextcloud_files"]
    answer = local_tools.run(welt["anna"], tool, {"organization_id": str(welt["org"].pk)}, via="mcp")
    assert not answer["isError"], answer
    namen = {e["name"]: e for e in answer["structuredContent"]["entries"]}
    assert set(namen) == {"Vertrag.pdf", "Fotos"} and namen["Fotos"]["folder"] and namen["Vertrag.pdf"]["size"] == 1234
    assert gesehen[-1][:2] == ("PROPFIND", "1")

    # Nie ueber den Ordner hinaus, auch nicht mit ..
    for boese in ("..", "../Andere", "/etc"):
        answer = local_tools.run(welt["anna"], tool, {"organization_id": str(welt["org"].pk), "subfolder": boese}, via="mcp")
        assert answer["isError"] or answer["structuredContent"]["folder"].startswith("/Kunden/Bäckerei Sonnenschein")
