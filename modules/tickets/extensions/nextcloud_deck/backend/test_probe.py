"""Das Pruefprogramm `nextcloud_probe` gegen eine nachgebaute Nextcloud - ohne Datenbank, raeumt nur Eigenes weg."""

import io
import re
from urllib.parse import unquote

import httpx
import pytest
from django.apps import apps
from django.core.management import CommandError, call_command

from core.backend.outbound import client as outbound

from .models import CardRef, DeckSettings, LabelMapping, Outbox
from .test_anhaenge import ATTACH, DAV, FakeCloud
from .test_deck import welt  # noqa: F401 - Fixture

Ticket = apps.get_model("tickets", "Ticket")
REST = "/index.php/apps/deck/api/v1.0/boards/7/stacks"
CALENDARS = "/remote.php/dav/calendars/deck/"


class FakeNextcloud(FakeCloud):
    """Dazu: OCS `cloud/user` und `capabilities`, PROPFIND/DELETE, Zuweisen, Loeschen, Kalender, Kartenlink."""

    def __init__(self):
        super().__init__()
        self.files["/Kunden/Acme/Vertrag.pdf"] = b"fremd"
        for stack in self.stacks:
            for card in stack["cards"]:
                card.update(duedate=None, done=None, assignedUsers=[])
        self.deleted_cards: list[int] = []
        #: Was eine abgelehnte Anmeldung zurueckschickt - etwa mit dem Passwort darin.
        self.denied_body = "{}"

    def authed(self, request) -> bool:
        return request.headers.get("authorization") == httpx.BasicAuth("deck", "app-pass")._auth_header

    def handler(self, request: httpx.Request):
        if self.down:
            raise httpx.ConnectError("weg", request=request)
        path, method = unquote(request.url.path), request.method
        if not self.authed(request):
            return httpx.Response(401, text=self.denied_body)
        if path == "/ocs/v2.php/cloud/user":
            return httpx.Response(200, json={"ocs": {"data": {"id": "deck", "displayname": "Deck"}}})
        if path == "/ocs/v2.php/cloud/capabilities":
            return httpx.Response(200, json={"ocs": {"data": {"version": {"string": "31.0.4"},
                                                              "capabilities": {"deck": {"version": "1.15.0"}}}}})
        if path.startswith(DAV) and method in ("PROPFIND", "DELETE"):
            return self.dav_more(request, path[len(DAV):].rstrip("/") or "/")
        if path == CALENDARS and method == "PROPFIND":
            return httpx.Response(207, text=(
                f'<d:multistatus xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">'
                f"<d:response><d:href>{CALENDARS}</d:href><d:propstat><d:prop><d:resourcetype><d:collection/>"
                f"</d:resourcetype></d:prop></d:propstat></d:response>"
                f"<d:response><d:href>{CALENDARS}personal/</d:href><d:propstat><d:prop><d:resourcetype>"
                f"<d:collection/><c:calendar/></d:resourcetype></d:prop></d:propstat></d:response></d:multistatus>"))
        if path == CALENDARS + "personal/" and method == "REPORT":
            assert b"<c:expand" in request.read()
            event = "BEGIN:VCALENDAR\nBEGIN:VEVENT\nSUMMARY:Geheim\nEND:VEVENT\nEND:VCALENDAR"
            return httpx.Response(207, text=f'<d:multistatus xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">'
                                            f"<c:calendar-data>{event}</c:calendar-data>"
                                            f"<c:calendar-data>{event}</c:calendar-data></d:multistatus>")
        if re.fullmatch(r"/index.php/apps/deck/board/7/card/\d+", path):
            return httpx.Response(200)
        if m := re.fullmatch(rf"{REST}/(\d+)/cards/(\d+)/assignUser", path):
            _, card = self.card(int(m[2]))
            card["assignedUsers"].append({"participant": {"uid": "deck"}, "type": 0})
            return httpx.Response(200, json={})
        if (m := re.fullmatch(rf"{REST}/(\d+)/cards/(\d+)", path)) and method == "DELETE":
            stack, card = self.card(int(m[2]))
            stack["cards"].remove(card)
            self.deleted_cards.append(card["id"])
            return httpx.Response(200, json={})
        if ATTACH.fullmatch(path) and self.attach_status == 200:
            answer = super().handler(request)
            name = self.card_files[-1]["name"]
            self.folders.add("/Deck")
            self.files[f"/Deck/{name}"] = b"kopie"
            return httpx.Response(200, json={**answer.json(), "extendedData": {"path": f"/Deck/{name}"}})
        answer = super().handler(request)
        if re.fullmatch(rf"{REST}/(\d+)/cards", path) and method == "POST":
            _, card = self.card(self.next_id)
            card.update(duedate=None, done=None, assignedUsers=[])
        return answer

    def dav_more(self, request, target: str):
        if request.method == "DELETE":
            if target in self.files:
                del self.files[target]
            elif target in self.folders:
                self.folders = {f for f in self.folders if f != target and not f.startswith(target + "/")}
                self.files = {f: c for f, c in self.files.items() if not f.startswith(target + "/")}
            else:
                return httpx.Response(404)
            return httpx.Response(204)
        if target in self.files:
            return httpx.Response(207, text=f'<d:multistatus xmlns:d="DAV:"><d:response><d:href>{target}</d:href>'
                                            f"</d:response></d:multistatus>")
        if target not in self.folders:
            return httpx.Response(404)
        children = []
        if request.headers.get("Depth") == "1":
            children = [p for p in [*self.folders, *self.files] if p != target and p.rsplit("/", 1)[0] == target]
        folder = "<d:propstat><d:prop><d:resourcetype><d:collection/></d:resourcetype></d:prop></d:propstat>"
        rows = "".join(f"<d:response><d:href>{p}</d:href>{folder if p in self.folders else ''}</d:response>"
                       for p in [target, *children])
        return httpx.Response(207, text=f'<d:multistatus xmlns:d="DAV:">{rows}</d:multistatus>')


