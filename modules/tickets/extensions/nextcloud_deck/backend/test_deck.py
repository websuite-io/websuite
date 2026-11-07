"""Nextcloud Deck: Karten → Tickets, Kommentare, Portal → Deck, Warteschlange, Einstellungen."""

import json
import re

import httpx
import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.database.companies import first_company
from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from core.backend.registry import CONNECTION_KINDS, SCHEDULES

from . import sync
from .deck import split
from .models import CardRef, DeckSettings, LabelMapping, Outbox

Ticket = apps.get_model("tickets", "Ticket")
TicketEvent = apps.get_model("tickets", "TicketEvent")
Organization = apps.get_model("crm", "Organization")
PASSWORD = "ein-langes-Passwort-17"


class FakeDeck:
    """Ein Board mit drei Spalten, zwei Labels und Karten - es merkt sich, was geschrieben wird."""

    def __init__(self):
        self.down = False
        self.labels = [{"id": 1, "title": "Acme", "color": "f00"}, {"id": 2, "title": "Intern", "color": "0f0"}]
        self.stacks = [
            {"id": 10, "title": "Neu", "order": 0, "cards": [
                {"id": 100, "title": "Drucker spinnt", "description": "Seit Montag", "labels": [{"id": 1}], "archived": False},
                {"id": 101, "title": "Team-Ausflug", "description": "", "labels": [{"id": 2}], "archived": False},
            ]},
            {"id": 11, "title": "In Arbeit", "order": 1, "cards": []},
            {"id": 12, "title": "Erledigt", "order": 2, "cards": []},
        ]
        self.comments = {100: [{"id": 500, "message": "Wir schauen es uns an.", "actorDisplayName": "Clara",
                                "creationDateTime": "2026-10-19T09:00:00+00:00"}]}
        self.next_id = 1000

    def card(self, card_id):
        for stack in self.stacks:
            for card in stack["cards"]:
                if card["id"] == card_id:
                    return stack, card
        return None, None

    def handler(self, request: httpx.Request):
        if self.down:
            raise httpx.ConnectError("weg", request=request)
        assert request.headers.get("OCS-APIRequest") == "true"
        if request.headers.get("authorization") != httpx.BasicAuth("deck", "app-pass")._auth_header:
            return httpx.Response(401)
        path, method = request.url.path, request.method
        body = json.loads(request.content or b"{}")
        rest = "/index.php/apps/deck/api/v1.0"
        ocs = "/ocs/v2.php/apps/deck/api/v1.0"
        if path == f"{rest}/boards":
            return httpx.Response(200, json=[{"id": 7, "title": "Support"}])
        if path == f"{rest}/boards/7":
            return httpx.Response(200, json={"id": 7, "title": "Support", "labels": self.labels})
        if path == f"{rest}/boards/7/stacks":
            return httpx.Response(200, json=self.stacks)
        if path == f"{rest}/boards/7/labels" and method == "POST":
            self.next_id += 1
            label = {"id": self.next_id, "title": body["title"], "color": body["color"]}
            self.labels.append(label)
            return httpx.Response(200, json=label)
        if m := re.fullmatch(rf"{rest}/boards/7/stacks/(\d+)/cards", path):
            self.next_id += 1
            card = {"id": self.next_id, "title": body["title"], "description": body.get("description"), "labels": [], "archived": False}
            next(s for s in self.stacks if s["id"] == int(m[1]))["cards"].append(card)
            return httpx.Response(200, json=card)
        if m := re.fullmatch(rf"{rest}/boards/7/stacks/(\d+)/cards/(\d+)/assignLabel", path):
            _, card = self.card(int(m[2]))
            card["labels"].append({"id": body["labelId"]})
            return httpx.Response(200, json={})
        if m := re.fullmatch(rf"{rest}/boards/7/stacks/(\d+)/cards/(\d+)/reorder", path):
            stack, card = self.card(int(m[2]))
            stack["cards"].remove(card)
            next(s for s in self.stacks if s["id"] == body["stackId"])["cards"].append(card)
            return httpx.Response(200, json={})
        if m := re.fullmatch(rf"{ocs}/cards/(\d+)/comments", path):
            card_id = int(m[1])
            if method == "POST":
                self.next_id += 1
                comment = {"id": self.next_id, "message": body["message"], "actorDisplayName": "WebSuite",
                           "creationDateTime": "2026-10-19T10:00:00+00:00"}
                self.comments.setdefault(card_id, []).append(comment)
                return httpx.Response(200, json={"ocs": {"data": comment}})
            return httpx.Response(200, json={"ocs": {"data": self.comments.get(card_id, [])}})
        return httpx.Response(404)


