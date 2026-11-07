"""
Zufriedenheit (`tickets.zufriedenheit`): Frage nach „erledigt“, Link aus der Mail (ohne Anmeldung, einmal,
verfaellt, gebremst), Bewertung im Portal (nur eigene Anliegen, Schreibrecht), Kennzahl - aus heisst aus.
"""

import json
import re
from datetime import timedelta

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client
from django.utils import timezone

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.platform.models import EventRecord, PortalAccount
from core.backend.registry.state import ModuleState, write_state
from modules.tickets.public import Ticket, TicketEvent

from . import api as rating_api
from .models import TicketRating

PASSWORD = "Richtig-2026-x"
Organization = apps.get_model("crm", "Organization")
Contact = apps.get_model("crm", "Contact")


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MAIL_CONFIGURED = True
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"projekte.tickets"})))


@pytest.fixture
def welt(db):
    User = get_user_model()
    anna = User.objects.create_user("anna", password=PASSWORD)
    erste = companies.first_company()
    with acting_as(anna):
        acme = Organization.objects.create(user=anna, name="Acme", company=erste)
        eva = Contact.objects.create(user=anna, organization=acme, first_name="Eva", email="eva@acme.example")
        ticket = Ticket.objects.create(user=anna, title="Drucker", organization=acme, contact=eva)
        other = Organization.objects.create(user=anna, name="Beta", company=erste)
        fremd = Ticket.objects.create(user=anna, title="Bei Beta", organization=other)
    kunde = User.objects.create_user("kunde", password=PASSWORD, email="eva@acme.example")
    PortalAccount.objects.create(user=kunde, module="kundenportal", subject=str(acme.pk), company=erste)
    return {"anna": anna, "acme": acme, "eva": eva, "ticket": ticket, "fremd": fremd, "kunde": kunde, "beta": other}


def close(ticket, user, capture):
    with capture(execute=True), acting_as(user):
        ticket.status = Ticket.DONE
        ticket.save()


def ours() -> list:
    """Die Mails dieser Erweiterung - das Kunden-Portal meldet „erledigt“ eigens."""
    return [m for m in mail.outbox if "/tickets/bewertung#" in m.body]


def secret_from_mail() -> str:
    found = re.search(r"/tickets/bewertung#(\S+)", ours()[-1].body)
    assert found, ours()[-1].body
    return found.group(1)


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


def test_erledigt_fragt_einmal_per_mail(welt, django_capture_on_commit_callbacks):
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    rating = TicketRating.objects.get(ticket=welt["ticket"])
    assert rating.sent_to == "eva@acme.example" and len(ours()) == 1
    assert ours()[0].to == ["eva@acme.example"] and welt["ticket"].display_id in ours()[0].subject
    secret = secret_from_mail()
    assert rating.token_hash and secret not in rating.token_hash  # nur der Hash steht in der Datenbank
    # Wieder geoeffnet und erneut erledigt: keine zweite Frage.
    with acting_as(welt["anna"]):
        welt["ticket"].status = Ticket.OPEN
        welt["ticket"].save()
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    assert TicketRating.objects.count() == 1 and len(ours()) == 1


def test_mail_in_der_sprache_des_kontakts(welt, django_capture_on_commit_callbacks):
    # Eva hat keinen Zugang zum Portal - die Frage kommt als eigene Mail, in der Sprache des Kontakts.
    get_user_model().objects.filter(pk=welt["kunde"].pk).update(email="kunde@acme.example")
    Contact.objects.filter(pk=welt["eva"].pk).update(language="en")
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    assert "How satisfied" in ours()[0].subject and "is done" in ours()[0].body


def test_eine_mail_statt_zwei(welt, django_capture_on_commit_callbacks):
    """Eva hat einen Zugang zum Portal: „erledigt“ und die Frage kommen in einer Mail (Kunden-Portal 0.6)."""
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    to_eva = [m for m in mail.outbox if m.to == ["eva@acme.example"]]
    assert len(to_eva) == 1, [m.subject for m in to_eva]
    assert "/kundenportal/ticket/" in to_eva[0].body and "/tickets/bewertung#" in to_eva[0].body
    secret = secret_from_mail()
    client = Client()
    assert post(client, "/api/tickets-zufriedenheit/link/check", {"token": secret}).json()["state"] == "open"
    assert post(client, "/api/tickets-zufriedenheit/link", {"token": secret, "score": 5}).status_code == 200
    # Wieder geöffnet und erneut erledigt: die Mail des Portals, aber keine zweite Frage.
    with acting_as(welt["anna"]):
        welt["ticket"].status = Ticket.OPEN
        welt["ticket"].save()
    mail.outbox.clear()
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    assert len(mail.outbox) == 1 and "/tickets/bewertung#" not in mail.outbox[0].body


