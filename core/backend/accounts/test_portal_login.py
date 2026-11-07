"""Anmelden im Portal in zwei Schritten: E-Mail, dann Passwort oder Code per Mail (Kunden-Portal 0.5)."""

import json
import re
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from core.backend.accounts import portal_login
from core.backend.database.companies import first_company
from core.backend.platform.models import ApiKey, Company
from core.backend.platform.portal import create_portal_user

PASSWORD = "Portal-Passwort-2026"
HOST_A, HOST_B = "portal.a.example", "portal.b.example"


@pytest.fixture(autouse=True)
def welt(db, settings, monkeypatch):
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    settings.MAIL_CONFIGURED = True
    settings.ALLOWED_HOSTS = [*settings.ALLOWED_HOSTS, HOST_A, HOST_B]
    cache.clear()
    from core.backend.accounts import password_reset

    # Gesendet wird nach der Antwort - hier gleich, damit die Tests die Mail sehen.
    monkeypatch.setattr(password_reset, "in_background", lambda job: job())


@pytest.fixture
def ohne(db):
    """Ein Zugang ohne Passwort - Benutzername ist die Adresse."""
    return create_portal_user(username="kai@acme.test", email="kai@acme.test", password=None,
                              module="kundenportal", subject="o1", first_name="Kai")


@pytest.fixture
def mit(db):
    return create_portal_user(username="lea@acme.test", email="lea@acme.test", password=PASSWORD,
                              module="kundenportal", subject="o1")


def post(client, url, body):
    return client.post(url, data=json.dumps(body), content_type="application/json")


def start(client, email):
    return post(client, "/api/auth/portal/start", {"email": email})


def einloesen(client, email, code):
    return post(client, "/api/auth/portal/code", {"email": email, "code": code})


def code_aus(message) -> str:
    return re.search(r"^(\d{6})$", message.body, re.MULTILINE).group(1)


# --- Ablauf ---------------------------------------------------------------------------------------


def test_code_von_ende_zu_ende(client, ohne):
    antwort = start(client, "Kai@Acme.test")
    assert antwort.status_code == 200 and antwort.json()["step"] == "code"
    assert antwort.json()["minutes"] == 30
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["kai@acme.test"]
    assert "30" in mail.outbox[0].body and "Hallo Kai" in mail.outbox[0].body
    code = code_aus(mail.outbox[0])
    # Nur der Hash steht in der Datenbank - nie der Code.
    zeile = ApiKey.objects.get(user=ohne, kind=ApiKey.CODE)
    assert code not in zeile.key_hash and zeile.key_hash == portal_login.code_hash(zeile.pk, code)
    angemeldet = einloesen(client, "kai@acme.test", code)
    assert angemeldet.status_code == 200, angemeldet.content
    assert angemeldet.json()["username"] == "kai@acme.test" and angemeldet.json()["password_set"] is False
    assert client.get("/api/auth/me").status_code == 200
    # Frisch angemeldet: das erste Passwort lässt sich gleich setzen.
    assert post(client, "/api/auth/password", {"new_password": "Neues-Passwort-77"}).status_code == 200


def test_code_gilt_nur_einmal(ohne):
    start(Client(), "kai@acme.test")
    code = code_aus(mail.outbox[0])
    assert einloesen(Client(), "kai@acme.test", code).status_code == 200
    assert einloesen(Client(), "kai@acme.test", code).status_code == 401


def test_neuer_code_widerruft_den_alten(ohne):
    alt = portal_login.issue_code(ohne)
    neu = portal_login.issue_code(ohne)
    assert einloesen(Client(), "kai@acme.test", alt).status_code == 401 or alt == neu
    assert einloesen(Client(), "kai@acme.test", neu).status_code == 200


def test_abgelaufen(ohne):
    code = portal_login.issue_code(ohne)
    ApiKey.objects.filter(user=ohne, kind=ApiKey.CODE).update(expires_at=timezone.now() - timedelta(seconds=1))
    assert einloesen(Client(), "kai@acme.test", code).status_code == 401


