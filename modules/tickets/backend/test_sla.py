"""Fristen der Tickets: erste Reaktion, verstrichen genau einmal gemeldet, Einstellungen nur fuer Admins."""

import json
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.platform.models import EventRecord

from . import sla
from .api import add_comment
from .models import Ticket, TicketSla, TicketSlaRefresh


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


@pytest.fixture
def fristen(db):
    TicketSla.objects.update_or_create(pk=1, defaults={"enabled": True, "targets": {"high": {"response": 60, "resolve": 480}}})


def alt(ticket: Ticket, minuten: int) -> Ticket:
    Ticket.objects.filter(pk=ticket.pk).update(created_at=timezone.now() - timedelta(minutes=minuten))
    ticket.refresh_from_db()
    return ticket


def test_erste_reaktion_ist_antwort_an_den_kunden(anna):
    ticket = Ticket.objects.create(user=anna, title="Login", priority="high")
    add_comment(ticket, anna, "Interne Notiz")
    ticket.refresh_from_db()
    assert ticket.first_response_at is None
    add_comment(ticket, anna, "Wir schauen es uns an.", public=True)
    ticket.refresh_from_db()
    assert ticket.first_response_at is not None


def test_erste_reaktion_ist_auch_wechsel_weg_von_offen(anna):
    ticket = Ticket.objects.create(user=anna, title="Drucker", priority="high")
    ticket.status = Ticket.IN_PROGRESS
    ticket.save()
    ticket.refresh_from_db()
    assert ticket.first_response_at is not None


def test_verstrichen_wird_einmal_gemeldet(anna, fristen, django_capture_on_commit_callbacks):
    ticket = alt(Ticket.objects.create(user=anna, title="Server weg", priority="high"), 90)
    with django_capture_on_commit_callbacks(execute=True):
        assert sla.check() == "1 Fristen verstrichen"
        assert sla.check() == "keine Frist verstrichen"
    ticket.refresh_from_db()
    assert ticket.response_breached_at is not None and ticket.resolve_breached_at is None
    gemeldet = EventRecord.objects.filter(kind="tickets.ticket.sla_breached")
    assert [e.properties["kind"] for e in gemeldet] == ["response"]


def test_ohne_frist_oder_ausgeschaltet_nichts(anna, fristen):
    alt(Ticket.objects.create(user=anna, title="Normal", priority="normal"), 10_000)
    assert sla.check() == "keine Frist verstrichen"
    TicketSla.objects.filter(pk=1).update(enabled=False)
    alt(Ticket.objects.create(user=anna, title="Hoch", priority="high"), 10_000)
    assert sla.check() == "Fristen aus"


def test_erledigt_und_beantwortet_verstreicht_nicht(anna, fristen):
    beantwortet = alt(Ticket.objects.create(user=anna, title="A", priority="high"), 90)
    add_comment(beantwortet, anna, "Antwort", public=True)
    erledigt = Ticket.objects.create(user=anna, title="B", priority="high", status=Ticket.DONE)
    alt(erledigt, 10_000)
    assert sla.check() == "keine Frist verstrichen"


def test_einstellungen_nur_fuer_admins_und_geprueft(client, anna):
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    body = {"enabled": True, "targets": {"high": {"response": 30}, "normal": {"resolve": 1440}, "unsinn": {"response": 5}}}
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/tickets/sla").json() == {"enabled": False, "targets": {}, "hours": {}, "companies": {}}
    put = lambda b: client.put("/api/tickets/sla", data=json.dumps(b), content_type="application/json")
    assert put(body).status_code == 403
    assert client.login(username="chef", password="geheim123")
    antwort = put(body)
    assert antwort.status_code == 200
    assert antwort.json() == {"enabled": True, "targets": {"high": {"response": 30}, "normal": {"resolve": 1440}},
                              "hours": {}, "company_id": None, "own": False, "refresh_queued": False}
    assert put({"enabled": True, "targets": {"high": {"response": -5}}}).status_code == 400
    assert put({"enabled": True, "targets": {"high": {"response": True}}}).status_code == 400


