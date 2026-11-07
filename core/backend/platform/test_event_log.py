"""Der Ereignisspeicher: jedes Ereignis der Module, Ausfaelle der Aufgaben, Aufbewahrung."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend import registry
from core.backend.database.actor import acting_as
from core.backend.platform import event_log, events, schedules
from core.backend.platform.models import EventRecord
from core.backend.registry import Event, Schedule


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def angemeldet(monkeypatch):
    known = {"core.probe.created": Event("core.probe.created", "x.created", "core", {"id": "1"})}
    monkeypatch.setattr(registry, "EVENTS", known)
    monkeypatch.setattr(events, "EVENTS", known)
    return known


def test_ein_ereignis_eines_moduls_landet_mit_bezug_und_konto(db, angemeldet, django_capture_on_commit_callbacks):
    anna = get_user_model().objects.create_user("anna")
    with django_capture_on_commit_callbacks(execute=True), acting_as(anna):
        events.emit("core.probe.created", {"id": "42", "titel": "Acme"})
    row = EventRecord.objects.get()
    assert (row.source, row.kind, row.subject_type, row.subject_id) == ("core", "core.probe.created", "core.probe", "42")
    assert row.actor_id == anna.pk and row.properties == {"id": "42", "titel": "Acme"}


def test_nach_aussen_geht_kein_konto(db, angemeldet, django_capture_on_commit_callbacks):
    """Der Webhook bekommt wie bisher nur `data` - wer gehandelt hat, bleibt im Speicher."""
    from core.backend.platform.models import Webhook, WebhookDelivery

    Webhook.objects.create(label="x", url="https://hooks.example.org", secret="s", events=["core.probe.created"])
    with django_capture_on_commit_callbacks(execute=True), acting_as(get_user_model().objects.create_user("ben")):
        events.emit("core.probe.created", {"id": "1"})
    assert set(WebhookDelivery.objects.get().payload) == {"id", "event", "at", "data"}


def test_speichern_wirft_nie(db, monkeypatch):
    monkeypatch.setattr(EventRecord.objects, "create", lambda **kw: (_ for _ in ()).throw(RuntimeError("Platte voll")))
    event_log.record("core.probe.x", source="core")  # kein Fehler beim Aufrufer
    event_log.record("crm.falsch", source="core")  # fremde Art: abgelehnt, still


def test_abgeschaltete_quelle_sammelt_nichts(db, monkeypatch):
    monkeypatch.setattr("core.backend.registry.state.is_enabled", lambda module: module != "crm")
    event_log.record("crm.lead.created", source="crm", subject_type="crm.lead", subject_id="1")
    assert not EventRecord.objects.exists()


def test_ausfall_und_wiederkehr_einer_aufgabe(db, monkeypatch, django_capture_on_commit_callbacks):
    zustand = {"kaputt": True}

    def job():
        if zustand["kaputt"]:
            raise RuntimeError("Gegenseite antwortet nicht")
        return "ok"

    aufgabe = Schedule(name="demo.holen", label="x", every=60, job=job, module="demo")
    with django_capture_on_commit_callbacks(execute=True):
        schedules.run(aufgabe)
        schedules.run(aufgabe)  # noch einmal gescheitert
        zustand["kaputt"] = False
        schedules.run(aufgabe)
        schedules.run(aufgabe)  # laeuft weiter - kein zweites „wieder da“
    arten = list(EventRecord.objects.order_by("id").values_list("kind", flat=True))
    assert arten == ["core.schedule.failed", "core.schedule.failed", "core.schedule.recovered"]
    ausfall = EventRecord.objects.filter(kind="core.schedule.failed").first()
    assert ausfall.subject_id == "demo.holen" and ausfall.properties["error"] == "Gegenseite antwortet nicht"


def test_aufbewahrung_und_vergessen(db, monkeypatch):
    monkeypatch.setenv("MODULSTACK_EVENT_LOG_DAYS", "30")
    event_log.record("core.probe.alt", source="core", at=timezone.now() - timedelta(days=31))
    event_log.record("core.probe.neu", source="core", subject_type="crm.lead", subject_id="7")
    assert "1 alte" in event_log.cleanup()
    assert list(EventRecord.objects.values_list("kind", flat=True)) == ["core.probe.neu"]
    assert event_log.forget("crm.lead", 7) == 1 and not EventRecord.objects.exists()
