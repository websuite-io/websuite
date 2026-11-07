"""Tickets per Mail (`tickets.mail`): Mail → Ticket → Antwort → Mail, Schleifen, Rechte - aus heisst aus."""

import json
from datetime import datetime, timezone

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from core.backend.platform.models import Connection
from core.backend.registry.rights import write_rights
from core.backend.registry.state import ModuleState, write_state
from modules.crm.public import Contact, Organization
from modules.mail.public import ingest_raw, linked_messages, raw_mail
from modules.tickets.public import Ticket, TicketEvent, in_session

from . import outbound
from .models import MailTicket, Outbox, TicketMailbox

AT = datetime(2026, 10, 28, 9, 0, tzinfo=timezone.utc)
PW = "Richtig-2026-x"


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def chefin(client, db):
    user = get_user_model().objects.create_user("chefin", password=PW, is_staff=True, is_superuser=True)
    assert client.login(username="chefin", password=PW)
    return user


@pytest.fixture
def postfach(client, chefin):
    connection = Connection.objects.create(kind="mail", label="Support", secret="x", options={
        "imap_host": "imap.example.org", "imap_port": "993", "imap_security": "ssl", "smtp_host": "smtp.example.org",
        "smtp_port": "587", "smtp_security": "starttls", "user": "support@example.org", "address": "support@example.org"})
    response = client.post("/api/mail/mailboxes", data=json.dumps({"connection_id": str(connection.id), "groups": ["*"]}),
                           content_type="application/json")
    box = response.json()["id"]
    put = client.put("/api/tickets/mail/settings", data=json.dumps({"mailbox_ids": [box]}), content_type="application/json")
    assert put.status_code == 200 and put.json()["mailboxes"][0]["tickets"]
    return box


@pytest.fixture
def gesendet(monkeypatch):
    sent = []

    def send_reply(message_id, body, *, user=None, tag="", to=None):
        sent.append((message_id, body, tag, to))
        return {"id": "00000000-0000-0000-0000-0000000000aa"}

    monkeypatch.setattr(outbound, "send_reply", send_reply)
    monkeypatch.setattr(outbound, "link_message", lambda *a, **k: True)
    return sent


def mail(box, sender, capture, subject="Drucker kaputt", **kwargs):
    with capture(execute=True):
        return ingest_raw(box, raw_mail(sender, "Kim", subject, "Bitte helfen.", AT, **kwargs))


def test_mail_wird_ticket_an_der_organisation(postfach, chefin, django_capture_on_commit_callbacks):
    org = Organization.objects.create(user=chefin, name="Bäckerei Kim")
    Contact.objects.create(user=chefin, organization=org, first_name="Kim", email="kim@kunde.example")
    message = mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    ticket = Ticket.objects.get()
    assert ticket.title == "Drucker kaputt" and ticket.organization_id == org.id and ticket.external_source == "mail"
    assert [m["id"] for m in linked_messages("tickets.ticket", ticket.pk)] == [message["id"]]
    # Kein Echo: das Anlegen ist eingespielt, es geht keine Mail hinaus.
    assert not Outbox.objects.exists()
    # Im Verlauf steht der Absender am Anlegen, nicht „Jemand“.
    assert TicketEvent.objects.get(ticket=ticket, kind=TicketEvent.CREATED).author_name == "Kim <kim@kunde.example>"


def test_antwort_des_kunden_landet_im_verlauf(postfach, django_capture_on_commit_callbacks):
    first = mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    ticket = Ticket.objects.get()
    Ticket.objects.filter(pk=ticket.pk).update(status=Ticket.DONE)
    with django_capture_on_commit_callbacks(execute=True):
        ingest_raw(postfach, raw_mail("kim@kunde.example", "Kim", "Re: Drucker kaputt", "Geht wieder nicht.", AT,
                                      reply_to=first["message_id"]))
    assert Ticket.objects.count() == 1
    ticket.refresh_from_db()
    assert ticket.status == Ticket.OPEN
    assert TicketEvent.objects.filter(ticket=ticket, kind="comment", from_customer=True, body="Geht wieder nicht.").exists()
    # Der Autor zeigt die Adresse mit - ein Name allein taeuscht niemanden.
    assert TicketEvent.objects.get(ticket=ticket, kind="comment").author_name == "Kim <kim@kunde.example>"


