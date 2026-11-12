"""Der zweite Faktor (Core 1.3.8): TOTP nach RFC 6238, Einrichten, Anmelden, Pflicht je Unternehmen, Bremsen."""

import json
import re
import time

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import Client

from core.backend.accounts import portal_login, two_factor
from core.backend.accounts.reauth import SESSION_KEY
from core.backend.database.companies import first_company
from core.backend.platform.models import Company, TwoFactor
from core.backend.platform.portal import create_portal_user, issue_login_link
from core.backend.platform.sealed import SealError, seal, unseal

PASSWORD = "Portal-Passwort-2026"
BACKEND = "django.contrib.auth.backends.ModelBackend"


@pytest.fixture(autouse=True)
def welt(db, settings, monkeypatch):
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    settings.MAIL_CONFIGURED = True
    cache.clear()
    from core.backend.accounts import password_reset

    monkeypatch.setattr(password_reset, "in_background", lambda job: job())


@pytest.fixture
def kunde(db):
    return create_portal_user(username="lea@acme.test", email="lea@acme.test", password=PASSWORD,
                              module="kundenportal", subject="o1")


@pytest.fixture
def ohne(db):
    return create_portal_user(username="kai@acme.test", email="kai@acme.test", password=None,
                              module="kundenportal", subject="o1")


def post(client, url, body=None):
    return client.post(url, data=json.dumps(body or {}), content_type="application/json")


def delete(client, url, body=None):
    return client.delete(url, data=json.dumps(body or {}), content_type="application/json")


def einrichten(user) -> str:
    """Den zweiten Faktor direkt einrichten - das Geheimnis zurück."""
    secret = two_factor.begin_setup(user, "Probe")["secret"]
    assert two_factor.confirm_setup(user, two_factor.totp(secret)) is not None
    # Den Schritt verbrauchen wir nicht doppelt - im Test den letzten zurücksetzen.
    TwoFactor.objects.filter(user=user).update(last_step=0)
    return secret


def anmelden(client, email=PASSWORD and "lea@acme.test", password=PASSWORD):
    return post(client, "/api/auth/portal/password", {"email": email, "password": password})


# --- TOTP selbst ------------------------------------------------------------------------------


@pytest.mark.parametrize("at, code", [(59, "94287082"), (1111111109, "07081804"), (1234567890, "89005924"),
                                      (2000000000, "69279037")])
