"""
Die Erweiterung `crm.gespraeche`: Gespraeche mit Rechten und je Unternehmen, Dateien (Typ, Grenze,
Namen, Ausliefern, Text, Nextcloud), Vorlagen, Einstellungen, MCP, Sicherung, Demo - und aus heisst aus.
"""

import io
import json
import zipfile
from urllib.parse import unquote

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.outbound import client as outbound
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.platform.models import Company, CompanyMember, Connection
from core.backend.registry.state import ModuleState, write_state
from modules.crm.public import Activity, Contact, Organization

from . import files, mcp_tools, options, storage, vorlagen
from .models import Conversation, ConversationFile, ConversationTemplate

PASSWORD = "Richtig-2026-x"
BASE = "/api/crm/gespraeche"
MP4 = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2" + b"\x00" * 200
VTT = """WEBVTT

NOTE erzeugt von Teams

1
00:00:01.000 --> 00:00:04.000
<v Anna>Guten Tag, hier ist Anna.

2
00:00:04.500 --> 00:00:08.000
<v Bert>Wir sprechen über das Angebot für Photovoltaik.
""".encode()


def send(client, method, path, body=None):
    if method == "get":
        return client.get(path)
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json")


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


def docx(text: str) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("[Content_Types].xml", "<Types/>")
        archive.writestr("word/document.xml", (
            '<?xml version="1.0"?><w:document xmlns:w="x"><w:body>'
            f'<w:p><w:r><w:t>{text}</w:t></w:r></w:p>'
            '<w:p><w:r><w:t xml:space="preserve">Zweiter &amp; Absatz</w:t></w:r></w:p>'
            '</w:body></w:document>'))
    return buffer.getvalue()