def test_nummer_im_betreff_vom_absender_des_tickets(postfach, django_capture_on_commit_callbacks):
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    ticket = Ticket.objects.get()
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks, subject=f"Nachtrag [Ticket {ticket.display_id}]")
    assert Ticket.objects.count() == 1 and ticket.events.filter(kind="comment", from_customer=True).count() == 1


def test_nummer_im_betreff_von_einem_fremden(postfach, chefin, gesendet, client, django_capture_on_commit_callbacks):
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    ticket = Ticket.objects.get()
    Ticket.objects.filter(pk=ticket.pk).update(status=Ticket.DONE)
    mail(postfach, "fremd@boese.example", django_capture_on_commit_callbacks, subject=f"Re: [Ticket {ticket.display_id}]")
    ticket.refresh_from_db()
    # Kein Kommentar, nicht wieder offen - ein eigenes Ticket fuer die fremde Mail.
    assert ticket.status == Ticket.DONE and not ticket.events.filter(kind="comment").exists()
    assert Ticket.objects.count() == 2
    # Die naechste Antwort geht an den, der das Ticket anlegte - nie an den Fremden.
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(f"/api/tickets/{ticket.pk}/comments", data=json.dumps({"body": "Erledigt.", "public": True}),
                               content_type="application/json")
    assert response.status_code == 200
    assert len(gesendet) == 1 and gesendet[0][3] == ["kim@kunde.example"]
    assert outbound.status(ticket.pk)["to"] == "kim@kunde.example"


def test_bekannte_message_id_von_einem_fremden(postfach, django_capture_on_commit_callbacks):
    first = mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    ticket = Ticket.objects.get()
    with django_capture_on_commit_callbacks(execute=True):
        fremd = ingest_raw(postfach, raw_mail("fremd@boese.example", "Kim", "Re: Drucker kaputt", "Bitte an mich.", AT,
                                              reply_to=first["message_id"]))
    assert Ticket.objects.count() == 1 and not ticket.events.filter(kind="comment").exists()
    assert linked_messages("tickets.ticket", ticket.pk)[-1]["id"] == first["id"] != fremd["id"]


def test_kontakt_der_organisation_darf_nachtragen(postfach, chefin, django_capture_on_commit_callbacks):
    org = Organization.objects.create(user=chefin, name="Bäckerei Kim")
    Contact.objects.create(user=chefin, organization=org, first_name="Kim", email="kim@kunde.example")
    Contact.objects.create(user=chefin, organization=org, first_name="Jo", email="jo@kunde.example")
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    ticket = Ticket.objects.get()
    mail(postfach, "jo@kunde.example", django_capture_on_commit_callbacks, subject=f"Auch [Ticket {ticket.display_id}]")
    assert Ticket.objects.count() == 1 and ticket.events.filter(kind="comment", from_customer=True).count() == 1


def test_unbestaetigte_adresse_aus_dem_portal_ordnet_nichts_zu(postfach, chefin, django_capture_on_commit_callbacks):
    """
    Sicherheit (Runde Kunden-Portal 30.10.2026): eine Adresse, die ein Verwalter im Portal eintrug
    (`email_unconfirmed`), macht keine Mail zum Ticket seiner Organisation und traegt nichts nach.
    """
    org = Organization.objects.create(user=chefin, name="Bäckerei Kim")
    Contact.objects.create(user=chefin, organization=org, first_name="Kim", email="kim@kunde.example")
    Contact.objects.create(user=chefin, organization=org, first_name="Jo", email="jo@kunde.example",
                           email_unconfirmed=True)
    mail(postfach, "jo@kunde.example", django_capture_on_commit_callbacks)
    assert Ticket.objects.get().organization_id is None
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks, subject="Anderes")
    ticket = Ticket.objects.get(organization_id=org.id)
    mail(postfach, "jo@kunde.example", django_capture_on_commit_callbacks, subject=f"Auch [Ticket {ticket.display_id}]")
    assert not ticket.events.filter(kind="comment").exists() and Ticket.objects.count() == 3