@pytest.fixture
def deck(monkeypatch):
    fake = FakeDeck()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    return fake


@pytest.fixture
def welt(db, deck):
    User = get_user_model()
    admin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True, first_name="Clara")
    acme = Organization.objects.create(user=admin, name="Acme")
    verbindung = Connection.objects.create(kind="nextcloud", label="Cloud", url="https://cloud.example",
                                           secret="app-pass", options={"username": "deck"})
    einstellung = DeckSettings.objects.create(pk=1, company=first_company(), connection_id=str(verbindung.id), board_id=7,
                                              inbox_stack_id=10, stack_status={"10": "open", "11": "in_progress", "12": "done"})
    LabelMapping.objects.create(settings=einstellung, label_id=1, label_title="Acme", organization=acme)
    return {"admin": admin, "acme": acme, "verbindung": verbindung}


def test_angemeldet_verbindung_und_zeitplan(db):
    assert "nextcloud" in CONNECTION_KINDS
    assert "tickets.nextcloud_deck.sync" in SCHEDULES


def test_lange_kommentare_werden_geteilt():
    teile = split("a" * 900 + " " + "b" * 900)
    assert len(teile) == 2 and all(len(t) <= 1000 for t in teile)
    assert split("kurz") == ["kurz"]


def test_karten_mit_kunden_label_werden_tickets(welt, deck):
    bericht = sync.run()
    assert "1 Karten" in bericht
    ticket = Ticket.objects.get()
    assert (ticket.title, ticket.organization_id, ticket.status, ticket.external_id) == ("Drucker spinnt", welt["acme"].id, "open", "100")
    kommentar = TicketEvent.objects.get(ticket=ticket, kind="comment")
    assert (kommentar.body, kommentar.author_name, kommentar.public, kommentar.source) == (
        "Wir schauen es uns an.", "Clara", True, "nextcloud_deck")
    # Das interne Label (ohne Organisation) bleibt draussen, ist aber zum Zuordnen bekannt.
    assert LabelMapping.objects.get(label_id=2).organization_id is None
    # Nichts geht zurueck, was eingespielt wurde.
    assert Outbox.objects.count() == 0

    # In Deck in die Spalte „In Arbeit“ geschoben, dann archiviert/weg.
    stack, card = deck.card(100)
    stack["cards"].remove(card)
    deck.stacks[1]["cards"].append(card)
    sync.run()
    ticket.refresh_from_db()
    assert ticket.status == "in_progress"
    deck.stacks[1]["cards"].clear()
    sync.run()
    ticket.refresh_from_db()
    assert ticket.status == "done"
    sync.run()
    assert TicketEvent.objects.filter(ticket=ticket, kind="comment").count() == 1  # kein doppelter Kommentar


