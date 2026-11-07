"""Deck 0.2: Anhaenge in den Nextcloud-Ordner des Kunden und an die Karte - nie im Request, nie ueberschreiben."""

import json
import re
from urllib.parse import unquote

import httpx
import pytest
from django.apps import apps
from django.core.files.uploadedfile import SimpleUploadedFile

from core.backend.outbound import client as outbound
from core.backend.registry import SCHEDULES
from core.backend.registry.state import ModuleState, write_state
from modules.crm.public import organization_folder
from modules.tickets.public import add_external_attachment

from . import sync
from .models import DeckSettings, Outbox
from .test_deck import PASSWORD, FakeDeck, kunde, welt  # noqa: F401 - Fixtures
from .webdav import clean_folder, file_name

Ticket = apps.get_model("tickets", "Ticket")
TicketAttachment = apps.get_model("tickets", "TicketAttachment")
OrganizationFolder = apps.get_model("crm_nextcloud", "OrganizationFolder")
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
DAV = "/remote.php/dav/files/deck"
ATTACH = re.compile(r"/index.php/apps/deck/api/v1\.1/boards/7/stacks/(\d+)/cards/(\d+)/attachments")


class FakeCloud(FakeDeck):
    """Deck und die Dateien des Benutzers `deck` - WebDAV wie Nextcloud, Anhaenge an Karten (API v1.1)."""

    def __init__(self):
        super().__init__()
        self.folders = {"/", "/Kunden", "/Kunden/Acme"}
        self.files: dict[str, bytes] = {}
        self.card_files: list[dict] = []
        #: Was Deck auf einen Anhang antwortet - 200, oder etwa 404 (Deck zu alt), 503 (gestoert).
        self.attach_status = 200
        self.next_file = 4711

    def handler(self, request: httpx.Request):
        if self.down:
            raise httpx.ConnectError("weg", request=request)
        path = unquote(request.url.path)
        if path.startswith(DAV):
            return self.dav(request, path[len(DAV):].rstrip("/") or "/")
        if m := ATTACH.fullmatch(path):
            assert request.headers.get("OCS-APIRequest") == "true"
            if self.attach_status != 200:
                return httpx.Response(self.attach_status)
            body = request.read()
            assert b'name="type"\r\n\r\nfile' in body
            name = re.search(rb'name="file"; filename="([^"]+)"', body).group(1).decode()
            self.card_files.append({"stack": int(m[1]), "card": int(m[2]), "name": name, "png": PNG in body})
            return httpx.Response(200, json={"id": len(self.card_files), "type": "file", "data": name})
        return super().handler(request)

    def dav(self, request: httpx.Request, target: str):
        if request.headers.get("authorization") != httpx.BasicAuth("deck", "app-pass")._auth_header:
            return httpx.Response(401)
        parent = target.rsplit("/", 1)[0] or "/"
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
            self.next_file += 1
            return httpx.Response(201, headers={"OC-FileId": f"{self.next_file:08d}ocabc123"})
        return httpx.Response(405)


@pytest.fixture
def deck(monkeypatch):
    """Ersetzt `deck` aus `test_deck` - mit Dateien."""
    fake = FakeCloud()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    return fake


@pytest.fixture
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def ordner(welt):
    return OrganizationFolder.objects.create(organization=welt["acme"], path="/Kunden/Acme")