def test_frage_abgeschaltet(welt, django_capture_on_commit_callbacks):
    """Hat der Zugang die Frage abgeschaltet, kommt „erledigt“ ohne Link - und keine eigene Mail."""
    PortalAccess = apps.get_model("kundenportal", "PortalAccess")
    PortalAccess.objects.update_or_create(account=PortalAccount.objects.get(user=welt["kunde"]),
                                          defaults={"admin": True, "notify_rating": False})
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    assert len(mail.outbox) == 1 and "/tickets/bewertung#" not in mail.outbox[0].body
    # Im Portal steht die Frage trotzdem.
    assert TicketRating.objects.filter(ticket=welt["ticket"], sent_to="").exists()


def test_status_abgeschaltet_eigene_mail(welt, django_capture_on_commit_callbacks):
    """Will der Zugang keine Mail „erledigt“, kommt die Frage als eigene Mail."""
    PortalAccess = apps.get_model("kundenportal", "PortalAccess")
    PortalAccess.objects.update_or_create(account=PortalAccount.objects.get(user=welt["kunde"]),
                                          defaults={"admin": True, "notify_status": False})
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    assert len(mail.outbox) == 1 and len(ours()) == 1 and "How satisfied" not in ours()[0].subject
    assert "Wie zufrieden" in ours()[0].subject


def test_nicht_nach_storniert_und_nicht_gespiegelt(welt, django_capture_on_commit_callbacks):
    TicketEvent.objects.create(ticket=welt["ticket"], kind=TicketEvent.CANCELLED, public=True, from_customer=True)
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    Ticket.objects.filter(pk=welt["fremd"].pk).update(external_source="helpdesk", external_id="HD-1")
    close(Ticket.objects.get(pk=welt["fremd"].pk), welt["anna"], django_capture_on_commit_callbacks)
    assert not TicketRating.objects.exists() and ours() == []


def test_link_ohne_anmeldung_einmal(welt, django_capture_on_commit_callbacks):
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    secret = secret_from_mail()
    client = Client()
    found = post(client, "/api/tickets-zufriedenheit/link/check", {"token": secret}).json()
    assert found == {"state": "open", "number": welt["ticket"].display_id, "title": "Drucker"}
    assert post(client, "/api/tickets-zufriedenheit/link", {"token": secret, "score": 6}).status_code == 400
    with django_capture_on_commit_callbacks(execute=True):
        response = post(client, "/api/tickets-zufriedenheit/link", {"token": secret, "score": 4, "comment": "Gut"})
    assert response.status_code == 200, response.content
    rating = TicketRating.objects.get()
    assert (rating.score, rating.comment, rating.via, rating.rated_by) == (4, "Gut", "mail", None)
    # Verbraucht: der Link gilt nicht mehr, ein zweiter Klick zaehlt nicht.
    assert post(client, "/api/tickets-zufriedenheit/link/check", {"token": secret}).json() == {"state": "invalid"}
    assert post(client, "/api/tickets-zufriedenheit/link", {"token": secret, "score": 1}).status_code == 400
    assert TicketRating.objects.get().score == 4
    # Die Kennzahl: ein Ereignis mit den Sternen, ohne den Kommentar.
    record = EventRecord.objects.get(kind="tickets.rating.submitted")
    assert record.properties["score"] == 4 and "Gut" not in json.dumps(record.properties)


def test_link_unbekannt_abgelaufen_gleich(welt, django_capture_on_commit_callbacks):
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    secret = secret_from_mail()
    client = Client()
    for token in ("", "ms_falsch", "x" * 500):
        assert post(client, "/api/tickets-zufriedenheit/link/check", {"token": token}).json() == {"state": "invalid"}
    TicketRating.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
    assert post(client, "/api/tickets-zufriedenheit/link/check", {"token": secret}).json() == {"state": "invalid"}
    assert post(client, "/api/tickets-zufriedenheit/link", {"token": secret, "score": 5}).status_code == 400
    # Ein geloeschtes Ticket (Papierkorb) nimmt den Link mit.
    TicketRating.objects.update(expires_at=timezone.now() + timedelta(days=1))
    Ticket.objects.get(pk=welt["ticket"].pk).delete()
    assert post(client, "/api/tickets-zufriedenheit/link/check", {"token": secret}).json() == {"state": "invalid"}