@pytest.fixture
def kunde(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    antwort = client.post("/api/kundenportal/accounts", data=json.dumps(
        {"organization_id": str(welt["acme"].id), "username": "kunde", "first_name": "Kai", "last_name": "Kunz"}),
        content_type="application/json")
    # Seit 25.10.2026 ohne Passwort - angemeldet wird über den Anmeldelink.
    secret = antwort.json()["link"].split("#", 1)[1]
    client.logout()
    client.post("/api/auth/link", data=json.dumps({"secret": secret}), content_type="application/json")
    return client


def test_portal_ticket_wird_karte_und_antwort_kommentar(kunde, welt, deck, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        neu = kunde.post("/api/portal/tickets", data=json.dumps({"title": "VPN geht nicht", "description": "Seit heute"}),
                         content_type="application/json").json()
    karte = next(c for c in deck.stacks[0]["cards"] if c["title"] == "VPN geht nicht")
    assert karte["labels"] == [{"id": 1}]  # das Label der Acme
    assert Ticket.objects.get(pk=neu["id"]).external_id == str(karte["id"])

    with django_capture_on_commit_callbacks(execute=True):
        kunde.post(f"/api/portal/tickets/{neu['id']}/replies", data=json.dumps({"body": "Immer noch kaputt"}),
                   content_type="application/json")
    assert deck.comments[karte["id"]][-1]["message"] == "Kundenfeedback (Kai Kunz): Immer noch kaputt"
    # Der naechste Abgleich spielt den eigenen Kommentar nicht noch einmal ein.
    sync.run()
    assert TicketEvent.objects.filter(ticket_id=neu["id"], kind="comment").count() == 1
    assert Outbox.objects.count() == 0


def test_organisation_ohne_label_bekommt_eines(welt, deck, django_capture_on_commit_callbacks):
    beta = Organization.objects.create(user=welt["admin"], name="Beta GmbH")
    with django_capture_on_commit_callbacks(execute=True):
        ticket = Ticket.objects.create(user=welt["admin"], title="Neue Anfrage", organization=beta)
    assert any(label["title"] == "Beta GmbH" for label in deck.labels)
    assert LabelMapping.objects.get(organization=beta).label_title == "Beta GmbH"
    assert CardRef.objects.filter(ticket_id=ticket.pk).exists()


def test_statuswechsel_in_der_websuite_verschiebt_die_karte(welt, deck, django_capture_on_commit_callbacks):
    sync.run()
    ticket = Ticket.objects.get()
    with django_capture_on_commit_callbacks(execute=True):
        ticket.status = "done"
        ticket.save()
    assert deck.card(100)[0]["id"] == 12


def test_interne_notiz_geht_nicht_nach_deck(welt, deck, django_capture_on_commit_callbacks):
    sync.run()
    ticket = Ticket.objects.get()
    with django_capture_on_commit_callbacks(execute=True):
        TicketEvent.objects.create(ticket=ticket, user=welt["admin"], kind="comment", body="geheim", public=False)
    assert all(c["message"] != "geheim" for c in deck.comments[100])


def test_warteschlange_wenn_deck_weg_ist(welt, deck, django_capture_on_commit_callbacks):
    deck.down = True
    with django_capture_on_commit_callbacks(execute=True):
        Ticket.objects.create(user=welt["admin"], title="Später", organization=welt["acme"])
    eintrag = Outbox.objects.get()
    assert eintrag.attempts == 1 and "nicht erreichbar" in eintrag.last_error
    deck.down = False
    sync.run()
    assert Outbox.objects.count() == 0
    assert any(c["title"] == "Später" for c in deck.stacks[0]["cards"])


def test_einstellungen_nur_fuer_admins(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    stand = client.get("/api/tickets/deck/settings").json()
    assert stand["board_id"] == 7 and stand["labels"][0]["organization_name"] == "Acme"
    board = client.get(f"/api/tickets/deck/board?connection_id={welt['verbindung'].id}&board_id=7").json()
    assert [s["suggested"] for s in board["stacks"]] == ["open", "in_progress", "done"]
    geaendert = client.put("/api/tickets/deck/settings", data=json.dumps(
        {"interval_minutes": 2, "labels": [{"label_id": 2, "title": "Intern", "organization_id": None}]}),
        content_type="application/json").json()
    assert geaendert["interval_minutes"] == 2
    lauf = client.post("/api/tickets/deck/sync").json()
    assert lauf["run"]["state"] == "done"
    assert client.put("/api/tickets/deck/settings", data=json.dumps({"stack_status": {"10": "quatsch"}}),
                      content_type="application/json").status_code == 400
    client.logout()
    get_user_model().objects.create_user("ben", password=PASSWORD)
    assert client.login(username="ben", password=PASSWORD)
    assert client.get("/api/tickets/deck/settings").status_code == 403



# --- Wie das Board aus n8n aussieht (unterlagen/Neue Module/n8n-ticketsystem-dokumentation.md) ---


def test_nur_karten_mit_kundenfeedback_und_storniert_ist_erledigt(welt, deck):
    deck.labels += [{"id": 3, "title": "Kundenfeedback", "color": "fff"}, {"id": 4, "title": "Storniert", "color": "000"}]
    DeckSettings.objects.filter(pk=1).update(ticket_label_id=3, cancelled_label_id=4)
    deck.stacks[0]["cards"].append({"id": 102, "title": "Kontaktformular", "description": "", "labels": [{"id": 1}, {"id": 3}], "archived": False})
    deck.stacks[0]["cards"].append({"id": 103, "title": "Alt", "description": "", "labels": [{"id": 1}, {"id": 3}, {"id": 4}], "archived": False})
    deck.comments[102] = [{"id": 600, "message": "Kundenfeedback: Bitte bis Freitag", "actorDisplayName": "n8n",
                           "creationDateTime": "2026-10-18T09:00:00+00:00"}]
    sync.run()
    tickets = {t.external_id: t for t in Ticket.objects.all()}
    assert set(tickets) == {"102", "103"}  # Karte 100 hat kein „Kundenfeedback“
    assert tickets["103"].status == "done"
    kommentar = TicketEvent.objects.get(ticket=tickets["102"], kind="comment")
    assert (kommentar.body, kommentar.from_customer, kommentar.author_name) == ("Bitte bis Freitag", True, "Kunde")


def test_kunden_label_ist_der_slug_aus_nocodb(welt, deck, django_capture_on_commit_callbacks):
    # Seit CRM 0.9 stehen die NocoDB-Zeilen an der Organisation (`external_data = {"rows": [...]}`).
    beta = Organization.objects.create(user=welt["admin"], name="Beta GmbH",
                                       external_data={"rows": [{"Organisations-URL": "beta-gmbh-10077"}]})
    deck.labels.append({"id": 3, "title": "Kundenfeedback", "color": "fff"})
    DeckSettings.objects.filter(pk=1).update(ticket_label_id=3)
    with django_capture_on_commit_callbacks(execute=True):
        Ticket.objects.create(user=welt["admin"], title="Neue Anfrage", organization=beta)
    karte = next(c for c in deck.stacks[0]["cards"] if c["title"] == "Neue Anfrage")
    neues_label = next(label for label in deck.labels if label["title"] == "beta-gmbh-10077")
    assert neues_label["color"] == "4b867c"
    assert {label["id"] for label in karte["labels"]} == {3, neues_label["id"]}

    # Ein Label, das in Deck schon so heisst, wird beim Abgleich gleich zugeordnet.
    gamma = Organization.objects.create(user=welt["admin"], name="Gamma",
                                        external_data={"rows": [{"Id": 1}, {"Organisations-URL": "gamma-10088"}]})
    deck.labels.append({"id": 77, "title": "gamma-10088", "color": "abc"})
    sync.run()
    assert LabelMapping.objects.get(label_id=77).organization_id == gamma.id


def test_stornieren_im_portal_setzt_das_label(kunde, welt, deck, django_capture_on_commit_callbacks):
    deck.labels.append({"id": 4, "title": "Storniert", "color": "000"})
    DeckSettings.objects.filter(pk=1).update(cancelled_label_id=4)
    sync.run()
    ticket = Ticket.objects.get(external_id="100")
    with django_capture_on_commit_callbacks(execute=True):
        antwort = kunde.post(f"/api/portal/tickets/{ticket.id}/cancel")
    assert antwort.status_code == 200, antwort.content
    stack, card = deck.card(100)
    assert {"id": 4} in card["labels"] and stack["id"] == 12  # Label „Storniert“, Spalte „Erledigt“


def test_verbindung_nur_passend_frisch_und_nie_mit_schluessel(client, welt):
    """Nur eine Nextcloud-Verbindung, Wechsel nur frisch angemeldet, Unsinn ist 400; kein API-Schluessel."""
    from core.backend.accounts.reauth import SESSION_KEY
    from core.backend.platform.access import session_only_paths

    assert any("/api/tickets/deck/settings".startswith(p) for p in session_only_paths())
    fremd = Connection.objects.create(kind="frappe", label="Frappe", url="https://frappe.example", secret="x",
                                      options={"api_key": "k"})
    andere = Connection.objects.create(kind="nextcloud", label="Cloud 2", url="https://cloud2.example",
                                       secret="x", options={"username": "deck"})
    assert client.login(username="chefin", password=PASSWORD)

    def put(body):
        return client.put("/api/tickets/deck/settings", data=json.dumps(body), content_type="application/json")

    assert put({"connection_id": str(fremd.id)}).status_code == 400
    assert put({"connection_id": "00000000-0000-0000-0000-000000000000"}).status_code == 400
    for key in ("board_id", "inbox_stack_id", "ticket_label_id", "interval_minutes"):
        assert put({key: "quatsch"}).status_code == 400, key
    assert put({"labels": [{"label_id": "quatsch"}]}).status_code == 400
    assert DeckSettings.objects.get(pk=1).connection_id == str(welt["verbindung"].id)
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    response = put({"connection_id": str(andere.id)})
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    assert put({"connection_id": str(welt["verbindung"].id), "interval_minutes": 3}).status_code == 200