@pytest.fixture(autouse=True)
def ablage(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.USE_X_ACCEL_REDIRECT = False


@pytest.fixture
def welt(db):
    """Zwei Unternehmen: anna und bert im ersten, cora im zweiten; chef Admin in beiden."""
    erste = companies.first_company()
    # Ohne Gruppen gehoert niemand von selbst zum ersten Unternehmen - nur wer eingetragen ist.
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    User = get_user_model()
    anna = User.objects.create_user("anna", password=PASSWORD, first_name="Anna", last_name="Acker")
    bert = User.objects.create_user("bert", password=PASSWORD)
    cora = User.objects.create_user("cora", password=PASSWORD)
    chef = User.objects.create_user("chef", password=PASSWORD, is_staff=True)
    for user, company in ((anna, erste), (bert, erste), (cora, zweite), (chef, erste), (chef, zweite)):
        CompanyMember.objects.create(user=user, company=company)
    with acting_as(anna):
        acme = Organization.objects.create(user=anna, name="Acme", company=erste)
        weiss = Contact.objects.create(user=anna, organization=acme, first_name="Wanda", last_name="Weiß")
        Organization.objects.filter(pk=acme.pk).update(contact=weiss)
    with acting_as(cora):
        moto = Organization.objects.create(user=cora, name="Moto GmbH", company=zweite)
        fremd = Contact.objects.create(user=cora, organization=moto, last_name="Fremd")
    world = {"erste": erste, "zweite": zweite, "anna": anna, "bert": bert, "cora": cora, "chef": chef,
             "acme": acme, "weiss": weiss, "moto": moto, "fremd": fremd}
    kartei(world, "shared")  # das CRM merkt sich den Schalter kurz - jeder Test faengt gemeinsam an
    yield world
    kartei(world, "shared")


def kartei(world, mode):
    """Die Kundenkartei gemeinsam oder getrennt - ueber die API des CRM, wie ein Admin."""
    from django.test import Client

    admin = Client()
    login(admin, world["chef"])
    assert send(admin, "put", "/api/crm/settings", {"customer_file": mode}).status_code == 200


def anlegen(client, org, **extra):
    body = {"organization_id": str(org.pk), "kind": "closing", "occurred_at": "2026-10-28T10:00:00+01:00",
            "duration_minutes": 45, "notes": "Angebot besprochen", "outcome": "Zusage", **extra}
    return send(client, "post", f"{BASE}/conversations", body)


def hochladen(client, conversation_id, name, content):
    return client.post(f"{BASE}/conversations/{conversation_id}/files",
                       {"files": SimpleUploadedFile(name, content)})


# --- Gespraeche -----------------------------------------------------------------------------------


def test_anlegen_aendern_loeschen_mit_rechten(client, welt):
    login(client, welt["anna"])
    response = anlegen(client, welt["acme"], contact_ids=[str(welt["weiss"].pk)],
                       participant_ids=[welt["bert"].pk], link="https://meet.example/abc")
    assert response.status_code == 200, response.content
    row = response.json()
    assert (row["kind"], row["kind_label"], row["status_set"]) == ("closing", "Closing", "")
    assert [c["name"] for c in row["contacts"]] == ["Wanda Weiß"]
    assert [p["id"] for p in row["participants"]] == [welt["bert"].pk]
    # Die Chronik bekommt eine Notiz.
    entry = Activity.objects.get(pk=row["activity_id"])
    assert (entry.kind, entry.summary, entry.notes) == (Activity.NOTE, "Gespräch: Closing", "Ergebnis: Zusage")
    assert entry.company_id == welt["erste"].pk

    # Ein Kollege aendert; die Chronik zieht nach.
    login(client, welt["bert"])
    changed = send(client, "put", f"{BASE}/conversations/{row['id']}", {"next_step": "Vertrag senden"})
    assert changed.status_code == 200 and changed.json()["next_step"] == "Vertrag senden"
    assert "Nächster Schritt: Vertrag senden" in Activity.objects.get(pk=row["activity_id"]).notes
    # ... loeschen darf er nicht, der Admin schon - die Notiz geht mit.
    assert send(client, "delete", f"{BASE}/conversations/{row['id']}").status_code == 403
    login(client, welt["chef"])
    assert send(client, "delete", f"{BASE}/conversations/{row['id']}").status_code == 200
    assert not Conversation.objects.exists() and not Activity.objects.filter(pk=row["activity_id"]).exists()


def test_status_nur_mit_bestaetigung(client, welt):
    login(client, welt["anna"])
    anlegen(client, welt["acme"])
    assert Organization.objects.get(pk=welt["acme"].pk).status == "lead"
    row = anlegen(client, welt["acme"], set_status=True).json()
    assert row["status_set"] == "kunde"
    assert Organization.objects.get(pk=welt["acme"].pk).status == "kunde"


@pytest.mark.parametrize("extra", [
    {"link": "javascript:alert(1)"}, {"link": "ftp://x"}, {"kind": "gibtsnicht"}, {"duration_minutes": -5},
    {"occurred_at": "gestern"}, {"participant_ids": [999999]},
])
def test_falsche_werte(client, welt, extra):
    login(client, welt["anna"])
    assert anlegen(client, welt["acme"], **extra).status_code == 400


def test_kontakt_einer_anderen_organisation(client, welt):
    login(client, welt["chef"])
    assert anlegen(client, welt["acme"], contact_ids=[str(welt["fremd"].pk)]).status_code == 400


def test_ausgeschaltete_art_nicht_neu(client, welt):
    kinds = options.kinds()
    kinds[0]["enabled"] = False
    options.save({"kinds": kinds})
    login(client, welt["anna"])
    assert anlegen(client, welt["acme"], kind="opening").status_code == 400
    assert send(client, "get", f"{BASE}/options").json()["kinds"][0]["enabled"] is False


@pytest.mark.parametrize("mode", ["shared", "separate"])
def test_unternehmen_getrennt(client, welt, mode):
    kartei(welt, mode)
    login(client, welt["anna"])
    row = anlegen(client, welt["acme"]).json()
    login(client, welt["cora"])
    assert send(client, "get", f"{BASE}/conversations/{row['id']}").status_code == 404
    assert send(client, "get", f"{BASE}/conversations").json()["items"] == []
    assert client.get(f"/api/db/crm_gespraeche").json() == []
    assert send(client, "put", f"{BASE}/conversations/{row['id']}", {"notes": "x"}).status_code == 404
    if mode == "separate":
        # Eine fremde Organisation gibt es nicht.
        assert anlegen(client, welt["acme"]).status_code == 404
    else:
        # Gemeinsame Kartei: cora schreibt an Acme - das Gespraech gehoert ihrem Unternehmen.
        own = anlegen(client, welt["acme"]).json()
        assert own["company_id"] == str(welt["zweite"].pk)
        login(client, welt["anna"])
        assert [r["id"] for r in send(client, "get", f"{BASE}/conversations").json()["items"]] == [row["id"]]


# --- Dateien --------------------------------------------------------------------------------------


@pytest.fixture
def gespraech(client, welt):
    login(client, welt["anna"])
    return anlegen(client, welt["acme"]).json()


def test_transkript_ohne_zeitstempel_und_durchsuchbar(client, gespraech):
    response = hochladen(client, gespraech["id"], "teams.vtt", VTT)
    assert response.status_code == 200, response.content
    record = ConversationFile.objects.get()
    assert record.text == "Anna: Guten Tag, hier ist Anna.\nBert: Wir sprechen über das Angebot für Photovoltaik."
    assert (record.kind, record.content_type) == ("transcript", files.TEXT)
    found = send(client, "get", f"{BASE}/conversations?q=photovoltaik").json()
    assert [r["id"] for r in found["items"]] == [gespraech["id"]]
    assert "Photovoltaik" in found["items"][0]["match"]
    assert send(client, "get", f"{BASE}/conversations?q=windkraft").json()["items"] == []
    assert "Anna: Guten Tag" in client.get(f"{BASE}/files/{record.pk}/text").json()["text"]


def test_srt_und_docx(client, gespraech):
    srt = b"1\r\n00:00:01,000 --> 00:00:02,000\r\nHallo Welt\r\n\r\n2\r\n00:00:02,000 --> 00:00:03,000\r\nTschuess\r\n"
    assert hochladen(client, gespraech["id"], "a.srt", srt).status_code == 200
    assert hochladen(client, gespraech["id"], "b.docx", docx("Erster Absatz")).status_code == 200
    texts = dict(ConversationFile.objects.values_list("name", "text"))
    assert texts == {"a.srt": "Hallo Welt\nTschuess", "b.docx": "Erster Absatz\nZweiter & Absatz"}


@pytest.mark.parametrize("xml", [b"<w:p " * 200000, b"<w:p><w:t>" * 200000, b"<w:p><w:t " * 200000])
def test_docx_ohne_schliessende_tags_schnell(xml):
    import time
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", xml)
    started = time.perf_counter()
    files.docx_text(io.BytesIO(buffer.getvalue()))
    assert time.perf_counter() - started < 1


def test_docx_absaetze_und_leere():
    xml = (b'<w:body><w:p/><w:p w:rsidR="1"><w:pPr/><w:r><w:t>A</w:t><w:tab/><w:t>B</w:t></w:r></w:p>'
           b'<w:p w:x="2"/><w:tbl><w:p><w:t xml:space="preserve">C &lt;1&gt;</w:t><w:br/></w:p></w:tbl>')
    assert files._docx_paragraphs(xml) == ["", "A\tB", "", "C <1>\n"]


@pytest.mark.parametrize("name, content", [
    ("aufnahme.mp4", b"<html><script>alert(1)</script></html>"),
    ("transkript.pdf", b"PK\x03\x04 kein pdf"),
    ("notiz.txt", b"MZ\x90\x00\x03\x00\x00\x00"),
    ("programm.exe", b"MZ\x90\x00"),
    ("seite.html", b"<html></html>"),
    ("bild.svg", b"<svg/>"),
    ("word.docx", b"PK\x03\x04 kein zip"),
])
def test_falscher_typ_abgelehnt(client, gespraech, name, content):
    assert hochladen(client, gespraech["id"], name, content).status_code == 400
    assert not ConversationFile.objects.exists()


def test_zu_gross_abgelehnt(client, gespraech, monkeypatch):
    options.save({"max_mb": 1})
    big = MP4 + b"\x00" * (1024 * 1024)
    assert hochladen(client, gespraech["id"], "gross.mp4", big).status_code == 400
    # Viel zu gross: schon an der Laenge der Anfrage, bevor Django sie liest.
    monkeypatch.setattr(files, "MAX_FILES", 1)
    huge = MP4 + b"\x00" * (3 * 1024 * 1024)
    assert hochladen(client, gespraech["id"], "riesig.mp4", huge).status_code == 413
    assert not ConversationFile.objects.exists()


def test_grenze_der_anfrage_aus_den_verbleibenden_dateien(client, gespraech, monkeypatch):
    url = f"{BASE}/conversations/{gespraech['id']}/files"
    options.save({"max_mb": 1})
    # Mehr als MAX_PER_REQUEST Dateien in einer Anfrage: abgelehnt, nichts gespeichert.
    many = [SimpleUploadedFile(f"t{i}.txt", b"Hallo") for i in range(files.MAX_PER_REQUEST + 1)]
    assert client.post(url, {"files": many}).status_code == 400
    assert not ConversationFile.objects.exists()
    # Die Laenge zaehlt nur die Dateien, die noch passen: eine frei -> 1 MB plus Formular.
    monkeypatch.setattr(files, "MAX_FILES", 1)
    response = client.post(url, {"files": SimpleUploadedFile("a.txt", b"x")}, CONTENT_LENGTH=str(3 * 1024 * 1024))
    assert response.status_code == 413
    assert hochladen(client, gespraech["id"], "a.txt", b"Hallo").status_code == 200
    # Voll: abgelehnt, bevor etwas gelesen wird.
    voll = client.post(url, {"files": SimpleUploadedFile("b.txt", b"x")}, CONTENT_LENGTH=str(10 * 1024 * 1024 * 1024))
    assert voll.status_code == 400
    assert ConversationFile.objects.count() == 1


def test_pfad_tricks_im_namen(client, gespraech):
    assert hochladen(client, gespraech["id"], "../../etc/pass:wd.txt", b"Hallo").status_code == 200
    record = ConversationFile.objects.get()
    assert record.name == "pass_wd.txt"
    assert record.file.name.startswith("crm_gespraeche/") and ".." not in record.file.name
    assert files.clean_name("..\\..\\x.mp4") == "x.mp4"
    assert files.clean_name("...versteckt.txt") == "versteckt.txt"
    assert files.clean_name("a\x00b\nc.vtt") == "a_b_c.vtt"


def test_ausliefern_nur_mit_recht_und_nie_als_seite(client, welt, gespraech):
    assert hochladen(client, gespraech["id"], "film.mp4", MP4).status_code == 200
    assert hochladen(client, gespraech["id"], "notizen.docx", docx("x")).status_code == 200
    video = ConversationFile.objects.get(name="film.mp4")
    response = client.get(f"{BASE}/files/{video.pk}")
    assert response.status_code == 200
    assert (response["Content-Type"], response["X-Content-Type-Options"], response["Content-Security-Policy"]) == (
        "video/mp4", "nosniff", "sandbox")
    assert response["Content-Disposition"].startswith("inline;")
    assert b"".join(response.streaming_content) == MP4
    # Spulen: ein Bereich.
    part = client.get(f"{BASE}/files/{video.pk}", HTTP_RANGE="bytes=4-11")
    assert part.status_code == 206 and part["Content-Range"] == f"bytes 4-11/{len(MP4)}"
    assert b"".join(part.streaming_content) == b"ftypisom"
    assert client.get(f"{BASE}/files/{video.pk}?download=true")["Content-Disposition"].startswith("attachment;")
    word = ConversationFile.objects.get(name="notizen.docx")
    assert client.get(f"{BASE}/files/{word.pk}")["Content-Disposition"].startswith("attachment;")
    # Ein anderes Unternehmen sieht sie nicht.
    login(client, welt["cora"])
    assert client.get(f"{BASE}/files/{video.pk}").status_code == 404
    assert send(client, "delete", f"{BASE}/files/{video.pk}").status_code == 404
    assert hochladen(client, gespraech["id"], "x.txt", b"x").status_code == 404


def test_datei_loeschen_entfernt_sie(client, welt, gespraech, django_capture_on_commit_callbacks):
    hochladen(client, gespraech["id"], "a.txt", b"Hallo")
    record = ConversationFile.objects.get()
    stored = record.file.path
    login(client, welt["bert"])
    assert send(client, "delete", f"{BASE}/files/{record.pk}").status_code == 403
    login(client, welt["anna"])
    with django_capture_on_commit_callbacks(execute=True):
        assert send(client, "delete", f"{BASE}/files/{record.pk}").status_code == 200
    import os

    assert not os.path.exists(stored)


class FakeCloud:
    """Die Dateien eines Nextcloud-Benutzers - MKCOL, PUT mit If-None-Match, GET mit Range."""

    DAV = "/remote.php/dav/files/cloud-user"

    def __init__(self):
        self.folders = {"/", "/Kunden", "/Kunden/Acme"}
        self.files: dict[str, bytes] = {}

    def handler(self, request: httpx.Request):
        if request.headers.get("authorization") != httpx.BasicAuth("cloud-user", "app-pass")._auth_header:
            return httpx.Response(401)
        path = unquote(request.url.path)[len(self.DAV):].rstrip("/") or "/"
        if request.method == "MKCOL":
            if path in self.folders:
                return httpx.Response(405)
            self.folders.add(path)
            return httpx.Response(201)
        if request.method == "PUT":
            assert request.headers["If-None-Match"] == "*"
            if path in self.files:
                return httpx.Response(412)
            self.files[path] = request.read()
            return httpx.Response(201, headers={"OC-FileId": "00000042ocabc"})
        if request.method == "GET":
            data = self.files.get(path)
            if data is None:
                return httpx.Response(404)
            wanted = request.headers.get("Range", "")
            if wanted.startswith("bytes="):
                start, end = wanted[6:].split("-")
                chunk = data[int(start):int(end) + 1]
                return httpx.Response(206, content=chunk, headers={
                    "Content-Range": f"bytes {start}-{end}/{len(data)}", "Content-Length": str(len(chunk))})
            return httpx.Response(200, content=data, headers={"Content-Length": str(len(data))})
        return httpx.Response(405)


def test_ablage_im_kundenordner(client, welt, gespraech, monkeypatch):
    cloud = FakeCloud()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(cloud.handler))
    verbindung = Connection.objects.create(kind="nextcloud", label="Cloud", url="https://cloud.example",
                                           secret="app-pass", options={"username": "cloud-user"})
    monkeypatch.setattr(storage, "organization_folder", lambda org: {
        "connection_id": str(verbindung.pk), "path": "/Kunden/Acme", "url": "https://cloud.example/x"})
    assert send(client, "get", f"{BASE}/options?organization_id={welt['acme'].pk}").json()["target"] == {
        "storage": "nextcloud", "path": "/Kunden/Acme"}
    assert hochladen(client, gespraech["id"], "film.mp4", MP4).status_code == 200
    assert hochladen(client, gespraech["id"], "film.mp4", MP4).status_code == 200
    folder = "/Kunden/Acme/Gespräche/2026-10-28 Closing"
    assert folder in cloud.folders
    assert set(cloud.files) == {f"{folder}/film.mp4", f"{folder}/film (2).mp4"}
    record = ConversationFile.objects.order_by("created_at").first()
    assert (record.storage, record.nextcloud_url, bool(record.file)) == (
        "nextcloud", "https://cloud.example/index.php/f/42", False)
    # Abspielen: durchgereicht, mit Bereich.
    part = client.get(f"{BASE}/files/{record.pk}", HTTP_RANGE="bytes=4-11")
    assert part.status_code == 206 and b"".join(part.streaming_content) == b"ftypisom"
    assert part["X-Content-Type-Options"] == "nosniff" and part["Content-Security-Policy"] == "sandbox"
    # Ablage „lokal“: trotz Kundenordner auf den Server.
    options.save({"storage": "local"})
    assert hochladen(client, gespraech["id"], "c.txt", b"x").status_code == 200
    assert ConversationFile.objects.get(name="c.txt").storage == "local"


