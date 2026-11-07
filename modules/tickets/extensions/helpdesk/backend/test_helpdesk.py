"""Frappe Helpdesk: Tickets → WebSuite, Antworten, Portal → Helpdesk, Warteschlange, Einstellungen, Link."""

import json
from urllib.parse import parse_qs

from datetime import timezone

import httpx
import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.database.companies import first_company
from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from core.backend.registry import CONNECTION_KINDS, SCHEDULES

from . import sync
from .helpdesk import to_html, to_text
from .models import CustomerMapping, HelpdeskSettings, Outbox

Ticket = apps.get_model("tickets", "Ticket")
TicketEvent = apps.get_model("tickets", "TicketEvent")
Organization = apps.get_model("crm", "Organization")
PASSWORD = "ein-langes-Passwort-17"
STATUSES = {"Open": "Open", "Replied": "Paused", "Resolved": "Resolved", "Closed": "Resolved"}


class FakeHelpdesk:
    """Ein Helpdesk wie Helpdesk 1.31: Kunden, Kontakte, Tickets, Nachrichten - er merkt sich alles."""

    def __init__(self):
        self.down = False
        self.clock = 0
        self.customers = ["Acme", "Privat"]
        self.contacts: list[dict] = []
        self.tickets: dict[str, dict] = {}
        self.comms: list[dict] = []
        self.next = 0
        #: Dateien wie *File*: `{name: {..., "content": bytes}}`.
        self.files: dict[str, dict] = {}
        self.add_ticket("Drucker spinnt", "<p>Seit Montag</p>", "Acme", "kim@acme.test")
        self.add_comm("1", "Received", "kim@acme.test", "Kim", "<p>Seit Montag</p>")  # wie beim Anlegen
        self.add_comm("1", "Sent", "clara@team.test", "Clara", "<p>Wir schauen es uns an.</p>")
        self.add_ticket("Steuerfrage", "<p>Privat</p>", "Privat", "max@privat.test")

    def tick(self) -> str:
        self.clock += 1
        return f"2026-10-20 10:{self.clock // 60:02d}:{self.clock % 60:02d}.000000"

    def add_ticket(self, subject, description, customer, raised_by, status="Open") -> dict:
        self.next += 1
        ticket = {"name": str(self.next), "subject": subject, "description": description, "customer": customer,
                  "raised_by": raised_by, "status": status, "modified": self.tick()}
        self.tickets[ticket["name"]] = ticket
        return ticket

    def add_comm(self, ticket, direction, sender, full_name, content) -> dict:
        self.next += 1
        comm = {"name": f"c{self.next}", "reference_doctype": "HD Ticket", "reference_name": ticket, "sent_or_received": direction, "sender": sender,
                "sender_full_name": full_name, "content": content, "creation": "2026-10-20 09:00:00",
                "communication_type": "Communication"}
        self.comms.append(comm)
        if direction == "Received":
            self.tickets[ticket]["status"] = "Open"  # eine Antwort des Kunden oeffnet wieder
            if not self.tickets[ticket]["description"]:
                self.tickets[ticket]["description"] = content  # wie bei Tickets aus E-Mails
        self.tickets[ticket]["modified"] = self.tick()
        return comm

    def handler(self, request: httpx.Request):
        if self.down:
            raise httpx.ConnectError("weg", request=request)
        if request.headers.get("authorization") != "token key:geheim":
            return httpx.Response(401, json={"exc_type": "AuthenticationError"})
        path, method = request.url.path, request.method
        query = {k: v[0] for k, v in parse_qs(request.url.query.decode()).items()}
        filters = json.loads(query.get("filters", "[]"))
        if path == "/api/method/upload_file":
            return self.upload(request)
        if path.startswith("/private/files/"):
            found = next((f for f in self.files.values() if f["file_url"] == path), None)
            return httpx.Response(200, content=found["content"]) if found else httpx.Response(404)
        body = json.loads(request.content or b"{}")
        start = int(query.get("limit_start", 0))

        def page(rows):
            return httpx.Response(200, json={"data": rows[start:start + int(query.get("limit_page_length", 20))]})

        def match(row):
            for field, op, value in filters:
                if op == "=" and str(row.get(field)) != str(value):
                    return False
                if op == ">=" and str(row.get(field)) < str(value):
                    return False
                if op == "in" and str(row.get(field)) not in [str(v) for v in value]:
                    return False
            return True

        if path == "/api/method/frappe.client.get_time_zone":
            return httpx.Response(200, json={"message": {"time_zone": "Asia/Kolkata"}})
        if path == "/api/method/frappe.auth.get_logged_user":
            return httpx.Response(200, json={"message": "websuite@team.test"})
        if path == "/api/resource/HD Ticket Status":
            return page([{"name": n, "category": c} for n, c in STATUSES.items()])
        if path == "/api/resource/HD Customer":
            if method == "POST":
                self.customers.append(body["customer_name"])
                return httpx.Response(200, json={"data": {"name": body["customer_name"]}})
            return page([{"name": n} for n in self.customers if match({"name": n})])
        if path == "/api/resource/Contact":
            if method == "POST":
                self.contacts.append(body)
                return httpx.Response(200, json={"data": {"name": body["first_name"]}})
            rows = [{"name": c["first_name"], "email_id": c["email_ids"][0]["email_id"]} for c in self.contacts]
            return page([r for r in rows if match(r)])
        if path == "/api/resource/HD Ticket":
            if method == "POST":
                ticket = self.add_ticket(body["subject"], body.get("description", ""), body["customer"],
                                         body.get("raised_by", "websuite@team.test"))
                if body.get("description"):  # die Beschreibung legt er als erste Nachricht ab
                    self.add_comm(ticket["name"], "Received", "websuite@team.test", "", body["description"])
                return httpx.Response(200, json={"data": ticket})
            rows = sorted((t for t in self.tickets.values() if match(t)), key=lambda t: t["modified"])
            return page(rows)
        if path.startswith("/api/resource/HD Ticket/") and method == "PUT":
            ticket = self.tickets[path.rsplit("/", 1)[1]]
            ticket.update(body)
            ticket["modified"] = self.tick()
            return httpx.Response(200, json={"data": ticket})
        if path == "/api/resource/Communication":
            if method == "POST":
                comm = self.add_comm(body["reference_name"], body["sent_or_received"], body.get("sender", ""),
                                     body.get("sender_full_name", ""), body["content"])
                return httpx.Response(200, json={"data": comm})
            return page([c for c in self.comms if match(c)])
        if path == "/api/resource/File":
            return page([{k: v for k, v in f.items() if k != "content"} for f in self.files.values() if match(f)])
        return httpx.Response(404, json={})

    def upload(self, request: httpx.Request):
        """`upload_file` von Frappe: ein Formular mit `file`, `doctype`, `docname`."""
        from email.parser import BytesParser

        message = BytesParser().parsebytes(
            b"Content-Type: " + request.headers["content-type"].encode() + b"\r\n\r\n" + request.content)
        fields, upload = {}, None
        for part in message.get_payload():
            name = part.get_param("name", header="content-disposition")
            if part.get_filename():
                upload = (part.get_filename(), part.get_payload(decode=True))
            else:
                fields[name] = part.get_payload(decode=True).decode()
        self.next += 1
        doc = {"name": f"file{self.next}", "file_name": upload[0], "file_url": f"/private/files/{self.next}-{upload[0]}",
               "attached_to_doctype": fields["doctype"], "attached_to_name": fields["docname"], "content": upload[1]}
        self.files[doc["name"]] = doc
        return httpx.Response(200, json={"message": {k: v for k, v in doc.items() if k != "content"}})

    def ticket(self, subject) -> dict:
        return next(t for t in self.tickets.values() if t["subject"] == subject)


