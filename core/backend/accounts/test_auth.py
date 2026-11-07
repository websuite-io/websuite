"""Anmelden und Passwortwechsel - ohne ein einziges Modul."""

import json

import pytest
from django.contrib.auth import get_user_model


@pytest.fixture
def users(db):
    User = get_user_model()
    mine = User.objects.create_user("dustin", password="geheim123")
    theirs = User.objects.create_user("fremd", password="geheim123")
    return mine, theirs


@pytest.fixture
def signed_in(client, users):
    mine, _ = users
    assert client.login(username="dustin", password="geheim123")
    return mine


def test_signing_in_returns_who_you_are(client, users):
    response = client.post(
        "/api/auth/login",
        data=json.dumps({"username": "dustin", "password": "geheim123"}),
        content_type="application/json",
    )
    assert response.status_code == 200
    assert response.json()["username"] == "dustin"


def test_a_wrong_password_is_refused(client, users):
    response = client.post(
        "/api/auth/login",
        data=json.dumps({"username": "dustin", "password": "falsch"}),
        content_type="application/json",
    )
    assert response.status_code == 401


# --- Passwortwechsel -------------------------------------------------------
#
# Der eigentliche Test ist der letzte: nach `set_password` dreht Django den
# Session-Hash, und ohne `update_session_auth_hash` wirft der Erfolg den
# Benutzer aus seiner eigenen Sitzung. Das sieht wie ein Rauswurf aus und waere
# von Hand kaum reproduzierbar - also steht es hier.


def change_password(client, current, new):
    return client.post(
        "/api/auth/password",
        data=json.dumps({"current_password": current, "new_password": new}),
        content_type="application/json",
    )


def test_an_anonymous_request_cannot_change_a_password(client, users):
    assert change_password(client, "geheim123", "nochgeheimer456").status_code == 401


def test_a_wrong_current_password_is_refused(client, signed_in):
    response = change_password(client, "falsch", "nochgeheimer456")

    assert response.status_code == 400
    assert "aktuelle Passwort" in response.json()["detail"]
    signed_in.refresh_from_db()
    assert signed_in.check_password("geheim123")


def test_a_new_password_that_breaks_the_rules_is_refused(client, signed_in):
    response = change_password(client, "geheim123", "kurz")

    assert response.status_code == 400
    # Die Meldung kommt woertlich aus AUTH_PASSWORD_VALIDATORS, nicht von hier.
    assert response.json()["detail"]
    signed_in.refresh_from_db()
    assert signed_in.check_password("geheim123")


def test_the_new_password_may_not_be_the_old_one(client, signed_in):
    assert change_password(client, "geheim123", "geheim123").status_code == 400


def test_a_changed_password_keeps_the_session_alive(client, signed_in):
    response = change_password(client, "geheim123", "nochgeheimer456")

    assert response.status_code == 200
    signed_in.refresh_from_db()
    assert signed_in.check_password("nochgeheimer456")

    # Das Eigentliche: ohne `update_session_auth_hash` waere das hier eine 401.
    assert client.get("/api/auth/me").status_code == 200


def test_the_new_password_works_for_signing_in_again(client, signed_in):
    assert change_password(client, "geheim123", "nochgeheimer456").status_code == 200

    client.logout()
    assert not client.login(username="dustin", password="geheim123")
    assert client.login(username="dustin", password="nochgeheimer456")


# --- Login-CSRF (Review w3 vom 21.10.2026, F2) ---------------------------------------------


def _login(client, password="geheim123", **extra):
    import json as _json

    return client.post("/api/auth/login", data=_json.dumps({"username": "csrf-probe", "password": password}),
                       content_type="application/json", **extra)


def test_login_braucht_csrf(db):
    from django.contrib.auth import get_user_model
    from django.test import Client

    get_user_model().objects.create_user("csrf-probe", password="geheim123")
    client = Client(enforce_csrf_checks=True)

    # Ohne Keks und Zeichen, auch als text/plain von fremder Seite: keine Anmeldung.
    assert _login(client).status_code == 403
    fremd = client.post("/api/auth/login", data='{"username": "csrf-probe", "password": "geheim123"}',
                        content_type="text/plain", HTTP_ORIGIN="https://evil.example")
    assert fremd.status_code == 403 and "_auth_user_id" not in client.session

    # Erstbesuch: /config setzt den Keks, mit Zeichen klappt es.
    assert client.get("/api/auth/config").status_code == 200
    token = client.cookies["csrftoken"].value
    assert _login(client, HTTP_X_CSRFTOKEN="falsch" * 6).status_code == 403
    assert _login(client, HTTP_X_CSRFTOKEN=token).status_code == 200
    assert "_auth_user_id" in client.session
    # Django dreht das Zeichen bei der Anmeldung.
    assert client.cookies["csrftoken"].value != token


def test_falsches_passwort_mit_csrf_bleibt_401(db):
    from django.contrib.auth import get_user_model
    from django.test import Client

    get_user_model().objects.create_user("csrf-probe", password="geheim123")
    client = Client(enforce_csrf_checks=True)
    client.get("/api/auth/config")
    assert _login(client, "falsch", HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value).status_code == 401