@pytest.fixture
def team(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    return client


def neues_ticket(welt, capture, title="Drucker", **extra):
    with capture(execute=True):
        return Ticket.objects.create(user=welt["admin"], title=title, organization=welt["acme"], **extra)


def hochladen(client, ticket, capture, name="foto.png", event_id=""):
    with capture(execute=True):
        antwort = client.post(f"/api/tickets/{ticket.id}/attachments",
                              {"files": [SimpleUploadedFile(name, PNG)], "event_id": event_id})
    assert antwort.status_code == 200, antwort.content
    return antwort.json()[0]


# --- Namen und Pfade -------------------------------------------------------------------


def test_dateiname_mit_nummer_und_gesaeubert():
    assert file_name("O1T4", "foto.png") == "O1T4 foto.png"
    assert file_name("O1T4", "../../etc/passwd") == "O1T4 passwd"
    assert file_name("O1T4", "C:\\Users\\x\\a:b*c?.pdf") == "O1T4 a_b_c_.pdf"
    assert file_name("", ".htaccess") == "htaccess"
    assert file_name("O1T4", "zeile\nzwei\x00.txt") == "O1T4 zeile_zwei_.txt"
    lang = file_name("O1T4", "x" * 300 + ".jpeg")
    assert len(lang) == 200 and lang.endswith(".jpeg")


@pytest.mark.parametrize("wert, ergebnis", [("Inbox", "Inbox"), ("/Eingang/Portal/", "Eingang/Portal"), ("", "")])
def test_unterordner(wert, ergebnis):
    assert clean_folder(wert) == ergebnis


@pytest.mark.parametrize("wert", ["..", "Inbox/../..", "a\x00", "a\nb", "a\\b", "x" * 101])
def test_unterordner_abgelehnt(wert):
    with pytest.raises(ValueError):
        clean_folder(wert)


# --- In den Ordner und an die Karte ------------------------------------------------------------


def test_anhang_in_inbox_und_an_die_karte(team, welt, deck, ordner, media, django_capture_on_commit_callbacks):
    ticket = neues_ticket(welt, django_capture_on_commit_callbacks)
    karte = int(Ticket.objects.get(pk=ticket.pk).external_id)
    hochladen(team, ticket, django_capture_on_commit_callbacks)
    # Nicht im Request: der Anhang wartet auf seine Aufgabe.
    assert Outbox.objects.filter(kind=Outbox.ATTACHMENT).count() == 1
    assert not deck.files and not deck.card_files
    assert SCHEDULES["tickets.nextcloud_deck.attachments"].interval_minutes() == 1

    assert sync.send_attachments() == "Anhänge gesendet 1"
    nummer = Ticket.objects.get(pk=ticket.pk).display_id
    assert "/Kunden/Acme/Inbox" in deck.folders  # angelegt, weil sie fehlte
    assert deck.files == {f"/Kunden/Acme/Inbox/{nummer} foto.png": PNG}
    assert deck.card_files == [{"stack": 10, "card": karte, "name": f"{nummer} foto.png", "png": True}]
    assert not Outbox.objects.exists()
    assert SCHEDULES["tickets.nextcloud_deck.attachments"].interval_minutes() == 0


def test_nie_ueberschreiben(team, welt, deck, ordner, media, django_capture_on_commit_callbacks):
    ticket = neues_ticket(welt, django_capture_on_commit_callbacks)
    nummer = Ticket.objects.get(pk=ticket.pk).display_id
    deck.folders.add("/Kunden/Acme/Inbox")
    deck.files[f"/Kunden/Acme/Inbox/{nummer} foto.png"] = b"alt"
    deck.files[f"/Kunden/Acme/Inbox/{nummer} foto (2).png"] = b"auch alt"
    hochladen(team, ticket, django_capture_on_commit_callbacks)
    sync.send_attachments()
    assert deck.files[f"/Kunden/Acme/Inbox/{nummer} foto.png"] == b"alt"
    assert deck.files[f"/Kunden/Acme/Inbox/{nummer} foto (2).png"] == b"auch alt"
    assert deck.files[f"/Kunden/Acme/Inbox/{nummer} foto (3).png"] == PNG
    assert deck.card_files[0]["name"] == f"{nummer} foto (3).png"


def test_eigener_unterordner(team, welt, deck, ordner, media, django_capture_on_commit_callbacks):
    DeckSettings.objects.filter(pk=1).update(attachment_folder="Eingang/Portal")
    ticket = neues_ticket(welt, django_capture_on_commit_callbacks)
    hochladen(team, ticket, django_capture_on_commit_callbacks)
    sync.send_attachments()
    assert {"/Kunden/Acme/Eingang", "/Kunden/Acme/Eingang/Portal"} <= deck.folders
    assert list(deck.files)[0].startswith("/Kunden/Acme/Eingang/Portal/")


def test_deck_nimmt_den_anhang_nicht_kommentar_mit_link(team, welt, deck, ordner, media, django_capture_on_commit_callbacks):
    deck.attach_status = 404  # Deck ohne API v1.1
    ticket = neues_ticket(welt, django_capture_on_commit_callbacks)
    karte = int(Ticket.objects.get(pk=ticket.pk).external_id)
    hochladen(team, ticket, django_capture_on_commit_callbacks)
    sync.send_attachments()
    nummer = Ticket.objects.get(pk=ticket.pk).display_id
    kommentar = deck.comments[karte][-1]["message"]
    assert kommentar == f"Anhang aus der WebSuite: {nummer} foto.png – https://cloud.example/index.php/f/4712"
    assert not Outbox.objects.exists()
    # Der Abgleich holt den Hinweis nicht als Antwort ins Ticket (der Kunde saehe sonst den Link).
    sync.run()
    assert not ticket.events.filter(kind="comment").exists()


def test_deck_gestoert_wird_wiederholt_ohne_doppelte_datei(team, welt, deck, ordner, media, django_capture_on_commit_callbacks):
    deck.attach_status = 503
    ticket = neues_ticket(welt, django_capture_on_commit_callbacks)
    hochladen(team, ticket, django_capture_on_commit_callbacks)
    with pytest.raises(Exception):
        sync.send_attachments()
    eintrag = Outbox.objects.get()
    assert eintrag.attempts == 1 and eintrag.state["file"].endswith("foto.png")
    assert len(deck.files) == 1
    deck.attach_status = 200
    sync.send_attachments()
    assert len(deck.files) == 1 and len(deck.card_files) == 1
    assert not Outbox.objects.exists()


def test_ohne_kundenordner_nur_an_die_karte(team, welt, deck, media, django_capture_on_commit_callbacks):
    ticket = neues_ticket(welt, django_capture_on_commit_callbacks)
    hochladen(team, ticket, django_capture_on_commit_callbacks)
    sync.send_attachments()
    assert not deck.files and len(deck.card_files) == 1


def test_ohne_ordner_und_ohne_kartenanhang_kommentar_ohne_link(team, welt, deck, media, django_capture_on_commit_callbacks):
    deck.attach_status = 400
    ticket = neues_ticket(welt, django_capture_on_commit_callbacks)
    karte = int(Ticket.objects.get(pk=ticket.pk).external_id)
    hochladen(team, ticket, django_capture_on_commit_callbacks)
    sync.send_attachments()
    nummer = Ticket.objects.get(pk=ticket.pk).display_id
    assert deck.comments[karte][-1]["message"] == f"Anhang aus der WebSuite: {nummer} foto.png – nur in der WebSuite, am Ticket {nummer}"


def test_oeffentliche_antwort_ja_interne_notiz_nein(team, welt, deck, ordner, media, django_capture_on_commit_callbacks):
    ticket = neues_ticket(welt, django_capture_on_commit_callbacks)
    with django_capture_on_commit_callbacks(execute=True):
        antwort = team.post(f"/api/tickets/{ticket.id}/comments", data=json.dumps({"body": "Anbei", "public": True}),
                            content_type="application/json").json()
        notiz = team.post(f"/api/tickets/{ticket.id}/comments", data=json.dumps({"body": "intern"}),
                          content_type="application/json").json()
    hochladen(team, ticket, django_capture_on_commit_callbacks, "antwort.png", antwort["id"])
    hochladen(team, ticket, django_capture_on_commit_callbacks, "geheim.png", notiz["id"])
    sync.send_attachments()
    assert [f["name"].split(" ", 1)[1] for f in deck.card_files] == ["antwort.png"]
    assert all("geheim" not in path for path in deck.files)


def test_eingespieltes_geht_nicht_zurueck(welt, deck, ordner, media, django_capture_on_commit_callbacks):
    ticket = neues_ticket(welt, django_capture_on_commit_callbacks)
    with django_capture_on_commit_callbacks(execute=True):
        assert add_external_attachment(ticket.pk, "nextcloud_deck", "deck-1", name="von-drueben.png", content=PNG)
    assert TicketAttachment.objects.get().source == "nextcloud_deck"
    assert not Outbox.objects.filter(kind=Outbox.ATTACHMENT).exists()


def test_portal_anhang(kunde, welt, deck, ordner, media, django_capture_on_commit_callbacks):  # noqa: F811
    with django_capture_on_commit_callbacks(execute=True):
        neu = kunde.post("/api/portal/tickets", data=json.dumps({"title": "Mit Foto", "description": "Siehe Bild"}),
                         content_type="application/json").json()
    with django_capture_on_commit_callbacks(execute=True):
        assert kunde.post(f"/api/portal/tickets/{neu['id']}/attachments",
                          {"files": [SimpleUploadedFile("foto.png", PNG)]}).status_code == 200
    assert not deck.files  # nie im Request des Kunden
    sync.send_attachments()
    assert list(deck.files) == [f"/Kunden/Acme/Inbox/{neu['number']} foto.png"]
    assert len(deck.card_files) == 1


# --- Aus heisst aus -----------------------------------------------------------------------


def _abschalten(settings, name):
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({name})))