def test_nextcloud_scheitert_nichts_gespeichert(client, welt, gespraech, monkeypatch):
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(lambda request: httpx.Response(401)))
    verbindung = Connection.objects.create(kind="nextcloud", label="Cloud", url="https://cloud.example",
                                           secret="falsch", options={"username": "cloud-user"})
    monkeypatch.setattr(storage, "organization_folder", lambda org: {
        "connection_id": str(verbindung.pk), "path": "/Kunden/Acme", "url": ""})
    assert hochladen(client, gespraech["id"], "a.txt", b"x").status_code == 502
    assert not ConversationFile.objects.exists()


# --- Vorlagen -------------------------------------------------------------------------------------


def test_vorlagen_mitgeliefert_und_platzhalter(client, welt):
    login(client, welt["anna"])
    templates = send(client, "get", f"{BASE}/templates?kind=closing").json()
    assert [t["name"] for t in templates] == ["Closing – Abschluss"] and templates[0]["is_default"]
    vorlage = templates[0]["id"]
    text = send(client, "post", f"{BASE}/templates/{vorlage}/render", {
        "organization_id": str(welt["acme"].pk), "kind": "closing", "occurred_at": "2026-10-28T10:00:00+01:00",
        "participant_ids": [welt["bert"].pk]}).json()["text"]
    assert text.startswith("## Closing mit Acme am 28.10.2026\nGesprächspartner: Wanda Weiß")
    # Eine Vorlage, die es nicht gibt (oder keine Kennung ist): 404, nichts gefüllt.
    for unknown in ("00000000-0000-0000-0000-000000000000", "kaputt"):
        assert send(client, "post", f"{BASE}/templates/{unknown}/render",
                    {"organization_id": str(welt["acme"].pk)}).status_code == 404
    # Fremde Organisation: 404.
    kartei(welt, "separate")
    login(client, welt["cora"])
    assert send(client, "post", f"{BASE}/templates/{vorlage}/render",
                {"organization_id": str(welt["acme"].pk)}).status_code == 404