@pytest.fixture
def helpdesk(monkeypatch):
    fake = FakeHelpdesk()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    return fake


@pytest.fixture
def welt(db, helpdesk):
    User = get_user_model()
    admin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True, first_name="Clara")
    acme = Organization.objects.create(user=admin, name="Acme")
    verbindung = Connection.objects.create(kind="frappe", label="Helpdesk", url="https://hd.example", secret="geheim",
                                           options={"api_key": "key", "public_url": "https://helpdesk.example"})
    HelpdeskSettings.objects.create(pk=1, company=first_company(), connection_id=str(verbindung.id))
    return {"admin": admin, "acme": acme, "verbindung": verbindung}


def test_angemeldet_verbindung_und_zeitplan(db):
    assert "frappe" in CONNECTION_KINDS
    assert "tickets.helpdesk.sync" in SCHEDULES


def test_text_hin_und_zurueck():
    assert to_text("<p>Hallo&nbsp;Kim,</p><p>Zeile 1<br>Zeile 2</p>") == "Hallo Kim,\nZeile 1\nZeile 2"
    assert to_html("Hallo <Kim>,\n\nZeile 1\nZeile 2") == "<p>Hallo &lt;Kim&gt;,</p><p>Zeile 1<br>Zeile 2</p>"


def test_tickets_eines_zugeordneten_kunden_werden_tickets(welt, helpdesk):
    bericht = sync.run()
    assert "1 Tickets" in bericht
    ticket = Ticket.objects.get()
    assert (ticket.title, ticket.organization_id, ticket.status, ticket.external_id, ticket.description) == (
        "Drucker spinnt", welt["acme"].id, "open", "1", "Seit Montag")
    # Die Beschreibung steht nicht noch einmal als Antwort im Verlauf, die des Teams schon.
    antworten = list(TicketEvent.objects.filter(ticket=ticket, kind="comment"))
    assert [(a.body, a.author_name, a.public, a.from_customer, a.source) for a in antworten] == [
        ("Wir schauen es uns an.", "Clara", True, False, "helpdesk")]
    # 09:00 in der Zeit der Site (Asia/Kolkata, +5:30) ist 03:30 UTC.
    assert antworten[0].created_at.astimezone(timezone.utc).strftime("%H:%M") == "03:30"
    # Der Kunde „Acme“ heisst wie die Organisation und ist ihr zugeordnet, „Privat“ nicht.
    assert CustomerMapping.objects.get(customer="Acme").organization_id == welt["acme"].id
    assert CustomerMapping.objects.get(customer="Privat").organization_id is None
    assert Outbox.objects.count() == 0  # nichts Eingespieltes geht zurueck

    # Im Helpdesk beantwortet und erledigt - beim naechsten Abgleich hier.
    helpdesk.add_comm("1", "Sent", "clara@team.test", "Clara", "<p>Trommel getauscht.</p>")
    helpdesk.tickets["1"]["status"] = "Resolved"
    helpdesk.tickets["1"]["modified"] = helpdesk.tick()
    sync.run()
    ticket.refresh_from_db()
    assert ticket.status == "done"
    assert TicketEvent.objects.filter(ticket=ticket, kind="comment").count() == 2
    sync.run()
    assert TicketEvent.objects.filter(ticket=ticket, kind="comment").count() == 2  # nichts doppelt