def test_link_braucht_csrf_und_ist_gebremst(welt, django_capture_on_commit_callbacks, monkeypatch):
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    secret = secret_from_mail()
    strict = Client(enforce_csrf_checks=True)
    assert post(strict, "/api/tickets-zufriedenheit/link", {"token": secret, "score": 5}).status_code == 403
    monkeypatch.setattr(rating_api, "LINK_LIMIT", 0)
    assert post(Client(), "/api/tickets-zufriedenheit/link/check", {"token": secret}).status_code == 429
    assert TicketRating.objects.get().rated_at is None


def _portal(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


def test_portal_bewertet_eigenes_erledigtes(client, welt, django_capture_on_commit_callbacks):
    _portal(client, welt["kunde"])
    path = f"/api/tickets-zufriedenheit/portal/tickets/{welt['ticket'].pk}"
    assert client.get(path).json() == {"state": "not_done"}
    assert post(client, path, {"score": 5}).status_code == 400
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    assert client.get(path).json() == {"state": "open"}
    response = post(client, path, {"score": 5, "comment": "Prima"})
    assert response.status_code == 200 and response.json() == {"state": "rated", "score": 5, "comment": "Prima"}
    rating = TicketRating.objects.get()
    assert rating.via == "portal" and rating.rated_by == welt["kunde"] and rating.token_hash == ""
    assert post(client, path, {"score": 1}).status_code == 400


def test_portal_nur_eigene_organisation_und_mit_schreibrecht(client, welt, django_capture_on_commit_callbacks):
    PortalAccess = apps.get_model("kundenportal", "PortalAccess")

    close(welt["fremd"], welt["anna"], django_capture_on_commit_callbacks)
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    _portal(client, welt["kunde"])
    assert client.get(f"/api/tickets-zufriedenheit/portal/tickets/{welt['fremd'].pk}").status_code == 404
    assert post(client, f"/api/tickets-zufriedenheit/portal/tickets/{welt['fremd'].pk}", {"score": 1}).status_code == 404
    assert client.get("/api/tickets-zufriedenheit/portal/tickets/kein-ticket").status_code == 404
    PortalAccess.objects.update_or_create(account=welt["kunde"].portal_account, defaults={"read_only": True, "admin": False})
    assert post(client, f"/api/tickets-zufriedenheit/portal/tickets/{welt['ticket'].pk}", {"score": 5}).status_code == 403
    # Das Team kommt nicht an den Weg des Portals.
    _portal(client, welt["anna"])
    assert post(client, f"/api/tickets-zufriedenheit/portal/tickets/{welt['ticket'].pk}", {"score": 5}).status_code in (401, 403)
    assert TicketRating.objects.filter(rated_at__isnull=False).count() == 0


def test_team_liest_ueber_api_db_und_schreibt_nicht(client, welt, django_capture_on_commit_callbacks):
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    _portal(client, welt["anna"])
    rows = client.get(f"/api/db/tickets_zufriedenheit_ratings?ticket_id=eq.{welt['ticket'].pk}").json()
    assert len(rows) == 1 and "token_hash" not in rows[0] and rows[0]["score"] is None
    assert client.patch(f"/api/db/tickets_zufriedenheit_ratings?id=eq.{rows[0]['id']}", data=json.dumps({"score": 5}),
                        content_type="application/json").status_code in (403, 405)
    _portal(client, welt["kunde"])
    assert client.get("/api/db/tickets_zufriedenheit_ratings").status_code in (401, 403)


def test_aus_heisst_aus(client, welt, settings, django_capture_on_commit_callbacks):
    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    secret = secret_from_mail()
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"projekte.tickets", "tickets.zufriedenheit"})))
    close(welt["fremd"], welt["anna"], django_capture_on_commit_callbacks)
    assert TicketRating.objects.count() == 1 and len(ours()) == 1
    assert post(Client(), "/api/tickets-zufriedenheit/link/check", {"token": secret}).status_code == 404
    _portal(client, welt["kunde"])
    assert client.get(f"/api/tickets-zufriedenheit/portal/tickets/{welt['ticket'].pk}").status_code == 404
    _portal(client, welt["anna"])
    assert client.get("/api/db/tickets_zufriedenheit_ratings").status_code == 404
    assert not EventRecord.objects.filter(kind="tickets.rating.submitted").exists()