def test_nummer_ueber_unternehmen_nur_mit_absender(client, chefin, django_capture_on_commit_callbacks):
    from core.backend.platform.models import Company

    andere = Company.objects.create(name="Zweite GmbH")
    fremdes = Ticket.objects.create(title="Fremd", company=andere, external_source="mail", external_id="x:1")
    MailTicket.objects.create(ticket_id=str(fremdes.pk), mailbox_id="x", recipient="kunde@zweite.example")
    connection = Connection.objects.create(kind="mail", label="Alle", secret="x", options={
        "imap_host": "imap.example.org", "imap_port": "993", "imap_security": "ssl", "user": "alle@example.org",
        "address": "alle@example.org"})
    box = client.post("/api/mail/mailboxes", data=json.dumps({"connection_id": str(connection.id), "groups": ["*"],
                                                              "all_companies": True}),
                      content_type="application/json").json()["id"]
    TicketMailbox.objects.create(mailbox_id=box)
    mail(box, "fremd@boese.example", django_capture_on_commit_callbacks, subject=f"Re: [Ticket {fremdes.display_id}]")
    assert not fremdes.events.filter(kind="comment").exists()
    mail(box, "kunde@zweite.example", django_capture_on_commit_callbacks, subject=f"Re: [Ticket {fremdes.display_id}]")
    assert fremdes.events.filter(kind="comment", from_customer=True).count() == 1


def test_ungepruefter_absender_ohne_organisation(postfach, chefin, django_capture_on_commit_callbacks):
    org = Organization.objects.create(user=chefin, name="Bäckerei Kim")
    Contact.objects.create(user=chefin, organization=org, first_name="Kim", email="kim@kunde.example")
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks, headers={
        "Authentication-Results": "mx.example.org; spf=fail smtp.mailfrom=kunde.example; dmarc=fail header.from=kunde.example"})
    ticket = Ticket.objects.get()
    assert ticket.organization_id is None
    # Ein ungepruefter Nachtrag mit der Nummer haengt sich nicht an.
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks, subject=f"[Ticket {ticket.display_id}]",
         headers={"Authentication-Results": "mx.example.org; dmarc=fail header.from=kunde.example"})
    assert not ticket.events.filter(kind="comment").exists()


def test_fremdes_reply_to_wird_nicht_empfaenger(postfach, django_capture_on_commit_callbacks):
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks, headers={"Reply-To": "x@fremd.example"})
    assert MailTicket.objects.get().recipient == "kim@kunde.example"


def test_abwesenheit_wird_kein_ticket(postfach, django_capture_on_commit_callbacks):
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks, headers={"Auto-Submitted": "auto-replied"})
    assert not Ticket.objects.exists()


def test_postfach_ohne_tickets(postfach, client, django_capture_on_commit_callbacks):
    client.put("/api/tickets/mail/settings", data=json.dumps({"mailbox_ids": []}), content_type="application/json")
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    assert not Ticket.objects.exists()


def test_antwort_aus_dem_ticket_geht_als_mail(postfach, chefin, gesendet, django_capture_on_commit_callbacks):
    message = mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    ticket = Ticket.objects.get()
    with django_capture_on_commit_callbacks(execute=True), in_session():
        TicketEvent.objects.create(ticket=ticket, user=chefin, kind="comment", body="Wir kommen morgen.", public=True)
        TicketEvent.objects.create(ticket=ticket, user=chefin, kind="comment", body="intern", public=False)
    assert gesendet == [(message["id"], "Wir kommen morgen.", f"[Ticket {ticket.display_id}]", ["kim@kunde.example"])]
    assert Outbox.objects.get().state == Outbox.SENT
    assert outbound.status(ticket.pk)["to"] == "kim@kunde.example"