def test_nur_geaenderte_tickets_werden_geholt(welt, helpdesk):
    sync.run()
    stand = HelpdeskSettings.objects.get(pk=1).last_modified
    assert stand == max(t["modified"] for t in helpdesk.tickets.values())
    # „In Arbeit“ hier bleibt, solange der Helpdesk das Ticket offen fuehrt.
    Ticket.objects.filter(external_id="1").update(status="in_progress")
    helpdesk.tickets["1"]["modified"] = helpdesk.tick()
    sync.run()
    assert Ticket.objects.get(external_id="1").status == "in_progress"


@pytest.fixture
def kunde(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    antwort = client.post("/api/kundenportal/accounts", data=json.dumps(
        {"organization_id": str(welt["acme"].id), "username": "kunde", "first_name": "Kai", "last_name": "Kunz",
         "email": "kai@acme.test"}),
        content_type="application/json")
    # Seit 25.10.2026 ohne Passwort - angemeldet wird über den Anmeldelink.
    secret = antwort.json()["link"].split("#", 1)[1]
    client.logout()
    client.post("/api/auth/link", data=json.dumps({"secret": secret}), content_type="application/json")
    return client


def test_portal_ticket_geht_in_den_helpdesk_und_antwort_als_nachricht(kunde, welt, helpdesk,
                                                                      django_capture_on_commit_callbacks):
    sync.run()  # Acme ist zugeordnet
    with django_capture_on_commit_callbacks(execute=True):
        neu = kunde.post("/api/portal/tickets", data=json.dumps({"title": "VPN geht nicht", "description": "Seit heute"}),
                         content_type="application/json").json()
    drueben = helpdesk.ticket("VPN geht nicht")
    hier = Ticket.objects.get(pk=neu["id"])
    assert (drueben["customer"], hier.external_source, hier.external_id) == ("Acme", "helpdesk", drueben["name"])
    assert drueben["description"].startswith("<p>Seit heute</p>") and f"{hier.display_id} aus der WebSuite" in drueben["description"]
    assert drueben["raised_by"] == "kai@acme.test"
    assert helpdesk.contacts[0]["links"] == [{"link_doctype": "HD Customer", "link_name": "Acme"}]
    # Die erste Nachricht kommt vom Kunden, nicht vom Benutzer des API-Schluessels.
    erste = next(c for c in helpdesk.comms if c["reference_name"] == drueben["name"])
    assert (erste["sender"], erste["sender_full_name"]) == ("kai@acme.test", "Kai Kunz")

    with django_capture_on_commit_callbacks(execute=True):
        kunde.post(f"/api/portal/tickets/{neu['id']}/replies", data=json.dumps({"body": "Immer noch kaputt"}),
                   content_type="application/json")
    letzte = helpdesk.comms[-1]
    assert (letzte["sent_or_received"], letzte["content"], letzte["sender_full_name"]) == (
        "Received", "<p>Immer noch kaputt</p>", "Kai Kunz")
    # Der naechste Abgleich spielt weder die eigene Antwort noch die Beschreibung (mit Zusatz) ein,
    # und die Beschreibung hier bleibt ohne den Zusatz.
    sync.run()
    assert TicketEvent.objects.filter(ticket_id=neu["id"], kind="comment").count() == 1
    assert Ticket.objects.get(pk=neu["id"]).description == "Seit heute"
    assert Outbox.objects.count() == 0


def test_organisation_ohne_kunde_bekommt_einen(welt, helpdesk, django_capture_on_commit_callbacks):
    beta = Organization.objects.create(user=welt["admin"], name="Beta GmbH")
    with django_capture_on_commit_callbacks(execute=True):
        Ticket.objects.create(user=welt["admin"], title="Neue Anfrage", organization=beta)
    assert "Beta GmbH" in helpdesk.customers
    assert CustomerMapping.objects.get(organization=beta).customer == "Beta GmbH"
    assert helpdesk.ticket("Neue Anfrage")["customer"] == "Beta GmbH"


def test_statuswechsel_und_stornieren(kunde, welt, helpdesk, django_capture_on_commit_callbacks):
    sync.run()
    ticket = Ticket.objects.get(external_id="1")
    with django_capture_on_commit_callbacks(execute=True):
        ticket.status = "waiting"
        ticket.save()
    assert helpdesk.tickets["1"]["status"] == "Replied"
    with django_capture_on_commit_callbacks(execute=True):
        antwort = kunde.post(f"/api/portal/tickets/{ticket.id}/cancel")
    assert antwort.status_code == 200, antwort.content
    assert helpdesk.tickets["1"]["status"] == "Closed"


def test_interne_notiz_bleibt_hier(welt, helpdesk, django_capture_on_commit_callbacks):
    sync.run()
    ticket = Ticket.objects.get()
    vorher = len(helpdesk.comms)
    with django_capture_on_commit_callbacks(execute=True):
        TicketEvent.objects.create(ticket=ticket, user=welt["admin"], kind="comment", body="geheim", public=False)
    assert len(helpdesk.comms) == vorher
    with django_capture_on_commit_callbacks(execute=True):
        TicketEvent.objects.create(ticket=ticket, user=welt["admin"], kind="comment", body="Erledigt bis morgen", public=True)
    assert (helpdesk.comms[-1]["sent_or_received"], helpdesk.comms[-1]["content"]) == ("Sent", "<p>Erledigt bis morgen</p>")


def test_warteschlange_wenn_der_helpdesk_weg_ist(welt, helpdesk, django_capture_on_commit_callbacks):
    helpdesk.down = True
    with django_capture_on_commit_callbacks(execute=True):
        Ticket.objects.create(user=welt["admin"], title="Später", organization=welt["acme"])
    eintrag = Outbox.objects.get()
    assert eintrag.attempts == 1 and "nicht erreichbar" in eintrag.last_error
    helpdesk.down = False
    sync.run()
    assert Outbox.objects.count() == 0
    assert helpdesk.ticket("Später")["customer"] == "Acme"


def test_einstellungen_nur_fuer_admins_und_link_fuer_das_team(client, welt, helpdesk):
    assert client.login(username="chefin", password=PASSWORD)
    kunden = client.get(f"/api/tickets/helpdesk/customers?connection_id={welt['verbindung'].id}").json()
    assert kunden["customers"] == [{"customer": "Acme", "suggested": str(welt["acme"].id)},
                                   {"customer": "Privat", "suggested": None}]
    geaendert = client.put("/api/tickets/helpdesk/settings", data=json.dumps(
        {"interval_minutes": 5, "customers": [{"customer": "Privat", "organization_id": str(welt["acme"].id)}]}),
        content_type="application/json").json()
    assert geaendert["interval_minutes"] == 5
    assert HelpdeskSettings.objects.get(pk=1).last_modified == ""  # neue Zuordnung: alles neu holen
    lauf = client.post("/api/tickets/helpdesk/sync").json()
    assert lauf["run"]["state"] == "done"
    assert Ticket.objects.filter(external_source="helpdesk").count() == 2

    ticket = Ticket.objects.get(external_id="1")
    assert client.get(f"/api/tickets/helpdesk/link?ticket_id={ticket.id}").json() == {
        "url": "https://helpdesk.example/helpdesk/tickets/1", "linked": True}
    client.logout()
    get_user_model().objects.create_user("ben", password=PASSWORD)
    assert client.login(username="ben", password=PASSWORD)
    assert client.get("/api/tickets/helpdesk/settings").status_code == 403
    assert client.get("/api/tickets/helpdesk/link").json()["url"] == "https://helpdesk.example/helpdesk/tickets"


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


def test_anhaenge_gehen_in_beide_richtungen(kunde, welt, helpdesk, django_capture_on_commit_callbacks, settings, tmp_path):
    from django.core.files.uploadedfile import SimpleUploadedFile

    settings.MEDIA_ROOT = tmp_path / "media"
    sync.run()
    with django_capture_on_commit_callbacks(execute=True):
        neu = kunde.post("/api/portal/tickets", data=json.dumps({"title": "Mit Foto", "description": "Siehe Bild"}),
                         content_type="application/json").json()
    with django_capture_on_commit_callbacks(execute=True):
        assert kunde.post(f"/api/portal/tickets/{neu['id']}/attachments",
                          {"files": [SimpleUploadedFile("foto.png", PNG)]}).status_code == 200
    drueben = helpdesk.ticket("Mit Foto")
    datei = next(f for f in helpdesk.files.values() if f["file_name"] == "foto.png")
    # Beim Anlegen: an das Ticket selbst.
    assert (datei["attached_to_doctype"], datei["attached_to_name"], datei["content"]) == ("HD Ticket", drueben["name"], PNG)

    with django_capture_on_commit_callbacks(execute=True):
        antwort = kunde.post(f"/api/portal/tickets/{neu['id']}/replies", data=json.dumps({"body": "Noch eins"}),
                             content_type="application/json").json()
    with django_capture_on_commit_callbacks(execute=True):
        kunde.post(f"/api/portal/tickets/{neu['id']}/attachments",
                   {"files": [SimpleUploadedFile("zweites.png", PNG)], "event_id": antwort["id"]})
    zweites = next(f for f in helpdesk.files.values() if f["file_name"] == "zweites.png")
    nachricht = helpdesk.comms[-1]
    assert (zweites["attached_to_doctype"], zweites["attached_to_name"]) == ("Communication", nachricht["name"])

    # Der Agent antwortet mit einer Datei - sie kommt an seine Antwort; Eigenes kommt nicht zurück.
    agent = helpdesk.add_comm(drueben["name"], "Sent", "clara@team.test", "Clara", "<p>Hier die Anleitung</p>")
    helpdesk.next += 1
    helpdesk.files["agent"] = {"name": "agent", "file_name": "anleitung.pdf", "file_url": "/private/files/anleitung.pdf",
                               "attached_to_doctype": "Communication", "attached_to_name": agent["name"],
                               "content": b"%PDF-1.4 x"}
    sync.run()
    verlauf = kunde.get(f"/api/portal/tickets/{neu['id']}").json()["history"]
    # Jede Datei an ihrem eigenen Eintrag (die Reihenfolge folgt den Zeiten des Nachbaus).
    namen = sorted([a["name"] for a in e["attachments"]] for e in verlauf if e["attachments"])
    assert namen == [["anleitung.pdf"], ["foto.png"], ["zweites.png"]]
    sync.run()
    assert len([a for e in kunde.get(f"/api/portal/tickets/{neu['id']}").json()["history"] for a in e["attachments"]]) == 3



def test_download_nur_vom_helpdesk():
    """`@evil.example/x` oder eine volle Adresse schickte den Schluessel an einen fremden Rechner."""
    from .helpdesk import Helpdesk, HelpdeskError

    api = Helpdesk.__new__(Helpdesk)
    api.base, api.headers = "https://helpdesk.example", {"Authorization": "token a:b"}
    for bad in ("@evil.example/x", "https://evil.example/x", "//evil.example/x"):
        with pytest.raises(HelpdeskError):
            api.download(bad)


def test_fehler_des_helpdesk_ohne_interna():
    """`exception` (Klasse, SQL, Pfade) von Frappe geht nie in die Meldung - nur der Satz fuer Menschen."""
    import httpx

    from .helpdesk import _message

    antwort = httpx.Response(500, json={"exc_type": "ProgrammingError",
                                        "exception": "pymysql.err.ProgrammingError: SELECT * FROM `tabHD Ticket`"})
    assert "pymysql" not in _message(antwort) and "SELECT" not in _message(antwort)
    antwort = httpx.Response(417, json={"exception": "frappe.exceptions.ValidationError: x",
                                        "_server_messages": json.dumps([json.dumps({"message": "Betreff fehlt"})])})
    assert _message(antwort) == "Betreff fehlt"


def test_verbindung_nur_passend_frisch_und_nie_mit_schluessel(client, welt):
    """Nur eine Frappe-Verbindung, Wechsel nur frisch angemeldet, Unsinn ist 400; kein API-Schluessel."""
    from core.backend.accounts.reauth import SESSION_KEY
    from core.backend.platform.access import session_only_paths

    assert any("/api/tickets/helpdesk/settings".startswith(p) for p in session_only_paths())
    fremd = Connection.objects.create(kind="nextcloud", label="Cloud", url="https://cloud.example", secret="x",
                                      options={"username": "u"})
    andere = Connection.objects.create(kind="frappe", label="HD 2", url="https://hd2.example", secret="x",
                                       options={"api_key": "k"})
    assert client.login(username="chefin", password=PASSWORD)

    def put(body):
        return client.put("/api/tickets/helpdesk/settings", data=json.dumps(body), content_type="application/json")

    assert put({"connection_id": str(fremd.id)}).status_code == 400
    assert put({"interval_minutes": "quatsch"}).status_code == 400
    assert HelpdeskSettings.objects.get(pk=1).connection_id == str(welt["verbindung"].id)
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    response = put({"connection_id": str(andere.id)})
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    assert put({"connection_id": str(welt["verbindung"].id), "interval_minutes": 3}).status_code == 200


def test_text_aus_html_bleibt_linear_ohne_spitze_klammer_zu():
    import time

    start = time.perf_counter()
    assert to_text("<b>fett</b> und <i>schräg") == "fett und schräg"
    to_text("<a" * 50_000)
    assert time.perf_counter() - start < 1.0


def test_auf_dem_weg_in_den_helpdesk_nicht_zusammenfuehren(client, welt):
    """Sicherheits-Review Ticket 0.6: ein Ticket mit offenem Ausgang zum Helpdesk geht nicht in ein anderes."""
    import json

    admin = welt["admin"]
    quelle = Ticket.objects.create(user=admin, title="Doppelt", organization=welt["acme"])
    ziel = Ticket.objects.create(user=admin, title="Erstes", organization=welt["acme"])
    Outbox.objects.create(settings=HelpdeskSettings.objects.get(pk=1), kind=Outbox.CREATE_TICKET, ticket_id=quelle.pk)
    assert client.login(username="chefin", password=PASSWORD)
    body = {"source_id": str(quelle.pk), "target_id": str(ziel.pk), "confirm": True}
    preview = client.post("/api/tickets/merge/preview", data=json.dumps(body), content_type="application/json").json()
    assert preview["blocked"]
    assert client.post("/api/tickets/merge", data=json.dumps(body), content_type="application/json").status_code == 400
    assert Ticket.objects.filter(pk=quelle.pk).exists()


def test_aus_heisst_aus(client, kunde, welt, helpdesk, settings, tmp_path, django_capture_on_commit_callbacks):
    """Ticket 0.7: abgeschaltet geht kein Anliegen in den Helpdesk, Einstellungen und Abgleich sind zu."""
    from core.backend.registry.state import ModuleState, write_state

    settings.DATA_DIR = tmp_path
    sync.run()  # Acme ist zugeordnet
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"tickets.helpdesk"})))
    with django_capture_on_commit_callbacks(execute=True):
        neu = kunde.post("/api/portal/tickets", data=json.dumps({"title": "Nur hier", "description": "x"}),
                         content_type="application/json").json()
    assert Ticket.objects.get(pk=neu["id"]).external_source == ""
    assert not any(t["subject"] == "Nur hier" for t in helpdesk.tickets.values()) and not Outbox.objects.exists()
    assert client.login(username="chefin", password=PASSWORD)
    for path in ("/api/tickets/helpdesk/settings", f"/api/tickets/helpdesk/link?ticket_id={neu['id']}"):
        assert client.get(path).status_code == 404


