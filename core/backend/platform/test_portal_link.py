"""Der Anmeldelink eines Portal-Kontos: anmelden ohne Passwort - und nur so, wie gedacht."""

import json

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import Client

from core.backend.platform.portal import (
    PortalAccountError,
    create_portal_user,
    issue_login_link,
    revoke_login_links,
    user_for_link,
)


@pytest.fixture(autouse=True)
def frische_bremse():
    cache.clear()


@pytest.fixture
def kai(db):
    return create_portal_user(username="kai", email="kai@acme.test", password=None, module="kundenportal", subject="o1")


def einloesen(client, secret):
    return client.post("/api/auth/link", data=json.dumps({"secret": secret}), content_type="application/json")


def test_der_link_meldet_an_ohne_passwort(client, kai):
    secret = issue_login_link(kai)
    assert len(secret) > 40 and not kai.has_usable_password()
    response = einloesen(client, secret)
    assert response.status_code == 200, response.content
    assert response.json()["username"] == "kai" and response.json()["password_set"] is False
    assert client.get("/api/auth/me").json()["username"] == "kai"


def test_ein_falscher_oder_alter_link_gilt_nicht(client, kai):
    alt = issue_login_link(kai)
    neu = issue_login_link(kai)  # ein neuer Link widerruft den alten
    assert einloesen(client, alt).status_code == 401
    assert einloesen(client, "ms_falsch").status_code == 401
    assert einloesen(client, neu).status_code == 200
    revoke_login_links(kai)
    assert user_for_link(neu) is None


def test_gesperrt_heisst_kein_link(client, kai):
    secret = issue_login_link(kai)
    kai.is_active = False
    kai.save()
    assert einloesen(client, secret).status_code == 401


def test_nur_portal_konten_haben_einen(db):
    chef = get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)
    with pytest.raises(PortalAccountError):
        issue_login_link(chef)


def test_kein_bearer_und_mit_csrf(kai):
    secret = issue_login_link(kai)
    # Als Schluessel taugt der Link nicht - keine Erweiterung meldet die Art an.
    # Geprüft an `/api/db` - `/api/auth/` erreicht ohnehin kein Schlüssel (SESSION_ONLY).
    assert Client().get("/api/db/user_settings", HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401
    assert Client().get("/api/auth/me", HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401
    # Login-CSRF wie bei /login: ohne Zeichen keine Sitzung.
    streng = Client(enforce_csrf_checks=True)
    assert einloesen(streng, secret).status_code == 403


def test_raten_wird_gebremst(client, kai):
    for _ in range(12):
        einloesen(client, "ms_geraten")
    assert einloesen(client, issue_login_link(kai)).status_code == 429


def test_das_erste_passwort_ohne_altes(client, kai):
    einloesen(client, issue_login_link(kai))
    response = client.post("/api/auth/password", data=json.dumps({"new_password": "ein-langes-Passwort-17"}),
                           content_type="application/json")
    assert response.status_code == 200, response.content
    kai.refresh_from_db()
    assert kai.check_password("ein-langes-Passwort-17")
    # Danach braucht jeder Wechsel das alte.
    wieder = client.post("/api/auth/password", data=json.dumps({"new_password": "noch-ein-Passwort-18"}),
                         content_type="application/json")
    assert wieder.status_code == 400


def test_das_erste_passwort_nur_frisch_nach_dem_link(client, kai):
    """An einem fremden, offenen Browser legt niemand ein Passwort fest: die Sitzung muss frisch sein."""
    einloesen(client, issue_login_link(kai))
    session = client.session
    session["modulstack_auth_at"] = 0  # wie vor Stunden
    session.save()
    response = client.post("/api/auth/password", data=json.dumps({"new_password": "ein-langes-Passwort-17"}),
                           content_type="application/json")
    assert response.status_code == 403
    kai.refresh_from_db()
    assert not kai.has_usable_password()


def test_ein_konto_aus_dem_anmeldedienst_setzt_kein_passwort_ohne_altes(client, db):
    """Sicherheits-Review 25.10.2026: nur ein Portal-Konto legt sein erstes Passwort ohne altes fest.
    Ein Konto aus Libre Workspace (OIDC, ohne Passwort) darf das nie - sonst ginge es am
    Anmeldedienst und seiner MFA vorbei."""
    chef = get_user_model().objects.create_user("chef", is_staff=True)
    chef.set_unusable_password()
    chef.save()
    client.force_login(chef, backend="django.contrib.auth.backends.ModelBackend")
    session = client.session
    import time

    session["modulstack_auth_at"] = time.time()  # frisch, wie gleich nach dem Anmeldedienst
    session.save()
    response = client.post("/api/auth/password", data=json.dumps({"new_password": "ein-langes-Passwort-17"}),
                           content_type="application/json")
    assert response.status_code == 400
    chef.refresh_from_db()
    assert not chef.has_usable_password()


def test_mit_eigenem_passwort_gilt_der_link_nicht_mehr(client, kai):
    """Sicherheits-Review 25.10.2026: der Link steht im Klartext in einer Mail - er gilt nur, bis
    der Kunde ein eigenes Passwort hat."""
    secret = issue_login_link(kai)
    einloesen(client, secret)
    client.post("/api/auth/password", data=json.dumps({"new_password": "ein-langes-Passwort-17"}),
                content_type="application/json")
    assert user_for_link(secret) is None