@pytest.fixture
def deck(monkeypatch):
    """Ersetzt `deck` aus `test_deck` - mit allem, was das Pruefprogramm fragt."""
    fake = FakeNextcloud()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    return fake


def probe(welt, *, fails=False, **options) -> str:
    out = io.StringIO()
    options = {"connection": "Cloud", "board": "Support", **options}
    if fails:
        with pytest.raises(CommandError):
            call_command("nextcloud_probe", stdout=out, **options)
    else:
        call_command("nextcloud_probe", stdout=out, **options)
    text = out.getvalue()
    assert "app-pass" not in text  # das Passwort nie in der Ausgabe
    return text


def stand():
    return (Outbox.objects.count(), CardRef.objects.count(), Ticket.objects.count(), LabelMapping.objects.count(),
            DeckSettings.objects.count())


def test_ganzer_weg_gruen_und_alles_wieder_weg(welt, deck):
    vorher_db = stand()
    karten_vorher = sorted(c["id"] for s in deck.stacks for c in s["cards"])
    text = probe(welt, ordner="/Kunden/Acme")
    assert "Bereit für den Echtbetrieb: ja" in text, text
    assert "\n✗" not in text
    for schritt in ("1.1", "1.2", "2.1", "2.2", "2.3", "3.1", "3.3", "3.4", "3.5", "3.6", "4.1", "4.2", "4.3",
                    "4.4", "4.5", "4.6", "5.1", "5.2", "5.3", "6.1", "6.2", "7.1", "8.1", "8.2", "8.3"):
        assert f"✓ {schritt} " in text, (schritt, text)
    assert "Nextcloud 31.0.4, Deck 1.15.0" in text
    assert "2 Termine" in text and "Geheim" not in text  # nur die Anzahl, keine Inhalte
    assert "/index.php/f/" in text and "412" in text
    assert "Deck legt die Datei unter /Deck/" in text
    # Die Karte ging in die zweite Spalte, bekam den Anhang - und ist wieder weg.
    assert len(deck.card_files) == 1 and deck.card_files[0]["stack"] == 11
    assert len(deck.deleted_cards) == 1
    assert sorted(c["id"] for s in deck.stacks for c in s["cards"]) == karten_vorher
    # Aufgeraeumt: nur das Eigene - der Kundenordner und seine Datei bleiben, `Inbox` (angelegt) ist weg.
    assert "/Kunden/Acme" in deck.folders and "/Kunden/Acme/Inbox" not in deck.folders
    assert set(deck.files) == {"/Kunden/Acme/Vertrag.pdf"}
    # Nichts in der Datenbank.
    assert stand() == vorher_db