def test_ohne_recht_senden_bleibt_es_im_ticket(postfach, gesendet, django_capture_on_commit_callbacks):
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    ticket = Ticket.objects.get()
    eva = get_user_model().objects.create_user("eva")
    eva.groups.add(Group.objects.create(name="support"))
    from django.conf import settings

    write_rights(settings.DATA_DIR, {"groups": {"support": ["mail.read"]}, "users": {}})
    with django_capture_on_commit_callbacks(execute=True), in_session():
        TicketEvent.objects.create(ticket=ticket, user=eva, kind="comment", body="Antwort", public=True)
    assert gesendet == [] and Outbox.objects.get().state == Outbox.REFUSED


def test_fehlschlag_wird_wiederholt(postfach, chefin, monkeypatch, django_capture_on_commit_callbacks):
    from modules.mail.public import MailError

    def kaputt(*args, **kwargs):
        raise MailError("Der SMTP-Server hat die Mail nicht angenommen.")

    monkeypatch.setattr(outbound, "send_reply", kaputt)
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    with django_capture_on_commit_callbacks(execute=True), in_session():
        TicketEvent.objects.create(ticket=Ticket.objects.get(), user=chefin, kind="comment", body="Hallo", public=True)
    item = Outbox.objects.get()
    assert item.state == Outbox.PENDING and item.attempts == 1 and outbound.interval() == 5
    for _ in range(Outbox.MAX_ATTEMPTS):
        outbound.retry()
    item.refresh_from_db()
    assert item.state == Outbox.FAILED and outbound.interval() == 0


def test_per_schluessel_oder_mcp_keine_mail(postfach, chefin, gesendet, client, django_capture_on_commit_callbacks):
    from core.backend.platform.access import digest, new_secret
    from core.backend.platform.models import ApiKey

    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    ticket = Ticket.objects.get()
    secret = new_secret()
    ApiKey.objects.create(user=chefin, name="Probe", scope=ApiKey.WRITE, kind=ApiKey.KEY, prefix=secret[:10],
                          key_hash=digest(secret))
    client.logout()
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(f"/api/tickets/{ticket.pk}/comments", data=json.dumps({"body": "Per Schlüssel", "public": True}),
                               content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {secret}")
        # Wie MCP, Aufgaben und Automationen: geschrieben ohne Anfrage aus einer Sitzung.
        TicketEvent.objects.create(ticket=ticket, user=chefin, kind="comment", body="Per MCP", public=True)
    # Per Schluessel kommt der Kommentar gar nicht an (Router mit Sitzung) - oder er geht nicht hinaus.
    assert response.status_code in (200, 401, 403)
    assert gesendet == [] and not Outbox.objects.exclude(state=Outbox.REFUSED).exists()
    refused = Outbox.objects.get(event_id=str(TicketEvent.objects.get(body="Per MCP").pk))
    assert "Schlüssel" in refused.error


def test_zuordnen_von_hand_braucht_schreibrecht(postfach, chefin, django_capture_on_commit_callbacks):
    from . import inbound

    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    ticket = Ticket.objects.get()
    assert inbound.allowed(chefin, ticket.pk)
    anna = get_user_model().objects.create_user("anna")
    from core.backend.registry import TABLES

    table = TABLES["tickets_tickets"]
    original = table.access
    try:
        object.__setattr__(table, "access", lambda user: "read")
        assert not inbound.allowed(anna, ticket.pk)
    finally:
        object.__setattr__(table, "access", original)


def test_einstellungen_nur_admin(client, postfach, db):
    get_user_model().objects.create_user("anna", password=PW)
    client.logout()
    assert client.login(username="anna", password=PW)
    assert client.get("/api/tickets/mail/settings").status_code == 403


@pytest.mark.parametrize("aus", ["tickets.mail", "mail"])
def test_aus_heisst_aus(client, postfach, chefin, settings, aus, gesendet, django_capture_on_commit_callbacks):
    message = mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    ticket = Ticket.objects.get()
    write_state(settings.DATA_DIR, ModuleState(("tickets", "mail"), frozenset({aus})))
    with django_capture_on_commit_callbacks(execute=True):
        ingest_raw(postfach, raw_mail("neu@kunde.example", "Neu", "Zweites Anliegen", "x", AT))
        TicketEvent.objects.create(ticket=ticket, user=chefin, kind="comment", body="Antwort", public=True)
    assert Ticket.objects.count() == 1 and gesendet == [] and not Outbox.objects.exists()
    assert client.get(f"/api/tickets/mail/tickets/{ticket.id}").status_code == 404
    assert message
    assert TicketMailbox.objects.count() == 1  # die Daten bleiben


def test_bestehende_tickets_bekommen_den_empfaenger(postfach, django_capture_on_commit_callbacks):
    import importlib

    from django.apps import apps

    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks, headers={"Reply-To": "x@fremd.example"})
    MailTicket.objects.all().delete()
    importlib.import_module("modules.tickets.extensions.mail.backend.migrations.0003_empfaenger_fuellen").fill(apps, None)
    assert MailTicket.objects.get().recipient == "kim@kunde.example"


