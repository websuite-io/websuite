"""Webhooks (`core.webhooks`): erst nach dem Speichern, unterschrieben, wiederholt, nur fuer Admins."""

import hashlib
import hmac
import json
from datetime import timedelta

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend import registry
from core.backend.outbound import client as client_module
from core.backend.platform import events
from core.backend.platform.models import Webhook, WebhookDelivery
from core.backend.registry import Event

from . import delivery as queue

URL = "https://hooks.example.org/in"


@pytest.fixture
def angemeldet(monkeypatch):
    known = {
        "probe.lead.created": Event("probe.lead.created", "x.created", "core", {"id": "1"}),
        "probe.lead.won": Event("probe.lead.won", "x.won", "core", {}),
    }
    monkeypatch.setattr(registry, "EVENTS", known)
    monkeypatch.setattr(events, "EVENTS", known)
    return known


@pytest.fixture
def netz(monkeypatch):
    """Die Gegenseite: antwortet der Reihe nach mit den Status in `answers`."""
    calls, answers = [], []

    def handler(request):
        calls.append(request)
        answer = answers.pop(0) if answers else 200
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(answer, json={})

    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(handler))
    return calls, answers


@pytest.fixture
def admin(client, db, angemeldet):
    get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    assert client.login(username="chef", password="geheim123")
    return client


def post(client, path, body=None, method="post"):
    return getattr(client, method)(path, data=json.dumps(body or {}), content_type="application/json")


# --- Senden und Zustellen -----------------------------------------------------------


def test_erst_nach_dem_speichern_und_nur_an_passende(db, angemeldet, django_capture_on_commit_callbacks):
    passend = events.subscribe(URL, ["probe.lead.created"], label="n8n")
    events.subscribe(URL, ["probe.lead.won"], label="anderes")
    aus = events.subscribe(URL, ["probe.lead.created"], label="aus")
    events.set_enabled(aus, False)

    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        events.emit("probe.lead.created", {"id": "7"})
    assert not WebhookDelivery.objects.exists()  # vor dem Commit nichts

    for callback in callbacks:
        callback()
    delivery = WebhookDelivery.objects.get()
    assert delivery.webhook == passend
    assert delivery.payload["event"] == "probe.lead.created"
    assert delivery.payload["data"] == {"id": "7"}
    assert str(delivery.event_id) == delivery.payload["id"]


def test_abgeschaltetes_modul_sendet_nichts(db, angemeldet, monkeypatch, django_capture_on_commit_callbacks):
    monkeypatch.setattr(events, "is_enabled", lambda module: False)
    events.subscribe(URL, ["probe.lead.created"], label="n8n")
    with django_capture_on_commit_callbacks(execute=True):
        events.emit("probe.lead.created", {"id": "7"})
    assert not WebhookDelivery.objects.exists()


def test_zustellung_ist_unterschrieben(db, angemeldet, netz, django_capture_on_commit_callbacks):
    calls, _ = netz
    hook = events.subscribe(URL, ["probe.lead.created"], label="n8n")
    with django_capture_on_commit_callbacks(execute=True):
        events.emit("probe.lead.created", {"id": "7"})

    assert "1 von 1 zugestellt" in queue.run()
    request = calls[0]
    timestamp = request.headers["X-Modulstack-Timestamp"]
    expected = hmac.new(hook.secret.encode(), f"{timestamp}.".encode() + request.content, hashlib.sha256).hexdigest()
    assert request.headers["X-Modulstack-Signature"] == f"sha256={expected}"
    assert request.headers["X-Modulstack-Event"] == "probe.lead.created"
    assert json.loads(request.content)["data"] == {"id": "7"}
    delivery = WebhookDelivery.objects.get()
    assert delivery.state == WebhookDelivery.DONE and delivery.last_status == 200
    hook.refresh_from_db()
    assert hook.last_delivery_ok is True


def test_wiederholen_bei_5xx_aufgeben_bei_4xx(db, angemeldet, netz, django_capture_on_commit_callbacks):
    _, answers = netz
    events.subscribe(URL, ["probe.lead.created"], label="n8n")
    with django_capture_on_commit_callbacks(execute=True):
        events.emit("probe.lead.created", {"id": "7"})

    answers.append(503)
    queue.run()
    delivery = WebhookDelivery.objects.get()
    assert delivery.state == WebhookDelivery.PENDING and delivery.attempts == 1
    assert delivery.next_attempt_at > timezone.now()
    assert "Nichts fällig" in queue.run()  # die Pause gilt

    delivery.next_attempt_at = timezone.now() - timedelta(seconds=1)
    delivery.save()
    answers.append(404)
    queue.run()
    delivery.refresh_from_db()
    assert delivery.state == WebhookDelivery.FAILED and delivery.last_status == 404


