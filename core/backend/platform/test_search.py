"""Suche ueber alle Module (Core 1.3.8, `platform/search.py`)."""

import pytest
from django.contrib.auth import get_user_model

from core.backend import registry


@pytest.fixture
def konto(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")


@pytest.fixture
def anbieter(monkeypatch):
    providers = {}
    monkeypatch.setattr(registry, "SEARCH_PROVIDERS", providers)
    return providers


def test_treffer_kommen_vom_modul_und_nur_als_pfad_der_app(client, konto, anbieter):
    def finden(user, text, limit):
        return [
            {"title": f"Treffer {text}", "kind": "core.test", "href": "/dashboard"},
            {"title": "Boese", "href": "https://boese.example"},
            {"title": "Auch boese", "href": "//boese.example"},
            {"title": "Tab", "href": "/\t/boese.example"},
            {"title": "Strich", "href": "/\\boese.example"},
            {"title": "", "href": "/leer"},
        ]

    anbieter["core"] = registry.SearchProvider(module="core", search=finden)
    body = client.get("/api/search", {"q": "Meier"}).json()
    assert body == {"groups": [{"module": "core", "hits": [
        {"title": "Treffer Meier", "kind": "core.test", "detail": "", "href": "/dashboard"}]}]}


def test_ein_gescheitertes_modul_nimmt_die_anderen_nicht_mit(client, konto, anbieter):
    def kaputt(user, text, limit):
        raise RuntimeError("weg")

    anbieter["kaputt"] = registry.SearchProvider(module="core", search=kaputt)
    assert client.get("/api/search", {"q": "Meier"}).json() == {"groups": []}


def test_abgeschaltete_module_suchen_nicht(client, konto, anbieter, monkeypatch):
    anbieter["scripts"] = registry.SearchProvider(module="scripts", search=lambda u, t, l: [{"title": "x", "href": "/x"}])
    monkeypatch.setattr("core.backend.registry.state.is_enabled", lambda name: False)
    monkeypatch.setattr("core.backend.platform.module_gate.is_enabled", lambda name: False)
    assert client.get("/api/search", {"q": "Meier"}).json() == {"groups": []}


def test_zu_kurz_oder_zu_lang(client, konto, anbieter):
    assert client.get("/api/search", {"q": "a"}).status_code == 400
    assert client.get("/api/search", {"q": "a" * 101}).status_code == 400


def test_ohne_anmeldung_nichts(client, db):
    assert client.get("/api/search", {"q": "Meier"}).status_code == 401


def test_nur_aus_der_sitzung_findet_mit_schluessel_nichts(client, konto, anbieter, monkeypatch):
    """`register_search(..., session_only=True)` (Mail): mit API-Schluessel kein zweiter Weg an `session_only` vorbei."""
    from django.test import Client

    from core.backend.platform.access import digest, new_secret
    from core.backend.platform.models import ApiKey

    # Schluessel ruhen ohne das Recht „Daten exportieren“ - hier hat anna es.
    monkeypatch.setattr("core.backend.platform.exports.can_export", lambda user: True)

    def finden(user, text, limit):
        return [{"title": "Betreff", "href": "/mail"}]

    anbieter["mail"] = registry.SearchProvider(module="core", search=finden, session_only=True)
    anbieter["offen"] = registry.SearchProvider(module="core", search=lambda u, t, l: [{"title": "Offen", "href": "/x"}])
    # In der Sitzung beide.
    assert [g["hits"][0]["title"] for g in client.get("/api/search", {"q": "Meier"}).json()["groups"]] == ["Betreff", "Offen"]
    secret = new_secret()
    ApiKey.objects.create(user=get_user_model().objects.get(username="anna"), name="k", key_hash=digest(secret),
                          prefix=secret[:8], scope=ApiKey.READ)
    response = Client().get("/api/search", {"q": "Meier"}, HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code == 200, response.content
    body = response.json()
    assert [g["hits"][0]["title"] for g in body["groups"]] == ["Offen"]
