"""Suche über alle Module (KI 1.0): nur die eigenen Unterhaltungen, nur mit `ki.chat`, nur aus der Sitzung."""

import pytest
from django.conf import settings as django_settings
from django.contrib.auth import get_user_model
from django.test import Client

from core.backend.platform.access import digest, new_secret
from core.backend.platform.models import ApiKey
from core.backend.registry.rights import write_rights

from .models import Conversation

PASSWORD = "geheim-2026-x"


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def welt(db):
    User = get_user_model()
    anna = User.objects.create_user("anna", password=PASSWORD)
    ben = User.objects.create_user("ben", password=PASSWORD)
    write_rights(django_settings.DATA_DIR, {"users": {"anna": ["ki.chat"], "ben": ["ki.chat"]}})
    eigene = Conversation.objects.create(user=anna, title="Angebot Müller kürzen", model="llama3")
    Conversation.objects.create(user=ben, title="Müller geheim")
    return {"anna": anna, "ben": ben, "eigene": eigene}


def treffer(client, q="Müller"):
    response = client.get("/api/search", {"q": q})
    assert response.status_code == 200, response.content
    return [hit for group in response.json()["groups"] if group["module"] == "ki" for hit in group["hits"]]


def angemeldet(username):
    client = Client()
    assert client.login(username=username, password=PASSWORD)
    return client


def test_findet_nur_eigene_unterhaltungen(welt):
    assert treffer(angemeldet("anna")) == [{"title": "Angebot Müller kürzen", "kind": "ki.search.conversation",
                                            "detail": "llama3", "href": f"/ki/{welt['eigene'].pk}"}]


def test_ohne_recht_nichts(welt):
    write_rights(django_settings.DATA_DIR, {"users": {"ben": ["ki.chat"]}})
    assert treffer(angemeldet("anna")) == []


def test_auch_ein_administrator_sieht_fremde_nicht(welt):
    get_user_model().objects.create_user("chef", password=PASSWORD, is_staff=True)
    assert treffer(angemeldet("chef")) == []


def test_mit_api_schluessel_nichts(welt, monkeypatch):
    """`/api/ki` ist nur aus der Sitzung erreichbar - die Suche darf kein zweiter Weg daran vorbei sein."""
    monkeypatch.setattr("core.backend.platform.exports.can_export", lambda user: True)
    secret = new_secret()
    ApiKey.objects.create(user=welt["anna"], name="k", key_hash=digest(secret), prefix=secret[:8], scope=ApiKey.READ)
    response = Client().get("/api/search", {"q": "Müller"}, HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code == 200, response.content
    assert [g for g in response.json()["groups"] if g["module"] == "ki"] == []
