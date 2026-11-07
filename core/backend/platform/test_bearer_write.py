"""Schreiben mit Schluessel geht ohne CSRF - mit Sitzung nur mit CSRF-Zeichen. Webhooks nur mit Sitzung."""

import json

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from core.backend import registry
from core.backend.platform import events
from core.backend.platform.access import digest, new_secret
from core.backend.platform.models import ApiKey, Webhook
from core.backend.registry import Event

BODY = {"url": "https://hooks.example.org/in", "events": ["probe.lead.created"]}


@pytest.fixture(autouse=True)
def angemeldet(monkeypatch):
    known = {"probe.lead.created": Event("probe.lead.created", "x", "core", {})}
    monkeypatch.setattr(registry, "EVENTS", known)
    monkeypatch.setattr(events, "EVENTS", known)


@pytest.fixture
def chef(db):
    return get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)


def key(user, scope=ApiKey.WRITE) -> str:
    secret = new_secret()
    ApiKey.objects.create(user=user, name="n8n", scope=scope, prefix=secret[:10], key_hash=digest(secret))
    return secret


def post(client, **extra):
    return client.post("/api/webhooks", data=json.dumps(BODY), content_type="application/json", **extra)


def test_schluessel_schreibt_ohne_csrf(chef):
    client = Client(enforce_csrf_checks=True)
    response = client.patch("/api/db/user_settings?user_id=eq.%d" % chef.pk, data=json.dumps({"language": "en"}),
                            content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {key(chef)}")
    assert response.status_code == 200, response.content


def test_webhooks_nicht_mit_schluessel(chef):
    client = Client(enforce_csrf_checks=True)
    assert post(client, HTTP_AUTHORIZATION=f"Bearer {key(chef)}").status_code in (401, 403)
    assert not Webhook.objects.exists()


def test_nur_lesen_bleibt_nur_lesen(chef):
    client = Client(enforce_csrf_checks=True)
    response = client.patch("/api/db/user_settings?user_id=eq.%d" % chef.pk, data=json.dumps({"language": "en"}),
                            content_type="application/json", HTTP_AUTHORIZATION=f"Bearer {key(chef, ApiKey.READ)}")
    assert response.status_code == 403


def test_sitzung_braucht_weiter_csrf(chef):
    client = Client(enforce_csrf_checks=True)
    assert client.login(username="chef", password="geheim123")
    assert post(client).status_code == 403
    assert post(client, HTTP_AUTHORIZATION="Bearer ms_falsch").status_code == 403
    assert not Webhook.objects.exists()