def test_fuenf_falsche_und_der_code_ist_weg(ohne):
    code = portal_login.issue_code(ohne)
    falsch = f"{(int(code) + 1) % 10**6:06d}"
    for _ in range(portal_login.MAX_ATTEMPTS):
        # Jeder Versuch von einem anderen Browser - die Bremse je Adresse greift so nicht, nur der Code.
        assert einloesen(Client(REMOTE_ADDR=f"10.0.0.{_ + 1}"), "kai@acme.test", falsch).status_code == 401
    zeile = ApiKey.objects.get(user=ohne, kind=ApiKey.CODE)
    assert zeile.attempts == portal_login.MAX_ATTEMPTS and zeile.revoked_at is not None
    assert einloesen(Client(REMOTE_ADDR="10.0.1.1"), "kai@acme.test", code).status_code == 401


def test_raten_wird_gebremst(ohne):
    client = Client()
    for _ in range(5):
        einloesen(client, "kai@acme.test", "000000")
    code = portal_login.issue_code(ohne)
    assert einloesen(client, "kai@acme.test", code).status_code == 429


# --- Keine Aufzählung -----------------------------------------------------------------------------


def test_unbekannt_antwortet_wie_ohne_passwort(ohne):
    bekannt, unbekannt = start(Client(), "kai@acme.test"), start(Client(), "niemand@acme.test")
    assert bekannt.status_code == unbekannt.status_code == 200
    assert bekannt.json() == unbekannt.json()
    assert len(mail.outbox) == 1  # nur an den echten Zugang
    assert einloesen(Client(), "niemand@acme.test", "123456").status_code == 401


def test_gesperrt_wie_unbekannt(ohne):
    ohne.is_active = False
    ohne.save()
    assert start(Client(), "kai@acme.test").json()["step"] == "code"
    assert mail.outbox == []


def test_team_ohne_passwort_bekommt_keinen_code(db):
    get_user_model().objects.create_user("sso", email="sso@team.test")  # Anmeldedienst: kein Passwort
    assert start(Client(), "sso@team.test").json()["step"] == "code"
    assert mail.outbox == []


def test_mit_passwort_kommt_der_passwortschritt(mit):
    antwort = start(Client(), "lea@acme.test")
    assert antwort.json() == {"step": "password"} and mail.outbox == []
    client = Client()
    assert post(client, "/api/auth/portal/password", {"email": "lea@acme.test", "password": "falsch"}).status_code == 401
    angemeldet = post(client, "/api/auth/portal/password", {"email": "LEA@acme.test", "password": PASSWORD})
    assert angemeldet.status_code == 200 and angemeldet.json()["username"] == "lea@acme.test"


def test_team_konto_mit_passwort_wie_bisher(db):
    """Auf der Portal-Seite meldet sich das Team weiter an - mit Benutzername oder Adresse und Passwort."""
    get_user_model().objects.create_user("chefin", email="chefin@team.test", password=PASSWORD, is_staff=True)
    assert start(Client(), "chefin@team.test").json() == {"step": "password"}
    client = Client()
    assert post(client, "/api/auth/portal/password", {"email": "chefin@team.test", "password": PASSWORD}).status_code == 200
    # Der Code gilt nie für ein Konto des Teams.
    assert einloesen(Client(), "chefin@team.test", "123456").status_code == 401


def test_passwortschritt_bremst(mit):
    client = Client()
    for _ in range(5):
        post(client, "/api/auth/portal/password", {"email": "lea@acme.test", "password": "falsch"})
    assert post(client, "/api/auth/portal/password", {"email": "lea@acme.test", "password": PASSWORD}).status_code == 429


# --- Bremsen beim Versand -------------------------------------------------------------------------


def test_versand_je_adresse_gebremst(ohne):
    for i in range(portal_login.SEND_LIMIT):
        assert start(Client(REMOTE_ADDR=f"10.1.0.{i + 1}"), "kai@acme.test").status_code == 200
    assert start(Client(REMOTE_ADDR="10.1.1.1"), "kai@acme.test").status_code == 429
    # Unbekannte Adressen zählen genauso.
    for i in range(portal_login.SEND_LIMIT):
        start(Client(REMOTE_ADDR=f"10.2.0.{i + 1}"), "niemand@acme.test")
    assert start(Client(REMOTE_ADDR="10.2.1.1"), "niemand@acme.test").status_code == 429


