"""Passwort vergessen: Link per Mail, immer dieselbe Antwort, nur einmal gültig."""

import json
import re

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache

from core.backend.accounts.password_reset import send_password_link


@pytest.fixture
def smtp(settings):
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    settings.MAIL_CONFIGURED = True
    cache.clear()


@pytest.fixture(autouse=True)
def sofort(request, monkeypatch):
    """Der Versand laeuft nach der Antwort (`in_background`) - hier gleich, damit die Tests ihn sehen."""
    from core.backend.accounts import password_reset

    if request.node.name != "test_versand_laeuft_nicht_in_der_anfrage":
        monkeypatch.setattr(password_reset, "in_background", lambda job: job(), raising=False)


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", email="anna@example.org", password="altes-Passwort-17")


def post(client, url, body):
    return client.post(url, data=json.dumps(body), content_type="application/json")


def link(message):
    uid, token = re.search(r"uid=([^&\s]+)&token=(\S+)", message.body).groups()
    return uid, token


def test_link_setzt_ein_neues_passwort_genau_einmal(client, smtp, anna):
    assert post(client, "/api/auth/password-reset", {"login": "ANNA@example.org"}).json() == {"ok": True}
    assert mail.outbox[0].to == ["anna@example.org"]
    uid, token = link(mail.outbox[0])
    body = {"uid": uid, "token": token, "new_password": "neues-Passwort-42"}
    assert post(client, "/api/auth/password-reset/confirm", body).status_code == 200
    assert client.login(username="anna", password="neues-Passwort-42")
    # Mit dem neuen Passwort ist das Token verbraucht.
    assert post(client, "/api/auth/password-reset/confirm", {**body, "new_password": "drittes-Passwort-9"}).status_code == 400


def test_unbekannt_sieht_genauso_aus(client, smtp, anna):
    assert post(client, "/api/auth/password-reset", {"login": "niemand"}).json() == {"ok": True}
    assert mail.outbox == []


def test_hoechstens_ein_link_in_kurzer_zeit(client, smtp, anna):
    post(client, "/api/auth/password-reset", {"login": "anna"})
    post(client, "/api/auth/password-reset", {"login": "anna"})
    assert len(mail.outbox) == 1


def test_ohne_smtp_nichts(client, anna, settings):
    settings.MAIL_CONFIGURED = False
    assert client.get("/api/auth/config").json()["password_reset"] is False
    assert post(client, "/api/auth/password-reset", {"login": "anna"}).status_code == 200
    assert mail.outbox == []


def test_konten_ohne_passwort_bekommen_nichts(client, smtp, db):
    user = get_user_model().objects.create_user("oidc", email="o@example.org")
    user.set_unusable_password()
    user.save()
    post(client, "/api/auth/password-reset", {"login": "oidc"})
    assert mail.outbox == []


def test_falsches_token_und_schwaches_passwort(client, smtp, anna):
    assert post(client, "/api/auth/password-reset/confirm", {"uid": "xx", "token": "yy", "new_password": "a"}).status_code == 400
    send_password_link(anna, invitation=True)
    assert "Zugang" in mail.outbox[0].subject
    uid, token = link(mail.outbox[0])
    response = post(client, "/api/auth/password-reset/confirm", {"uid": uid, "token": token, "new_password": "123"})
    assert response.status_code == 400


def test_zuruecksetzen_widerruft_schluessel(client, smtp, anna):
    """Wer sein Passwort zuruecksetzt, hat es vielleicht verloren - Schluessel gelten nicht weiter."""
    from core.backend.platform.access import digest, new_secret
    from core.backend.platform.models import ApiKey

    secret = new_secret()
    ApiKey.objects.create(user=anna, name="Skript", prefix=secret[:10], key_hash=digest(secret))
    post(client, "/api/auth/password-reset", {"login": "anna"})
    uid, token = link(mail.outbox[0])
    assert post(client, "/api/auth/password-reset/confirm",
                {"uid": uid, "token": token, "new_password": "neues-Passwort-42"}).status_code == 200
    assert ApiKey.objects.get().revoked_at is not None
    assert client.get("/api/db/user_settings", HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401


def test_die_mail_spricht_die_sprache_des_empfaengers(smtp, anna):
    """Gewaehlt am Konto gilt sie; sonst die, in der angefordert wurde."""
    from django.utils import translation

    from core.backend.platform.models import UserSettings

    with translation.override("en"):
        assert send_password_link(anna)
    assert mail.outbox[-1].subject.startswith("New password for")

    UserSettings.objects.create(user=anna, language="de")
    with translation.override("en"):
        assert send_password_link(anna)
    assert mail.outbox[-1].subject.startswith("Neues Passwort für")
    assert "Der Link gilt" in mail.outbox[-1].body


BOESER_NAME = "Max https://evil.example/login Jetzt bestätigen www.evil.example evil.example/x " + "x" * 80


def test_namen_in_mails_als_kurzer_reiner_text(smtp, anna):
    """Ein Name ist Text: gekuerzt und ohne Adressen - in jeder Mail, die hier entsteht."""
    from core.backend.accounts.password_reset import mail_name, send_login_link

    clean = mail_name(BOESER_NAME)
    assert len(clean) <= 40 and clean.startswith("Max")
    for bad in ("://", "evil.example", "www.", "/"):
        assert bad not in clean
    assert mail_name("Anna-Lena") == "Anna-Lena" and mail_name("  ") == ""
    anna.first_name = BOESER_NAME[:150]  # so lang, wie das Feld erlaubt (PostgreSQL prueft das)
    anna.save()
    assert send_login_link(anna, "https://app.example/anmelden#geheim")
    assert send_password_link(anna)
    for message in mail.outbox:
        greeting = message.body.splitlines()[0]
        assert "evil.example" not in greeting and "://" not in greeting and len(greeting) < 60


def test_versand_laeuft_nicht_in_der_anfrage(client, smtp, anna, monkeypatch):
    """Die Antwort wartet nicht auf den Mailserver - mit und ohne Konto gleich schnell."""
    import threading

    from django.core.mail import EmailMessage

    frei, gesendet = threading.Event(), threading.Event()

    def langsam(self, *args, **kwargs):
        frei.wait(5)
        gesendet.set()
        return 1

    monkeypatch.setattr(EmailMessage, "send", langsam)
    assert post(client, "/api/auth/password-reset", {"login": "anna"}).json() == {"ok": True}
    assert not gesendet.is_set()  # die Antwort kam, waehrend der Server noch „sendet“
    frei.set()
    assert gesendet.wait(5)


def test_bremse_je_adresse(client, smtp, anna, monkeypatch):
    """Viele Anfragen von einer Adresse werden gebremst - auch fuer verschiedene Namen."""
    from core.backend.accounts import password_reset

    monkeypatch.setattr(password_reset, "IP_LIMIT", 3)
    for n in range(3):
        assert post(client, "/api/auth/password-reset", {"login": f"niemand{n}"}).status_code == 200
    assert post(client, "/api/auth/password-reset", {"login": "anna"}).status_code == 429
    assert mail.outbox == []