def test_nach_dem_letzten_versuch_gescheitert(db, angemeldet, netz):
    _, answers = netz
    hook = events.subscribe(URL, ["probe.lead.created"], label="n8n")
    delivery = WebhookDelivery.objects.create(webhook=hook, event_id="00000000-0000-0000-0000-000000000001",
                                              event="probe.lead.created", payload={}, next_attempt_at=timezone.now(),
                                              attempts=len(queue.BACKOFF))
    answers.append(httpx.ConnectError("weg"))
    queue.deliver(delivery)
    assert delivery.state == WebhookDelivery.FAILED
    hook.refresh_from_db()
    assert hook.failures == 1


def test_schaltet_sich_nach_zu_vielen_fehlern_ab(db, angemeldet, netz):
    _, answers = netz
    hook = events.subscribe(URL, ["probe.lead.created"], label="n8n")
    hook.failures = queue.MAX_FAILURES - 1
    hook.save()
    delivery = WebhookDelivery.objects.create(webhook=hook, event_id="00000000-0000-0000-0000-000000000001",
                                              event="probe.lead.created", payload={}, next_attempt_at=timezone.now())
    answers.append(410)
    queue.deliver(delivery)
    hook.refresh_from_db()
    assert hook.enabled is False and "50" in hook.disabled_reason
    assert queue.interval() == 0


def test_altes_protokoll_wird_geloescht(db, angemeldet, netz):
    hook = events.subscribe(URL, ["probe.lead.created"], label="n8n")
    alt = WebhookDelivery.objects.create(webhook=hook, event_id="00000000-0000-0000-0000-000000000001",
                                         event="probe.lead.created", payload={}, next_attempt_at=timezone.now(),
                                         state=WebhookDelivery.DONE)
    WebhookDelivery.objects.filter(pk=alt.pk).update(created_at=timezone.now() - timedelta(days=8))
    queue.run()
    assert not WebhookDelivery.objects.exists()


def test_adresse_muss_https_sein(db, angemeldet):
    with pytest.raises(ValueError):
        events.subscribe("http://hooks.example.org/in", ["probe.lead.created"], label="x")
    with pytest.raises(ValueError):
        events.subscribe(URL, ["probe.lead.tippfehler"], label="x")
    assert events.subscribe("http://localhost:5678/webhook/x", ["probe.lead.created"], label="x").url


# --- API -----------------------------------------------------------------------------


def test_nur_admins(client, db, angemeldet):
    get_user_model().objects.create_user("mitarbeiter", password="geheim123")
    assert client.login(username="mitarbeiter", password="geheim123")
    assert client.get("/api/webhooks").status_code == 403
    assert client.get("/api/events").status_code == 200


def test_anlegen_zeigt_geheimnis_einmal(admin):
    response = post(admin, "/api/webhooks", {"label": "n8n", "url": URL, "events": ["probe.lead.created"]})
    assert response.status_code == 200, response.content
    data = response.json()
    secret = data["created"]["secret"]
    assert secret.startswith("whsec_")
    assert secret not in json.dumps(admin.get("/api/webhooks").json())
    assert [e["name"] for e in data["events"]] == ["probe.lead.created", "probe.lead.won"]


def test_fehler_in_der_eingabe(admin):
    assert post(admin, "/api/webhooks", {"url": "ftp://x", "events": []}).status_code == 400
    assert post(admin, "/api/webhooks", {"url": URL, "events": ["gibt.es.nicht"]}).status_code == 400


def test_webhook_eines_moduls_nur_schalten(admin):
    hook = events.subscribe(URL, ["probe.lead.created"], label="Vorlage", module="automationen")
    assert post(admin, f"/api/webhooks/{hook.pk}", {"label": "anders"}, "put").status_code == 409
    assert admin.delete(f"/api/webhooks/{hook.pk}").status_code == 409
    assert post(admin, f"/api/webhooks/{hook.pk}", {"enabled": False}, "put").status_code == 200
    hook.refresh_from_db()
    assert hook.enabled is False