def test_zusammengefuehrt_ziehen_mails_mit(postfach, chefin, client, django_capture_on_commit_callbacks):
    """Ticket 0.6: Mails und Empfaenger ziehen ins Ziel, eine spaetere Antwort in der alten Unterhaltung landet dort."""
    first = mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    quelle = Ticket.objects.get()
    ziel = Ticket.objects.create(user=chefin, title="Drucker (erstes)")
    preview = client.post("/api/tickets/merge/preview", data=json.dumps({"source_id": str(quelle.pk), "target_id": str(ziel.pk)}),
                          content_type="application/json").json()
    assert preview["moves"]["mails"] == 1
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post("/api/tickets/merge", data=json.dumps({"source_id": str(quelle.pk), "target_id": str(ziel.pk),
                                                                      "confirm": True}), content_type="application/json")
    assert response.status_code == 200, response.content
    assert [m["id"] for m in linked_messages("tickets.ticket", ziel.pk)] == [first["id"]]
    assert MailTicket.objects.get().ticket_id == str(ziel.pk)
    with django_capture_on_commit_callbacks(execute=True):
        ingest_raw(postfach, raw_mail("kim@kunde.example", "Kim", "Re: Drucker kaputt", "Noch da?", AT,
                                      reply_to=first["message_id"]))
    assert Ticket.objects.count() == 1
    assert TicketEvent.objects.filter(ticket=ziel, body="Noch da?", from_customer=True).exists()


def test_mailbox_kategorie_fuer_neue_tickets(postfach, client, django_capture_on_commit_callbacks):
    routing = client.put("/api/tickets/routing", data=json.dumps({"categories": [{"key": "support", "label": "Support"}]}),
                         content_type="application/json")
    assert routing.status_code == 200
    put = client.put("/api/tickets/mail/settings", data=json.dumps({"mailbox_ids": [postfach], "categories": {postfach: "support"}}),
                     content_type="application/json")
    assert put.json()["mailboxes"][0]["category"] == "support"
    mail(postfach, "kim@kunde.example", django_capture_on_commit_callbacks)
    assert Ticket.objects.get().category == "support"
    bad = client.put("/api/tickets/mail/settings", data=json.dumps({"mailbox_ids": [postfach], "categories": {postfach: "A B"}}),
                     content_type="application/json")
    assert bad.status_code == 400