def test_crm_ordner_aus_nur_karte(team, welt, deck, ordner, media, settings, django_capture_on_commit_callbacks):
    _abschalten(settings, "crm.nextcloud")
    assert organization_folder(welt["acme"].id) is None
    ticket = neues_ticket(welt, django_capture_on_commit_callbacks)
    hochladen(team, ticket, django_capture_on_commit_callbacks)
    sync.send_attachments()
    assert not deck.files and len(deck.card_files) == 1


def test_deck_aus_nichts(team, welt, deck, ordner, media, settings, django_capture_on_commit_callbacks):
    ticket = neues_ticket(welt, django_capture_on_commit_callbacks)
    _abschalten(settings, "tickets.nextcloud_deck")
    hochladen(team, ticket, django_capture_on_commit_callbacks)
    assert not Outbox.objects.exists()
    assert not deck.files and not deck.card_files


# --- Einstellungen -------------------------------------------------------------------------


def test_unterordner_in_den_einstellungen(team, welt):
    assert team.get("/api/tickets/deck/settings").json()["attachment_folder"] == "Inbox"
    gespeichert = team.put("/api/tickets/deck/settings", data=json.dumps({"attachment_folder": "/Eingang/Portal/"}),
                           content_type="application/json").json()
    assert gespeichert["attachment_folder"] == "Eingang/Portal"
    assert team.put("/api/tickets/deck/settings", data=json.dumps({"attachment_folder": "../Chef"}),
                    content_type="application/json").status_code == 400
    assert DeckSettings.objects.get(pk=1).attachment_folder == "Eingang/Portal"