def test_platzhalter_nur_per_regex():
    values = {"organisation": "{datum}", "datum": "heute"}
    assert vorlagen.render("{organisation} {unbekannt} {__class__} {Datum} { datum }", values) == \
        "{datum}   {Datum} { datum }"


def test_vorlagen_verwalten_nur_admins(client, welt):
    login(client, welt["anna"])
    assert send(client, "post", f"{BASE}/templates", {"name": "Meine", "kind": "opening"}).status_code == 403
    template = ConversationTemplate.objects.first()
    assert send(client, "put", f"{BASE}/templates/{template.pk}", {"name": "x"}).status_code == 403
    assert send(client, "delete", f"{BASE}/templates/{template.pk}").status_code == 403
    login(client, welt["chef"])
    # Fuer alle: chef gehoert zu allen Unternehmen.
    created = send(client, "post", f"{BASE}/templates", {"name": "Neu", "kind": "opening", "body": "Hallo {organisation}",
                                                          "is_default": True}).json()
    assert created["company_id"] is None and created["is_default"]
    defaults = ConversationTemplate.objects.filter(kind="opening", company=None, is_default=True)
    assert [t.name for t in defaults] == ["Neu"]
    # Nur fuer OpenMoto - anna sieht sie nicht.
    own = send(client, "post", f"{BASE}/templates", {"name": "Nur OM", "kind": "setting",
                                                      "company_id": str(welt["zweite"].pk)}).json()
    login(client, welt["anna"])
    assert "Nur OM" not in [t["name"] for t in send(client, "get", f"{BASE}/templates").json()]
    login(client, welt["cora"])
    assert "Nur OM" in [t["name"] for t in send(client, "get", f"{BASE}/templates").json()]
    assert own["company_id"] == str(welt["zweite"].pk)