def test_testwerte_aus_rfc_6238(at, code):
    """Anhang B von RFC 6238 (SHA-1, acht Ziffern) - das Geheimnis ist `12345678901234567890`."""
    key = b"12345678901234567890"
    assert two_factor.hotp(key, at // 30, digits=8) == code


def test_schritt_davor_und_danach_und_nie_zweimal():
    secret = two_factor.new_secret()
    jetzt = 1_800_000_000
    assert two_factor.matching_step(secret, two_factor.totp(secret, jetzt - 30), at=jetzt) == jetzt // 30 - 1
    assert two_factor.matching_step(secret, two_factor.totp(secret, jetzt + 30), at=jetzt) == jetzt // 30 + 1
    assert two_factor.matching_step(secret, two_factor.totp(secret, jetzt - 90), at=jetzt) is None
    step = two_factor.matching_step(secret, two_factor.totp(secret, jetzt), at=jetzt)
    assert two_factor.matching_step(secret, two_factor.totp(secret, jetzt), after=step, at=jetzt) is None
    assert two_factor.matching_step(secret, "12345", at=jetzt) is None


def test_qr_adresse():
    uri = two_factor.otpauth_uri("ABC", "lea@acme.test", "Bäckerei & Co")
    assert uri.startswith("otpauth://totp/B%C3%A4ckerei%20%26%20Co:lea@acme.test?secret=ABC&issuer=B%C3%A4ckerei%20%26%20Co")


def test_geheimnis_steht_verschluesselt(kunde, settings):
    secret = two_factor.begin_setup(kunde, "Probe")["secret"]
    stored = TwoFactor.objects.get(user=kunde).secret
    assert secret not in stored and stored.startswith("v1.")
    assert unseal(stored, two_factor.PURPOSE) == secret
    with pytest.raises(SealError):
        unseal(stored, "anderer.zweck")
    # Neuer Schlüssel: der alte gilt weiter, solange er unter den Fallbacks steht.
    alt = settings.SECRET_KEY
    settings.SECRET_KEY, settings.SECRET_KEY_FALLBACKS = "neu-" + alt, [alt]
    assert unseal(stored, two_factor.PURPOSE) == secret
    settings.SECRET_KEY_FALLBACKS = []
    with pytest.raises(SealError):
        unseal(stored, two_factor.PURPOSE)
    assert unseal(seal("x", "p"), "p") == "x"


# --- Einrichten über die API ------------------------------------------------------------------


def test_einrichten_bestaetigen_und_codes(client, kunde):
    client.force_login(kunde, backend=BACKEND)
    session = client.session
    session[SESSION_KEY] = time.time()
    session.save()
    answer = post(client, "/api/auth/2fa/setup")
    assert answer.status_code == 200, answer.content
    secret = answer.json()["secret"]
    assert answer.json()["uri"].startswith("otpauth://totp/")
    # Noch nicht gültig: ein falscher Code bestätigt nichts.
    assert post(client, "/api/auth/2fa/confirm", {"code": "000000" if two_factor.totp(secret) != "000000" else "111111"}).status_code == 400
    assert not two_factor.enabled(kunde)
    done = post(client, "/api/auth/2fa/confirm", {"code": two_factor.totp(secret)})
    assert done.status_code == 200
    codes = done.json()["recovery_codes"]
    assert len(codes) == 10 and all(re.fullmatch(r"[a-z2-9]{4}(-[a-z2-9]{4}){3}", c) for c in codes)
    row = TwoFactor.objects.get(user=kunde)
    assert all(c not in json.dumps(row.recovery) for c in codes)
    # Die Sitzung, in der man ihn eingerichtet hat, bleibt.
    assert client.get("/api/auth/me").json()["two_factor"]["enabled"] is True
    # Ein zweites Mal einrichten geht nicht - erst abschalten.
    assert post(client, "/api/auth/2fa/setup").status_code == 400


def test_einrichten_nur_frisch_angemeldet(client, kunde):
    client.force_login(kunde, backend=BACKEND)
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    answer = post(client, "/api/auth/2fa/setup")
    assert answer.status_code == 403 and answer.json()["code"] == "reauth_required"


def test_ohne_anmeldung_nichts_ausser_verify(client):
    assert client.get("/api/auth/2fa").status_code == 401
    assert post(client, "/api/auth/2fa/setup").status_code == 401
    assert post(client, "/api/auth/2fa/verify", {"code": "123456"}).status_code == 410


def test_konto_aus_dem_anmeldedienst_richtet_keinen_ein(client):
    user = get_user_model().objects.create_user("sso")
    user.set_unusable_password()
    user.save()
    client.force_login(user, backend=BACKEND)
    session = client.session
    session[SESSION_KEY] = time.time()
    session.save()
    assert post(client, "/api/auth/2fa/setup").status_code == 400


# --- Anmelden ---------------------------------------------------------------------------------


def test_passwort_allein_meldet_nicht_mehr_an(kunde):
    secret = einrichten(kunde)
    client = Client()
    first = anmelden(client)
    assert first.status_code == 200 and first.json() == {"two_factor": True}
    assert client.get("/api/auth/me").status_code == 401
    assert post(client, "/api/auth/2fa/verify", {"code": "abcdef"}).status_code == 401
    done = post(client, "/api/auth/2fa/verify", {"code": two_factor.totp(secret)})
    assert done.status_code == 200 and done.json()["username"] == "lea@acme.test"
    assert client.get("/api/auth/me").status_code == 200


def test_derselbe_code_gilt_nur_einmal(kunde):
    secret = einrichten(kunde)
    code = two_factor.totp(secret)
    a, b = Client(), Client()
    anmelden(a), anmelden(b)
    assert post(a, "/api/auth/2fa/verify", {"code": code}).status_code == 200
    assert post(b, "/api/auth/2fa/verify", {"code": code}).status_code == 401


def test_wiederherstellungscode_einmal(kunde, client):
    secret = two_factor.begin_setup(kunde, "Probe")["secret"]
    codes = two_factor.confirm_setup(kunde, two_factor.totp(secret))
    anmelden(client)
    assert post(client, "/api/auth/2fa/verify", {"code": codes[0].upper()}).status_code == 200
    other = Client()
    anmelden(other)
    assert post(other, "/api/auth/2fa/verify", {"code": codes[0]}).status_code == 401
    assert two_factor.status(kunde)["recovery_left"] == 9


def _zwei_zugleich(monkeypatch, user):
    """Die zweite Pruefung liest denselben Stand wie die erste - wie zwei Anfragen zugleich ohne Sperre (SQLite)."""
    stale = TwoFactor.objects.get(user=user)

    class Gleichzeitig:
        def filter(self, **kwargs):
            return self

        def first(self):
            import copy

            return copy.deepcopy(stale)

    monkeypatch.setattr(type(TwoFactor.objects), "select_for_update", lambda self: Gleichzeitig())


def test_derselbe_code_zugleich_nur_einmal(kunde, monkeypatch):
    secret = einrichten(kunde)
    code = two_factor.totp(secret)
    _zwei_zugleich(monkeypatch, kunde)
    assert two_factor.check(kunde, code) == "totp"
    assert two_factor.check(kunde, code) is None


def test_wiederherstellungscode_zugleich_nur_einmal(kunde, monkeypatch):
    secret = two_factor.begin_setup(kunde, "Probe")["secret"]
    codes = two_factor.confirm_setup(kunde, two_factor.totp(secret))
    _zwei_zugleich(monkeypatch, kunde)
    assert two_factor.check(kunde, codes[0]) == "recovery"
    assert two_factor.check(kunde, codes[0]) is None
    monkeypatch.undo()
    assert two_factor.status(kunde)["recovery_left"] == 9


def test_code_per_mail_ersetzt_den_zweiten_faktor_nicht(ohne):
    """Der Code per Mail beweist nur das Postfach - danach kommt noch der Code aus der App."""
    secret = einrichten(ohne)
    client = Client()
    post(client, "/api/auth/portal/start", {"email": "kai@acme.test"})
    code = re.search(r"^(\d{6})$", mail.outbox[-1].body, re.MULTILINE).group(1)
    answer = post(client, "/api/auth/portal/code", {"email": "kai@acme.test", "code": code})
    assert answer.json() == {"two_factor": True}
    assert client.get("/api/auth/me").status_code == 401
    assert post(client, "/api/auth/2fa/verify", {"code": two_factor.totp(secret)}).status_code == 200


def test_anmeldelink_ersetzt_den_zweiten_faktor_nicht(ohne):
    einrichten(ohne)
    client = Client()
    answer = post(client, "/api/auth/link", {"secret": issue_login_link(ohne)})
    assert answer.status_code == 200 and answer.json() == {"two_factor": True}
    assert client.get("/api/auth/me").status_code == 401


def test_team_konto_mit_passwort(client):
    anna = get_user_model().objects.create_user("anna", password="Richtig-2026-x")
    secret = einrichten(anna)
    assert post(client, "/api/auth/login", {"username": "anna", "password": "Richtig-2026-x"}).json() == {"two_factor": True}
    assert post(client, "/api/auth/2fa/verify", {"code": two_factor.totp(secret)}).status_code == 200


def test_offene_anmeldung_laeuft_ab_und_fuenf_versuche(kunde, monkeypatch):
    secret = einrichten(kunde)
    client = Client()
    anmelden(client)
    for index in range(two_factor.PENDING_ATTEMPTS):
        # Je Versuch eine andere Adresse - so zählt nur die offene Anmeldung.
        assert post(client, "/api/auth/2fa/verify", {"code": "000000"}).status_code in (401, 410, 429)
    # Danach ist die offene Anmeldung weg: auch der richtige Code hilft nicht mehr.
    assert post(client, "/api/auth/2fa/verify", {"code": two_factor.totp(secret)}).status_code in (410, 429)
    other = Client()
    anmelden(other)
    real = time.time
    monkeypatch.setattr(two_factor.time, "time", lambda: real() + two_factor.PENDING_SECONDS + 1)
    assert post(other, "/api/auth/2fa/verify", {"code": two_factor.totp(secret, real())}).status_code == 410


def test_bremse_je_konto_ueber_alle_adressen(kunde):
    secret = einrichten(kunde)
    for index in range(two_factor.ACCOUNT_FAIL_LIMIT):
        client = Client(REMOTE_ADDR=f"10.1.0.{index + 1}")
        anmelden(client)
        post(client, "/api/auth/2fa/verify", {"code": "000000" if two_factor.totp(secret) != "000000" else "111111"})
    client = Client(REMOTE_ADDR="10.2.0.1")
    anmelden(client)
    assert post(client, "/api/auth/2fa/verify", {"code": two_factor.totp(secret)}).status_code == 429


def test_alte_sitzungen_enden_mit_dem_einrichten(kunde):
    """Wer sich vorher angemeldet hat, hat den zweiten Faktor nie bestanden - die Sitzung gilt nicht mehr."""
    old = Client()
    old.force_login(kunde, backend=BACKEND)
    assert old.get("/api/auth/me").status_code == 200
    einrichten(kunde)
    assert old.get("/api/auth/me").status_code == 401


def test_admin_anmeldung_umgeht_ihn_nicht(kunde):
    """`force_login` steht für jeden Weg an `finish_login` vorbei (etwa `/admin`) - die Tür meldet ab."""
    einrichten(kunde)
    client = Client()
    client.force_login(kunde, backend=BACKEND)
    assert client.get("/api/auth/me").status_code == 401


# --- Pflicht je Unternehmen -------------------------------------------------------------------


def test_pflicht_erlaubt_nur_die_einrichtung(kunde, client):
    Company.objects.filter(pk=first_company().pk).update(portal_two_factor=True)
    answer = anmelden(client)
    assert answer.status_code == 200 and answer.json()["two_factor"]["setup_required"] is True
    blocked = client.get("/api/modules/enabled")
    assert blocked.status_code == 200  # lesen, was die Seite zum Aufbau braucht
    refused = post(client, "/api/auth/avatar")
    assert refused.status_code == 403 and refused.json()["code"] == "two_factor_setup"
    secret = post(client, "/api/auth/2fa/setup").json()["secret"]
    assert post(client, "/api/auth/2fa/confirm", {"code": two_factor.totp(secret)}).status_code == 200
    assert client.get("/api/auth/me").json()["two_factor"]["setup_required"] is False
    # Abschalten geht gegen die Pflicht nicht.
    TwoFactor.objects.filter(user=kunde).update(last_step=0)
    assert delete(client, "/api/auth/2fa", {"code": two_factor.totp(secret)}).status_code == 400


def test_pflicht_gilt_nur_fuer_das_eigene_unternehmen(kunde):
    other = Company.objects.create(name="B", short="BB")
    Company.objects.filter(pk=other.pk).update(portal_two_factor=True)
    assert not two_factor.required(kunde)


def test_pflicht_aendern_nur_frisch_angemeldet(client):
    chef = get_user_model().objects.create_user("chef", password="Richtig-2026-x", is_staff=True, is_superuser=True)
    client.force_login(chef, backend=BACKEND)
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    company = first_company()
    answer = client.patch(f"/api/companies/admin/{company.pk}", data=json.dumps({"portal_two_factor": True}),
                          content_type="application/json")
    assert answer.status_code == 403 and answer.json()["code"] == "reauth_required"
    session = client.session
    session[SESSION_KEY] = time.time()
    session.save()
    answer = client.patch(f"/api/companies/admin/{company.pk}", data=json.dumps({"portal_two_factor": True}),
                          content_type="application/json")
    assert answer.status_code == 200 and answer.json()["portal_two_factor"] is True


# --- Abschalten, erneuern, zurücksetzen -------------------------------------------------------


def _frisch(client, user):
    client.force_login(user, backend=BACKEND)
    session = client.session
    session[SESSION_KEY] = time.time()
    session[two_factor.VERIFIED] = user.pk
    session.save()


def test_abschalten_nur_mit_code_und_frisch(kunde, client):
    secret = einrichten(kunde)
    _frisch(client, kunde)
    assert delete(client, "/api/auth/2fa", {"code": "000000" if two_factor.totp(secret) != "000000" else "111111"}).status_code == 400
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    assert delete(client, "/api/auth/2fa", {"code": two_factor.totp(secret)}).status_code == 403
    _frisch(client, kunde)
    assert delete(client, "/api/auth/2fa", {"code": two_factor.totp(secret)}).status_code == 200
    assert not two_factor.enabled(kunde)


def test_neue_wiederherstellungscodes(kunde, client):
    secret = two_factor.begin_setup(kunde, "Probe")["secret"]
    old = two_factor.confirm_setup(kunde, two_factor.totp(secret))
    TwoFactor.objects.filter(user=kunde).update(last_step=0)
    _frisch(client, kunde)
    answer = post(client, "/api/auth/2fa/recovery", {"code": two_factor.totp(secret)})
    assert answer.status_code == 200 and set(answer.json()["recovery_codes"]).isdisjoint(old)
    assert two_factor.check(kunde, old[1]) is None


def test_zuruecksetzen_durch_das_team_beendet_sitzungen(kunde):
    from core.backend.accounts.two_factor_api import reset_by_team

    einrichten(kunde)
    client = Client()
    _frisch(client, kunde)
    assert client.get("/api/auth/me").status_code == 200
    assert reset_by_team(kunde, actor=None) is True
    assert not two_factor.enabled(kunde)
    assert client.get("/api/auth/me").status_code == 401


def test_demo_konto_richtet_keinen_ein(kunde, client, settings):
    from core.backend.platform.models import DemoAccount

    settings.DEMO = True
    DemoAccount.objects.create(user=kunde)
    Company.objects.filter(pk=first_company().pk).update(portal_two_factor=True)
    client.force_login(kunde, backend=BACKEND)
    assert not two_factor.required(kunde)
    assert post(client, "/api/auth/2fa/setup").status_code == 403


def _zugaenge(user):
    from core.backend.platform.access import digest, new_secret
    from core.backend.platform.models import ApiKey

    return [ApiKey.objects.create(user=user, name=kind, kind=kind, prefix="p", key_hash=digest(new_secret()))
            for kind in (ApiKey.KEY, ApiKey.OAUTH, ApiKey.LINK)]


def test_einrichten_bietet_an_schluessel_zu_widerrufen(client, kunde):
    schluessel, token, link = _zugaenge(kunde)
    secret = two_factor.begin_setup(kunde, "Probe")["secret"]
    _frisch(client, kunde)
    session = client.session
    session.pop(two_factor.VERIFIED)
    session.save()
    done = post(client, "/api/auth/2fa/confirm", {"code": two_factor.totp(secret)})
    assert done.status_code == 200 and done.json()["program_access"] == 2
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    assert post(client, "/api/auth/2fa/revoke-access").status_code == 403
    _frisch(client, kunde)
    assert post(client, "/api/auth/2fa/revoke-access").json() == {"revoked": 2}
    for row in (schluessel, token, link):
        row.refresh_from_db()
    assert schluessel.revoked_at and token.revoked_at and link.revoked_at is None


def test_zuruecksetzen_durch_das_team_widerruft_schluessel(kunde):
    from core.backend.accounts.two_factor_api import reset_by_team

    einrichten(kunde)
    schluessel, token, _ = _zugaenge(kunde)
    assert reset_by_team(kunde, actor=None) is True
    schluessel.refresh_from_db(), token.refresh_from_db()
    assert schluessel.revoked_at and token.revoked_at


def test_frisch_anmelden_braucht_auch_den_zweiten_faktor(client):
    """Wer eine Sitzung uebernommen hat und das Passwort kennt, kommt ohne den Code nicht an Heikles."""
    anna = get_user_model().objects.create_user("anna", password="Richtig-2026-x")
    secret = einrichten(anna)
    assert post(client, "/api/auth/login", {"username": "anna", "password": "Richtig-2026-x"}).json() == {"two_factor": True}
    assert post(client, "/api/auth/2fa/verify", {"code": two_factor.totp(secret)}).status_code == 200
    TwoFactor.objects.filter(user=anna).update(last_step=0)

    ohne_code = post(client, "/api/auth/reauth", {"password": "Richtig-2026-x"})
    assert ohne_code.status_code == 403 and ohne_code.json().get("code") == "two_factor_required"
    falsch = post(client, "/api/auth/reauth", {"password": "Richtig-2026-x", "code": "000000" if two_factor.totp(secret) != "000000" else "111111"})
    assert falsch.status_code == 403
    richtig = post(client, "/api/auth/reauth", {"password": "Richtig-2026-x", "code": two_factor.totp(secret)})
    assert richtig.status_code == 200, richtig.content