def test_eine_datei_die_hier_nicht_geht_haelt_den_abgleich_nicht_an(welt, helpdesk, settings, tmp_path):
    """Leer, zu groß oder zu viele: die Datei bleibt drüben, alles andere kommt an (Ticket 1.0)."""
    from modules.tickets.public import MAX_ATTACHMENT_BYTES

    settings.MEDIA_ROOT = tmp_path / "media"
    sync.run()
    erstes = helpdesk.ticket("Drucker spinnt")
    nachricht = helpdesk.add_comm(erstes["name"], "Received", "kim@acme.test", "Kim", "<p>Anbei</p>")
    helpdesk.files["leer"] = {"name": "leer", "file_name": "leer.txt", "file_url": "/private/files/leer.txt",
                              "attached_to_doctype": "Communication", "attached_to_name": nachricht["name"],
                              "content": b""}
    # Gibt der Helpdesk keine Größe an, liest der Abgleich höchstens die Grenze plus ein Byte.
    helpdesk.files["gross"] = {"name": "gross", "file_name": "gross.bin", "file_url": "/private/files/gross.bin",
                               "attached_to_doctype": "Communication", "attached_to_name": nachricht["name"],
                               "content": b"x" * (MAX_ATTACHMENT_BYTES + 10)}
    helpdesk.add_ticket("Zweites Anliegen", "<p>Noch was</p>", "Acme", "kim@acme.test")
    helpdesk.tickets[erstes["name"]]["modified"] = helpdesk.tick()
    sync.run()
    assert Ticket.objects.filter(title="Zweites Anliegen").exists()
    assert HelpdeskSettings.objects.get(pk=1).last_error == ""
    assert not apps.get_model("tickets", "TicketAttachment").objects.exists()


def test_link_nur_als_web_adresse():
    """Die öffentliche Adresse aus der Einstellung wird nur als http(s) ein Link (Ticket 1.0)."""
    from .helpdesk import Helpdesk

    assert Helpdesk("https://hd.example", "k", "s", "javascript:alert(1)//").ticket_url("7") == "https://hd.example/helpdesk/tickets/7"
    assert Helpdesk("https://hd.example", "k", "s", "https://helpdesk.example/").ticket_url() == "https://helpdesk.example/helpdesk/tickets"