# --- Einstellungen, Demo --------------------------------------------------------------------------


def test_einstellungen_nur_admins(client, welt):
    login(client, welt["anna"])
    assert client.get(f"{BASE}/einstellungen").status_code == 403
    assert send(client, "put", f"{BASE}/einstellungen", {"max_mb": 4000}).status_code == 403
    login(client, welt["chef"])
    assert send(client, "put", f"{BASE}/einstellungen", {"max_mb": 4000}).status_code == 400
    saved = send(client, "put", f"{BASE}/einstellungen", {"max_mb": 100, "storage": "local", "kinds": [
        {"key": "opening", "label": "Erstgespräch"}, {"label": "Workshop Ö", "tone": 9}]}).json()
    assert saved["max_mb"] == 100 and saved["storage"] == "local"
    assert [(k["key"], k["label"], k["tone"]) for k in saved["kinds"]] == [
        ("opening", "Erstgespräch", 1), ("workshop_oe", "Workshop Ö", 5)]


def test_demo_konto_schreibt_daten_aber_keine_einstellungen(client, welt, settings):
    from core.backend.platform import demo

    settings.DEMO = True
    demo.mark_accounts([welt["chef"]])
    login(client, welt["chef"])
    assert anlegen(client, welt["acme"]).status_code == 200
    assert send(client, "post", f"{BASE}/templates", {"name": "Demo"}).status_code == 200
    response = send(client, "put", f"{BASE}/einstellungen", {"max_mb": 2000})
    assert response.status_code == 403 and response.json().get("demo") is True