def test_testereignis_und_erneut_senden(admin, netz):
    calls, answers = netz
    hook = events.subscribe(URL, ["probe.lead.created"], label="n8n")
    answers.append(500)
    result = post(admin, f"/api/webhooks/{hook.pk}/test").json()
    assert result["state"] == "failed" and result["last_status"] == 500  # Test wiederholt nicht
    assert json.loads(calls[0].content)["event"] == queue.TEST_EVENT
    hook.refresh_from_db()
    assert hook.failures == 0  # ein Test zaehlt nicht als Fehler

    again = post(admin, f"/api/webhooks/deliveries/{result['id']}/resend").json()
    assert again["state"] == "pending" and again["event_id"] == result["event_id"]
    assert len(admin.get(f"/api/webhooks/{hook.pk}/deliveries").json()["deliveries"]) == 2


def test_entfernen(admin):
    created = post(admin, "/api/webhooks", {"url": URL, "events": ["probe.lead.won"]}).json()["created"]
    assert admin.delete(f"/api/webhooks/{created['id']}").json()["webhooks"] == []
    assert admin.delete(f"/api/webhooks/{created['id']}").status_code == 404


# --- Eine Erweiterung des Core: aus heisst aus (core.webhooks) ---------------------------------


def test_aus_heisst_aus(admin, settings, netz, django_capture_on_commit_callbacks):
    """Aus: nichts in die Warteschlange, der Zeitplan ruht, `/api/webhooks` fehlt - Abonnements bleiben."""
    from core.backend.registry import SCHEDULES
    from core.backend.registry.state import ModuleState, is_enabled, write_state

    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    hook = events.subscribe(URL, ["probe.lead.created"], label="n8n", module="automationen")
    assert admin.get("/api/webhooks").status_code == 200
    write_state(settings.DATA_DIR, ModuleState((), frozenset({"core.webhooks"})))

    assert not is_enabled("core.webhooks")
    assert admin.get("/api/webhooks").status_code == 404
    assert post(admin, f"/api/webhooks/{hook.pk}/test").status_code == 404
    with django_capture_on_commit_callbacks(execute=True):
        events.emit("probe.lead.created", {"id": "7"})
    assert not WebhookDelivery.objects.exists()
    assert SCHEDULES["core.webhooks"].module == "core.webhooks"
    # Die Liste der Ereignisse (Automationen) und das Abonnement gehoeren dem Core.
    assert admin.get("/api/events").status_code == 200
    assert Webhook.objects.filter(pk=hook.pk).exists()


def test_erweiterung_setzt_webhooks_voraus():
    """`depends_on: ["core.webhooks"]` (etwa n8n): erst die Erweiterung aus, dann die Webhooks."""
    from core.backend.registry.state import ModuleState, StateError, with_enabled

    deps = {"automationen": (), "automationen.n8n": ("core.webhooks",)}
    state = ModuleState(("automationen",))
    with pytest.raises(StateError, match="automationen.n8n"):
        with_enabled(state, "core.webhooks", False, deps)
    ohne_n8n = with_enabled(state, "automationen.n8n", False, deps)
    assert "core.webhooks" in with_enabled(ohne_n8n, "core.webhooks", False, deps).disabled
    # Ist das Modul aus, haelt seine Erweiterung die Webhooks nicht fest.
    assert "core.webhooks" in with_enabled(ModuleState(("automationen",), frozenset({"automationen"})),
                                           "core.webhooks", False, deps).disabled


def test_ruht_ohne_webhooks(settings, tmp_path):
    """Eine erfundene Erweiterung, die die Webhooks nennt, ruht, solange sie aus sind - ihr Modul nicht."""
    from dataclasses import replace

    from core.backend.registry.activation import ExtensionSpec
    from core.backend.registry.state import ModuleState, is_enabled, write_state

    settings.DATA_DIR = tmp_path
    n8n = ExtensionSpec(module="automationen", name="n8n", version="0.1.0", requires_core=">=1.0",
                        depends_on=("core.webhooks",))
    settings.PRODUCT = replace(settings.PRODUCT, extensions=(*settings.PRODUCT.extensions, n8n))
    assert is_enabled("automationen.n8n")
    write_state(tmp_path, ModuleState(("automationen",), frozenset({"core.webhooks"})))
    assert not is_enabled("automationen.n8n") and is_enabled("automationen")