def test_ohne_ordner_ein_eigener_der_wieder_verschwindet(welt, deck):
    vorher = set(deck.folders)
    text = probe(welt, board="7")
    assert "Bereit für den Echtbetrieb: ja" in text
    assert re.search(r"angelegt: /WebSuite-Probe-\w+, /WebSuite-Probe-\w+/Inbox", text)
    assert deck.folders - {"/Deck"} == vorher


def test_aufraeumen_laesst_fremdes_und_vorhandenes_stehen(welt, deck):
    deck.folders.add("/Kunden/Acme/Inbox")
    deck.files["/Kunden/Acme/Inbox/Rechnung.pdf"] = b"fremd"
    probe(welt, ordner="/Kunden/Acme")
    assert "/Kunden/Acme/Inbox" in deck.folders  # gab es schon - bleibt, auch leer
    assert set(deck.files) == {"/Kunden/Acme/Vertrag.pdf", "/Kunden/Acme/Inbox/Rechnung.pdf"}


def test_behalten_raeumt_nicht_auf(welt, deck):
    text = probe(welt, ordner="/Kunden/Acme", behalten=True)
    assert "--behalten" in text
    assert not deck.deleted_cards
    assert any(p.startswith("/Kunden/Acme/Inbox/WS-PROBE websuite-probe-") for p in deck.files)


def test_deck_ohne_anhaenge_rueckfall_kommentar(welt, deck):
    deck.attach_status = 404
    text = probe(welt, ordner="/Kunden/Acme")
    assert "! 5.1 " in text and "HTTP 404" in text
    assert "✓ 5.3 " in text
    assert "Bereit für den Echtbetrieb: ja" in text
    assert "Deck nimmt Anhänge nicht (404)" in text  # in der Liste zum Anpassen


def test_deck_gestoert_wird_gemeldet(welt, deck):
    deck.attach_status = 503
    text = probe(welt, ordner="/Kunden/Acme", fails=True)
    assert "✗ 5.1 " in text and "HTTP 503" in text
    assert "Bereit für den Echtbetrieb: nein" in text
    assert "send_attachment" in text
    assert deck.deleted_cards  # trotzdem aufgeraeumt


def test_falsches_passwort_mit_status_und_ohne_passwort(welt, deck):
    welt["verbindung"].secret = "app-pass-falsch"
    welt["verbindung"].save()
    deck.denied_body = '{"message": "Login failed: app-pass-falsch"}'
    text = probe(welt, fails=True)
    assert "✗ 1.1 " in text and "HTTP 401" in text
    assert "app-pass-falsch" not in text and "***" in text
    assert "2.1" not in text  # ohne Anmeldung nichts weiter
    assert "Bereit für den Echtbetrieb: nein" in text


def test_board_fehlt_webdav_laeuft_weiter(welt, deck):
    text = probe(welt, board="Gibt es nicht", ordner="/Kunden/Acme", fails=True)
    assert "✗ 2.1 " in text and "7 Support" in text
    assert "✓ 4.3 " in text and "✓ 8.2 " in text
    assert set(deck.files) == {"/Kunden/Acme/Vertrag.pdf"}


def test_englisch(welt, deck):
    text = probe(welt, ordner="/Kunden/Acme", lang="en")
    assert "Ready for production: yes" in text and "Create card" in text


def test_scrub_nimmt_zugang_aus_adressen():
    """Benutzer und Passwort in einer Adresse (userinfo) erscheinen nie im Bericht."""
    from types import SimpleNamespace

    from .probe import Probe

    probe = Probe(SimpleNamespace(secret="geheim", options={"username": "bot"}, url="https://cloud.example"), "B")
    text = probe.scrub("Fehler bei https://bot:Andere-Pw-1@cloud.example/remote.php und HTTP://a%40b:x@h/")
    assert "Andere-Pw-1" not in text and "bot:" not in text and "a%40b" not in text
    assert "https://***@cloud.example/remote.php" in text
    assert probe.scrub("mail an a@example.org") == "mail an a@example.org"