# --- MCP, Sicherung -------------------------------------------------------------------------------


def test_mcp_wie_die_api(welt):
    with acting_as(welt["anna"]):
        created = mcp_tools.gespraeche_create(welt["anna"], {
            "organization_id": str(welt["acme"].pk), "kind": "opening", "notes": "Erstes Gespräch über Solar"})
    listed = mcp_tools.gespraeche_list(welt["anna"], {"q": "solar"})
    assert [i["id"] for i in listed["items"]] == [created["id"]]
    assert mcp_tools.gespraeche_get(welt["anna"], {"id": created["id"]})["notes"] == "Erstes Gespräch über Solar"
    from core.backend.registry import McpToolError

    with pytest.raises(McpToolError):
        mcp_tools.gespraeche_get(welt["cora"], {"id": created["id"]})
    assert mcp_tools.gespraeche_list(welt["cora"], {})["items"] == []
    with pytest.raises(McpToolError):
        mcp_tools.gespraeche_create(welt["anna"], {"organization_id": str(welt["acme"].pk), "kind": "opening",
                                                   "link": "javascript:x"})


def test_sicherung_im_rundlauf(client, welt, gespraech):
    hochladen(client, gespraech["id"], "teams.vtt", VTT)
    chef = welt["chef"]
    data, stored = {}, {}
    for name, table, queryset in export_tables(chef):
        if name.startswith("crm_gespraeche"):
            data[name] = [row_to_dict(row, table) for row in queryset]
    record = ConversationFile.objects.get()
    stored[record.file.name] = record.file.read()
    assert len(data["crm_gespraeche"]) == 1 and len(data["crm_gespraeche_templates"]) == 4
    Conversation.objects.all().delete()
    ConversationTemplate.objects.all().delete()
    written = restore_atomically(chef, data, lambda path: stored.get(path))
    assert written["crm_gespraeche"] == 1 and written["crm_gespraeche_files"] == 1
    assert ConversationFile.objects.get().text.startswith("Anna: Guten Tag")
    assert ConversationTemplate.objects.filter(company=None).count() == 4