def test_sicherung_ohne_geheimnis_und_nur_was_fehlt(welt, django_capture_on_commit_callbacks):
    from .backup_io import RatingsBackup

    close(welt["ticket"], welt["anna"], django_capture_on_commit_callbacks)
    TicketRating.objects.update(score=4, rated_at=timezone.now(), via="mail")
    rows = [{"ticket_id": str(welt["ticket"].pk), "score": 5}, {"ticket_id": str(welt["fremd"].pk), "score": 9,
             "comment": "x", "token_hash": "abc"}, {"ticket_id": "00000000-0000-0000-0000-000000000000", "score": 3}]
    assert RatingsBackup().restore(welt["anna"], {"tickets_zufriedenheit_ratings": rows}, None, set()) == {
        "tickets_zufriedenheit_ratings": 1}
    assert TicketRating.objects.get(ticket=welt["ticket"]).score == 4  # Vorhandenes bleibt
    fremd = TicketRating.objects.get(ticket=welt["fremd"])
    assert fremd.score is None and fremd.token_hash == "" and fremd.rated_at is None


def test_gehoert_zum_portal_aber_nicht_mehr(client, welt):
    """Core 1.3.8: die Huelle eines Portal-Kontos kennt die Erweiterung, die Tuer laesst nur ihren Portal-Router durch."""
    from core.backend.platform.portal import serves_portal
    from core.backend.platform.portal_gate import allowed_for_portal

    assert serves_portal("tickets.zufriedenheit", "kundenportal")
    assert not serves_portal("tickets", "kundenportal") and not serves_portal("tickets.ki", "kundenportal")
    assert not serves_portal("tickets.zufriedenheit", "")
    assert allowed_for_portal("/api/tickets-zufriedenheit/portal/tickets/x", "GET", "kundenportal")
    assert not allowed_for_portal("/api/tickets-zufriedenheit/link", "POST", "kundenportal")
    assert not allowed_for_portal("/api/tickets/split", "POST", "kundenportal")
    _portal(client, welt["kunde"])
    enabled = client.get("/api/modules/enabled").json()["enabled"]
    assert "tickets.zufriedenheit" in enabled and "tickets" not in enabled and "tickets.ki" not in enabled


def test_frage_nur_an_zugang_derselben_organisation(welt, django_capture_on_commit_callbacks):
    """
    Sicherheit: ohne Kontakt geht die Frage an den Portal-Zugang, der das Anliegen anlegte - aber nur, wenn
    er noch zu dessen Organisation gehoert. Hat das Team das Ticket einer anderen Organisation gegeben,
    erfaehrt der fruehere Kunde Nummer und Betreff nicht mehr.
    """
    with acting_as(welt["kunde"]):
        ticket = Ticket.objects.create(user=welt["kunde"], title="Vom Kunden", organization=welt["acme"])
    Ticket.objects.filter(pk=ticket.pk).update(organization=welt["beta"])
    close(Ticket.objects.get(pk=ticket.pk), welt["anna"], django_capture_on_commit_callbacks)
    assert ours() == [] and TicketRating.objects.get(ticket=ticket).sent_to == ""
    with acting_as(welt["kunde"]):
        eigenes = Ticket.objects.create(user=welt["kunde"], title="Noch bei Acme", organization=welt["acme"])
    close(eigenes, welt["anna"], django_capture_on_commit_callbacks)
    assert [m.to for m in ours()] == [["eva@acme.example"]]


def test_frage_nur_an_kontakt_derselben_organisation(welt, django_capture_on_commit_callbacks):
    """Ist der Kontakt inzwischen bei einer anderen Organisation, erfährt er Nummer und Betreff nicht (Ticket 1.0)."""
    PortalAccount.objects.filter(user=welt["kunde"]).delete()  # nur der Kontakt, kein Zugang des Portals
    Contact.objects.filter(pk=welt["eva"].pk).update(organization=welt["beta"])
    close(Ticket.objects.get(pk=welt["ticket"].pk), welt["anna"], django_capture_on_commit_callbacks)
    assert ours() == [] and TicketRating.objects.get(ticket=welt["ticket"]).sent_to == ""