def test_versand_je_browser_gebremst(db):
    client = Client()
    for i in range(portal_login.SEND_IP_LIMIT):
        assert start(client, f"n{i}@acme.test").status_code == 200
    assert start(client, "noch-einer@acme.test").status_code == 429


def test_erneut_senden_erst_nach_wartezeit(ohne):
    start(Client(), "kai@acme.test")
    start(Client(), "kai@acme.test")
    assert len(mail.outbox) == 1
    cache.delete(f"portal-code:{ohne.pk}")
    start(Client(), "kai@acme.test")
    assert len(mail.outbox) == 2
    # Nur der neueste gilt.
    assert einloesen(Client(), "kai@acme.test", code_aus(mail.outbox[0])).status_code in (401,) or \
        code_aus(mail.outbox[0]) == code_aus(mail.outbox[1])
    assert einloesen(Client(), "kai@acme.test", code_aus(mail.outbox[1])).status_code == 200


# --- Einstellung und Unternehmen ------------------------------------------------------------------


def test_passwort_pflicht_heisst_kein_code(ohne):
    Company.objects.update(portal_code_login=False)
    code = portal_login.issue_code(ohne)  # etwa vor dem Umschalten verschickt
    for adresse in ("kai@acme.test", "niemand@acme.test"):
        assert start(Client(), adresse).json() == {"step": "set_password"}
    assert mail.outbox == []
    assert einloesen(Client(), "kai@acme.test", code).status_code == 401
    # „Passwort vergessen“ hilft auch einem Zugang ohne Passwort.
    assert post(Client(), "/api/auth/password-reset", {"login": "kai@acme.test"}).status_code == 200
    assert len(mail.outbox) == 1 and "/passwort?uid=" in mail.outbox[0].body


def test_ohne_mailserver_kein_code(settings, ohne):
    settings.MAIL_CONFIGURED = False
    assert start(Client(), "kai@acme.test").json() == {"step": "set_password"}


def test_passwort_vergessen_nie_fuer_den_anmeldedienst(db):
    get_user_model().objects.create_user("sso", email="sso@team.test")
    post(Client(), "/api/auth/password-reset", {"login": "sso@team.test"})
    assert mail.outbox == []


@pytest.fixture
def zwei(db, ohne):
    a = first_company()
    Company.objects.filter(pk=a.pk).update(portal_host=HOST_A)
    b = Company.objects.create(name="OpenMoto", short="OM", position=1, portal_host=HOST_B,
                               mail_from="OpenMoto <hallo@b.example>")
    bea = create_portal_user(username="bea@b.test", email="bea@b.test", password=None, module="kundenportal",
                             subject="o2", company=b, first_name="Bea")
    return {"a": a, "b": b, "bea": bea}


def test_fremdes_unternehmen_wie_unbekannt(zwei):
    # Bea gehört zu B: im Portal von A unbekannt - keine Mail, kein Code.
    assert start(Client(HTTP_HOST=HOST_A), "bea@b.test").json()["step"] == "code"
    assert mail.outbox == []
    code = portal_login.issue_code(zwei["bea"])
    assert einloesen(Client(HTTP_HOST=HOST_A), "bea@b.test", code).status_code == 401
    # Im eigenen Portal: Mail im Namen von B, vom Absender von B.
    assert start(Client(HTTP_HOST=HOST_B), "bea@b.test").json()["step"] == "code"
    assert mail.outbox[0].from_email == "OpenMoto <hallo@b.example>" and "OpenMoto" in mail.outbox[0].subject
    assert einloesen(Client(HTTP_HOST=HOST_B), "bea@b.test", code_aus(mail.outbox[0])).status_code == 200


def test_einstellung_je_unternehmen(zwei):
    Company.objects.filter(pk=zwei["b"].pk).update(portal_code_login=False)
    assert start(Client(HTTP_HOST=HOST_B), "bea@b.test").json() == {"step": "set_password"}
    assert start(Client(HTTP_HOST=HOST_A), "kai@acme.test").json()["step"] == "code"
    # Ohne eigene Adresse gilt die strengste Einstellung - sonst verriete die Antwort das Unternehmen.
    assert start(Client(), "kai@acme.test").json() == {"step": "set_password"}
    assert start(Client(), "niemand@acme.test").json() == {"step": "set_password"}