# --- Aus heisst aus -------------------------------------------------------------------------------


@pytest.mark.parametrize("aus", ["crm.gespraeche", "crm"])
def test_aus_heisst_aus(client, welt, gespraech, settings, aus, django_capture_on_commit_callbacks):
    hochladen(client, gespraech["id"], "a.txt", b"Hallo")
    record = ConversationFile.objects.get()
    path = record.file.path
    write_state(settings.DATA_DIR, ModuleState(("crm",), frozenset({aus})))
    assert send(client, "get", f"{BASE}/conversations").status_code == 404
    assert anlegen(client, welt["acme"]).status_code == 404
    assert client.get(f"{BASE}/files/{record.pk}").status_code == 404
    assert client.get(f"{BASE}/einstellungen").status_code == 404
    assert client.get("/api/db/crm_gespraeche").status_code == 404
    from core.backend.platform.backup import contributions
    from core.backend.registry import MCP_TOOLS
    from core.backend.registry.state import is_enabled

    assert not is_enabled(MCP_TOOLS["gespraeche_list"].module)
    assert "crm.gespraeche" not in [getattr(c, "module", "") for c in contributions(welt["chef"])]
    # Die eine Ausnahme: Aufraeumen laeuft auch bei „aus“ (`cleanup=True`) - geht die Zeile endgueltig,
    # geht die Datei mit (Datenschutz). Sonst laeuft nichts.
    with django_capture_on_commit_callbacks(execute=True):
        record.delete()
    import os

    assert not os.path.exists(path)
    # Wieder an - alles zurueck, ohne Neustart.
    write_state(settings.DATA_DIR, ModuleState(("crm",), frozenset()))
    assert send(client, "get", f"{BASE}/conversations").status_code == 200