def test_viele_offene_tickets_rechnet_der_zeitplan(client, anna, monkeypatch):
    """Ticket 1.0: ueber `REFRESH_NOW` offenen Tickets rechnet nicht die Anfrage, sondern `tickets.sla.refresh`."""
    from core.backend.platform import schedules

    monkeypatch.setattr(sla, "REFRESH_NOW", 2)
    tickets = [Ticket.objects.create(user=anna, title=f"T{n}", priority="high") for n in range(3)]
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    body = {"enabled": True, "targets": {"high": {"response": 60}}}
    antwort = client.put("/api/tickets/sla", data=json.dumps(body), content_type="application/json")
    assert antwort.status_code == 200 and antwort.json()["refresh_queued"] is True
    # Noch nicht gerechnet - der Auftrag liegt im Zeitplan, einmal fuer die gemeinsamen Fristen.
    assert not Ticket.objects.filter(response_due_at__isnull=False).exists()
    assert list(TicketSlaRefresh.objects.values_list("key", flat=True)) == [""]
    # Ein zweites Speichern legt keinen zweiten Auftrag an.
    client.put("/api/tickets/sla", data=json.dumps(body), content_type="application/json")
    assert TicketSlaRefresh.objects.count() == 1

    schedule = schedules.find("tickets.sla.refresh")
    assert schedule is not None and schedule.module == "tickets"
    assert schedules.run(schedule)
    assert schedules.last_run("tickets.sla.refresh")["result"] == "3 Tickets neu gerechnet"
    for ticket in tickets:
        ticket.refresh_from_db()
        assert ticket.response_due_at == ticket.created_at + timedelta(minutes=60)
    assert not TicketSlaRefresh.objects.exists()
    assert sla.refresh_pending() == "nichts neu zu rechnen"


def test_wenige_offene_tickets_gleich_und_alter_auftrag_erledigt(anna):
    TicketSla.objects.update_or_create(pk=1, defaults={"enabled": True, "targets": {"high": {"response": 60}}})
    ticket = Ticket.objects.create(user=anna, title="Drucker", priority="high")
    Ticket.objects.filter(pk=ticket.pk).update(response_due_at=None)
    TicketSlaRefresh.objects.create(key="", requested_at=timezone.now())
    assert sla.request_refresh(None) is False
    ticket.refresh_from_db()
    assert ticket.response_due_at is not None
    assert not TicketSlaRefresh.objects.exists()


def test_auftrag_waehrend_des_rechnens_bleibt_liegen(anna, monkeypatch):
    """Kommt waehrend des Laufs ein neuer Auftrag (spaeteres `requested_at`), rechnet ihn der naechste Lauf."""
    TicketSlaRefresh.objects.create(key="", requested_at=timezone.now() - timedelta(minutes=1))
    original = sla.refresh_due

    def neu_waehrenddessen(company_id=None):
        TicketSlaRefresh.objects.filter(key="").update(requested_at=timezone.now())
        return original(company_id)

    monkeypatch.setattr(sla, "refresh_due", neu_waehrenddessen)
    sla.refresh_pending()
    assert TicketSlaRefresh.objects.count() == 1


def test_messpunkt_fristen_speichern_bleibt_in_den_grenzen(client, anna, django_assert_max_num_queries):
    """Der Messpunkt `tickets.sla.save` (Leistungstest): auch gleich gerechnet in wenigen Abfragen."""
    from core.backend.registry import LOAD_CHECKS

    check = next(c for c in LOAD_CHECKS if c.name == "tickets.sla.save")
    for n in range(40):
        Ticket.objects.create(user=anna, title=f"T{n}", priority="high")
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    with django_assert_max_num_queries(check.max_queries):
        antwort = client.put(check.path, data=json.dumps(check.body), content_type="application/json")
    assert antwort.status_code == 200 and antwort.json()["refresh_queued"] is False
    assert Ticket.objects.filter(response_due_at__isnull=False).count() == 40


def test_zeitplan_rechnet_nur_was_noch_offen_ist(anna, fristen, monkeypatch, django_capture_on_commit_callbacks):
    """Beide Fristen gemeldet: der Zeitplan rechnet das Ticket nicht mehr, in Schüben (Leistung, Ticket 1.0)."""
    fertig = [alt(Ticket.objects.create(user=anna, title=f"Alt {i}", priority="high"), 600) for i in range(3)]
    offen = alt(Ticket.objects.create(user=anna, title="Neu", priority="high"), 90)
    Ticket.objects.filter(pk__in=[t.pk for t in fertig]).update(response_breached_at=timezone.now(),
                                                                 resolve_breached_at=timezone.now())
    gerechnet = []
    echt = sla.due
    monkeypatch.setattr(sla, "due", lambda ticket, *a, **k: gerechnet.append(ticket.pk) or echt(ticket, *a, **k))
    with django_capture_on_commit_callbacks(execute=True):
        assert sla.check() == "1 Fristen verstrichen"
    assert set(gerechnet) == {offen.pk}