# --- Sicherheit -----------------------------------------------------------------------------------


def test_login_csrf(ohne):
    streng = Client(enforce_csrf_checks=True)
    assert start(streng, "kai@acme.test").status_code == 403
    assert einloesen(streng, "kai@acme.test", "123456").status_code == 403
    assert post(streng, "/api/auth/portal/password", {"email": "kai@acme.test", "password": "x"}).status_code == 403


def test_code_ist_kein_schluessel(ohne):
    code = portal_login.issue_code(ohne)
    for geheimnis in (code, ApiKey.objects.get(user=ohne, kind=ApiKey.CODE).key_hash):
        assert Client().get("/api/db/user_settings", HTTP_AUTHORIZATION=f"Bearer {geheimnis}").status_code == 401


def test_eigenes_passwort_widerruft_offene_codes(client, ohne):
    start(client, "kai@acme.test")
    assert einloesen(client, "kai@acme.test", code_aus(mail.outbox[0])).status_code == 200
    offen = portal_login.issue_code(ohne)
    assert post(client, "/api/auth/password", {"new_password": "Neues-Passwort-77"}).status_code == 200
    assert einloesen(Client(), "kai@acme.test", offen).status_code == 401
    # Mit Passwort gibt es den Passwortschritt.
    assert start(Client(), "kai@acme.test").json() == {"step": "password"}


def test_code_nicht_im_protokoll(ohne, caplog):
    caplog.set_level("DEBUG")
    start(Client(), "kai@acme.test")
    assert code_aus(mail.outbox[0]) not in caplog.text


def test_config_meldet_portal_adresse(zwei):
    assert Client(HTTP_HOST=HOST_B).get("/api/auth/config").json()["portal"] is True
    assert Client().get("/api/auth/config").json()["portal"] is False


# --- Raten über viele Adressen und gleicher Weg der Antwort (Sicherheits-Review 27.10.2026) -------------


def test_zehn_falsche_codes_am_tag_und_der_code_ist_aus(ohne):
    for i in range(portal_login.ACCOUNT_FAIL_LIMIT):
        portal_login.issue_code(ohne)
        assert einloesen(Client(REMOTE_ADDR=f"10.1.{i}.1"), "kai@acme.test", "000000").status_code == 401
    assert portal_login.code_locked(ohne)
    # Auch ein richtiger, neuer Code hilft nicht mehr - und es geht keiner hinaus.
    code = portal_login.issue_code(ohne)
    assert einloesen(Client(REMOTE_ADDR="10.9.9.9"), "kai@acme.test", code).status_code == 401
    cache.clear()
    mail.outbox.clear()
    assert start(Client(REMOTE_ADDR="10.9.9.8"), "kai@acme.test").json()["step"] == "code"
    assert mail.outbox == []
    # Mit dem Anmeldelink angemeldet: der Code geht wieder.
    from django.contrib.auth.signals import user_logged_in
    from django.test import RequestFactory

    request = RequestFactory().post("/api/auth/link")
    user_logged_in.send(sender=type(ohne), request=request, user=ohne)
    assert not portal_login.code_locked(ohne)
    code = portal_login.issue_code(ohne)
    assert einloesen(Client(REMOTE_ADDR="10.9.9.7"), "kai@acme.test", code).status_code == 200


def test_antwort_nimmt_fuer_alle_denselben_weg(ohne, monkeypatch):
    """Code anlegen und senden laufen immer erst nach der Antwort - auch für Unbekannte ein Auftrag."""
    from core.backend.accounts import password_reset

    auftraege = []
    monkeypatch.setattr(password_reset, "in_background", auftraege.append)
    for adresse in ("kai@acme.test", "niemand@acme.test"):
        assert start(Client(), adresse).json()["step"] == "code"
    assert len(auftraege) == 2
    assert not ApiKey.objects.filter(user=ohne, kind=ApiKey.CODE).exists()  # noch nichts vor der Antwort
    for auftrag in auftraege:
        auftrag()
    assert ApiKey.objects.filter(user=ohne, kind=ApiKey.CODE).count() == 1 and len(mail.outbox) == 1