@pytest.mark.parametrize("aus", ["crm.gespraeche", "crm"])
def test_aus_organisation_endgueltig_geloescht_dateien_weg(client, welt, gespraech, settings, aus,
                                                          django_capture_on_commit_callbacks):
    """Erweiterung (oder CRM) aus, Organisation aus dem Papierkorb geloescht: die Dateien der Gespraeche gehen mit."""
    import os

    from core.backend.database.trash import purge

    hochladen(client, gespraech["id"], "a.txt", b"Hallo")
    path = ConversationFile.objects.get().file.path
    write_state(settings.DATA_DIR, ModuleState(("crm",), frozenset({aus})))
    with acting_as(welt["anna"]):
        Organization.objects.get(pk=welt["acme"].pk).delete()
    assert os.path.exists(path)  # im Papierkorb bleibt alles
    with django_capture_on_commit_callbacks(execute=True):
        assert purge(Organization, [welt["acme"].pk]) == 1
    assert not ConversationFile.objects.exists() and not os.path.exists(path)
    write_state(settings.DATA_DIR, ModuleState(("crm",), frozenset()))


def test_untertitel_ohne_spitze_klammer_zu_bleiben_linear():
    import time

    start = time.perf_counter()
    assert files.captions("WEBVTT\n\n00:00.000 --> 00:01.000\n<v Anna>Hallo <b>du</b>\n") == "Anna: Hallo du"
    files.captions("WEBVTT\n\n00:00.000 --> 00:01.000\n" + "<v a" * 40_000 + "\n")
    assert time.perf_counter() - start < 1.0
