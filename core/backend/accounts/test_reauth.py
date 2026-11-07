"""Noch einmal anmelden vor Heiklem (`accounts/reauth.py`)."""

import json
import time

import pytest
from django.contrib.auth import get_user_model
from django.test import RequestFactory

from core.backend.accounts import reauth

PASSWORD = "ein-langes-Passwort-17"


def post(client, url, body):
    return client.post(url, data=json.dumps(body), content_type="application/json")


@pytest.fixture
def anna(db, client):
    get_user_model().objects.create_user("anna", password=PASSWORD, is_staff=True)
    assert post(client, "/api/auth/login", {"username": "anna", "password": PASSWORD}).status_code == 200
    return client


def test_nach_der_anmeldung_frisch_spaeter_nicht(anna):
    session = anna.session
    assert time.time() < session[reauth.SESSION_KEY] + 15 * 60
    session[reauth.SESSION_KEY] = time.time() - 16 * 60
    session.save()
    request = RequestFactory().get("/")
    request.session = anna.session
    with pytest.raises(reauth.ReauthRequired):
        reauth.require_recent_login(request)


def test_mit_dem_passwort_wieder_frisch(anna):
    session = anna.session
    session[reauth.SESSION_KEY] = 0
    session.save()
    assert post(anna, "/api/auth/reauth", {"password": "falsch"}).status_code == 403
    antwort = post(anna, "/api/auth/reauth", {"password": PASSWORD})
    assert antwort.status_code == 200
    assert antwort.json()["fresh_until"] > time.time() + 14 * 60


def test_me_nennt_den_weg(anna, db):
    assert anna.get("/api/auth/me").json()["reauth"] == "password"
    ohne = get_user_model().objects.create_user("oidc-konto")
    ohne.set_unusable_password()
    assert reauth.method(ohne) == "oidc"


def test_heikle_aktionen_brauchen_frische_anmeldung(client, db):
    """Schluessel, Verbindungen, Webhooks, Module: nach 15 Minuten erst wieder mit Passwort (Review 21.10.2026)."""
    import json

    from django.contrib.auth import get_user_model

    from core.backend.accounts.reauth import SESSION_KEY

    get_user_model().objects.create_user("chefin", password="Richtig-2026-x", is_staff=True)
    assert client.login(username="chefin", password="Richtig-2026-x")
    session = client.session
    session[SESSION_KEY] = 0  # Anmeldung von gestern
    session.save()

    def post(path, body):
        return client.post(path, data=json.dumps(body), content_type="application/json")

    for path, body in (("/api/api-keys", {"name": "x"}), ("/api/webhooks", {"url": "https://x.example", "events": []}),
                       ("/api/connections", {"kind": "x", "label": "x"})):
        response = post(path, body)
        assert response.status_code == 403 and response.json()["code"] == "reauth_required", path

    assert post("/api/auth/reauth", {"password": "Richtig-2026-x"}).status_code == 200
    assert post("/api/api-keys", {"name": "Claude Code"}).status_code == 200
