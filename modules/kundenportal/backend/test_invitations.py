"""
Einladungslinks (Kunden-Portal 0.5, Stufe 2): das Team erstellt im CRM einen Link, der Kunde legt
sich damit selbst einen Zugang an. Jede Sicherheitsprüfung hat hier einen Test, der ohne sie scheitert:
Hash statt Klartext, einmal gültig, Ablauf, Widerruf, neutrale Meldung, Bremse, CSRF, erster Zugang
Admin und der zweite nicht, Kontakt nur derselben Organisation, Erstellen nur frisch angemeldet, nur
Admins des Teams, nie mit Schlüssel und nie als Portal-Konto - dazu die Spalte „Portal“ im CRM.
"""

import json
from datetime import timedelta

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import Client
from django.utils import timezone

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.platform.access import digest, new_secret
from core.backend.platform.models import ApiKey, PortalAccount
from core.backend.platform.portal import create_portal_user

from . import state
from .access import access_of, rights_of
from .models import Invitation

PASSWORD = "ein-langes-Passwort-17"
NEW_PASSWORD = "Sommer-im-Garten-2026"
NEUTRAL = "Dieser Einladungslink gilt nicht (mehr). Bitte fragen Sie nach einem neuen."


def call(client, method, url, body=None, **extra):
    return getattr(client, method)(url, data=json.dumps(body or {}), content_type="application/json", **extra)


@pytest.fixture
def welt(db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    settings.MAIL_CONFIGURED = True
    cache.clear()
    User = get_user_model()
    team = User.objects.create_user("team", password=PASSWORD, is_staff=True, first_name="Tina")
    kollege = User.objects.create_user("kollege", password=PASSWORD)  # Team, aber kein Admin
    Organization = apps.get_model("crm", "Organization")
    Contact = apps.get_model("crm", "Contact")
    acme = Organization.objects.create(user=team, name="Acme GmbH", email="info@acme.example")
    fremd = Organization.objects.create(user=team, name="Fremd AG")
    paula = Contact.objects.create(user=team, organization=acme, first_name="Paula", last_name="Peters",
                                   email="paula@acme.example")
    acme.contact = paula
    acme.save()
    # Ein Kontakt mit derselben Adresse in einer fremden Organisation - er darf nie verknüpft werden.
    Contact.objects.create(user=team, organization=fremd, first_name="Doppel", email="neu@acme.example")
    return {"team": team, "kollege": kollege, "acme": acme, "fremd": fremd, "paula": paula}


def login(username) -> Client:
    client = Client()
    response = call(client, "post", "/api/auth/login", {"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.content
    return client


def stale(client) -> None:
    session = client.session
    session[SESSION_KEY] = 0
    session.save()


def invite(welt, **body) -> tuple[dict, str]:
    """Eine Einladung über den Endpunkt des Teams - das Geheimnis aus dem Link."""
    response = call(login("team"), "post", "/api/kundenportal/invitations",
                    {"organization_id": str(welt["acme"].id), **body})
    assert response.status_code == 200, response.content
    data = response.json()
    return data, data["link"].split("#", 1)[1]


def register(secret, client=None, **fields):
    body = {"secret": secret, "email": "neu@acme.example", "first_name": "Nina", "last_name": "Neu",
            "password": NEW_PASSWORD, "password2": NEW_PASSWORD, **fields}
    client = client or Client()
    return client, call(client, "post", "/api/kundenportal/register", body)


# --- Erstellen (Team) -----------------------------------------------------------------


def test_in_der_datenbank_steht_nur_der_hash(welt):
    data, secret = invite(welt)
    invitation = Invitation.objects.get()
    assert data["link"].startswith("http") and "/kundenportal/registrieren#" in data["link"]
    assert invitation.key_hash == digest(secret) and secret not in invitation.key_hash
    assert secret not in json.dumps(list(Invitation.objects.values()), default=str)
    assert "?" not in data["link"]  # nie in der Query - kein Protokoll, kein Referer


def test_vierzehn_tage_gueltig(welt):
    invite(welt)
    invitation = Invitation.objects.get()
    assert timedelta(days=13, hours=23) < invitation.expires_at - timezone.now() <= timedelta(days=14)


def test_erstellen_nur_frisch_angemeldet(welt):
    client = login("team")
    stale(client)
    response = call(client, "post", "/api/kundenportal/invitations", {"organization_id": str(welt["acme"].id)})
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    assert not Invitation.objects.exists()


def test_erstellen_nur_admins_des_teams(welt):
    response = call(login("kollege"), "post", "/api/kundenportal/invitations", {"organization_id": str(welt["acme"].id)})
    assert response.status_code == 403
    assert not Invitation.objects.exists()


def test_erstellen_nie_mit_schluessel(welt):
    secret = new_secret()
    ApiKey.objects.create(user=welt["team"], name="Probe", scope=ApiKey.WRITE, kind=ApiKey.KEY, prefix=secret[:10],
                          key_hash=digest(secret))
    response = call(Client(), "post", "/api/kundenportal/invitations", {"organization_id": str(welt["acme"].id)},
                    HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code in (401, 403)
    assert not Invitation.objects.exists()


def test_portal_konto_erstellt_keine_einladung(welt):
    create_portal_user(username="chefin", email="chefin@acme.example", password=PASSWORD, module="kundenportal",
                       subject=str(welt["acme"].id))
    client = login("chefin")
    response = call(client, "post", "/api/kundenportal/invitations", {"organization_id": str(welt["acme"].id)})
    assert response.status_code == 403
    assert client.get(f"/api/kundenportal/accounts?organization_id={welt['acme'].id}").status_code == 403
    assert not Invitation.objects.exists()


def test_vorschlag_ist_der_ansprechpartner_sonst_die_mail_der_organisation(welt):
    data = login("team").get(f"/api/kundenportal/accounts?organization_id={welt['acme'].id}").json()
    assert data["invitee"] == {"email": "paula@acme.example", "first_name": "Paula", "last_name": "Peters",
                               "contact_id": str(welt["paula"].id)}
    welt["paula"].email = ""
    welt["paula"].save()
    data = login("team").get(f"/api/kundenportal/accounts?organization_id={welt['acme'].id}").json()
    assert data["invitee"]["email"] == "info@acme.example"


def test_per_mail_an_die_adresse(welt):
    data, secret = invite(welt, email="paula@acme.example", first_name="Paula", send=True)
    assert data["sent"] is True
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["paula@acme.example"]
    assert secret in mail.outbox[0].body and "Acme GmbH" in mail.outbox[0].body


def test_offene_einladungen_und_widerruf(welt):
    data, secret = invite(welt, email="paula@acme.example")
    client = login("team")
    listed = client.get(f"/api/kundenportal/accounts?organization_id={welt['acme'].id}").json()["invitations"]
    assert [i["id"] for i in listed] == [data["invitation"]["id"]] and listed[0]["created_by"] == "Tina"
    assert client.delete(f"/api/kundenportal/invitations/{data['invitation']['id']}").status_code == 200
    assert client.get(f"/api/kundenportal/accounts?organization_id={welt['acme'].id}").json()["invitations"] == []
    _, response = register(secret)
    assert response.status_code == 400 and response.json()["detail"] == NEUTRAL
    assert not PortalAccount.objects.exists()


def test_widerrufen_nur_admins_des_teams(welt):
    data, _ = invite(welt)
    assert login("kollege").delete(f"/api/kundenportal/invitations/{data['invitation']['id']}").status_code == 403
    assert Invitation.objects.get().revoked_at is None


# --- Prüfen und Einlösen (ohne Anmeldung) ------------------------------------------------


def test_pruefen_zeigt_die_organisation_nur_bei_gueltigem_link(welt):
    _, secret = invite(welt, email="paula@acme.example", first_name="Paula")
    response = call(Client(), "post", "/api/kundenportal/register/check", {"secret": secret})
    assert response.status_code == 200
    assert response.json() == {"organization": "Acme GmbH", "email": "paula@acme.example", "first_name": "Paula",
                               "last_name": "", "company": None}
    response = call(Client(), "post", "/api/kundenportal/register/check", {"secret": secret + "x"})
    assert response.status_code == 400 and response.json() == {"detail": NEUTRAL}


def test_erster_wird_admin_und_ist_angemeldet(welt):
    _, secret = invite(welt, email="neu@acme.example")
    client, response = register(secret)
    assert response.status_code == 200, response.content
    user = get_user_model().objects.get(email="neu@acme.example")
    assert user.portal_account.subject == str(welt["acme"].id)
    assert not user.is_staff and not user.is_superuser
    assert user.check_password(NEW_PASSWORD)
    assert rights_of(user.portal_account).admin
    me = client.get("/api/auth/me").json()
    assert me["portal"] == {"module": "kundenportal"} and me["password_set"] is True
    assert Invitation.objects.get().used_by == user


def test_zweiter_wird_nicht_admin(welt):
    _, first = invite(welt)
    _, second = invite(welt)
    assert register(first)[1].status_code == 200
    _, response = register(second, email="zweit@acme.example")
    assert response.status_code == 200, response.content
    rights = rights_of(get_user_model().objects.get(email="zweit@acme.example").portal_account)
    assert not rights.admin and rights.all_projects and rights.invoices == "none" and not rights.read_only
    assert not rights.manage_accounts


def test_vorgegebene_rechte_der_einladung(welt):
    invite(welt)  # der Erste wird ohnehin Admin
    first = Invitation.objects.get()
    _, secret = invite(welt, read_only=True, invoices="all")
    Invitation.objects.filter(pk=first.pk).update(used_at=timezone.now())
    chefin = create_portal_user(username="chefin", email="chefin@acme.example", password=PASSWORD,
                                module="kundenportal", subject=str(welt["acme"].id))
    assert access_of(chefin.portal_account).admin
    assert register(secret)[1].status_code == 200
    rights = rights_of(get_user_model().objects.get(email="neu@acme.example").portal_account)
    assert not rights.admin and rights.read_only and rights.invoices == "all"


def test_einmal_gueltig(welt):
    _, secret = invite(welt)
    assert register(secret)[1].status_code == 200
    _, response = register(secret, email="nochmal@acme.example")
    assert response.status_code == 400 and response.json() == {"detail": NEUTRAL}
    assert PortalAccount.objects.count() == 1


def test_abgelaufen(welt):
    _, secret = invite(welt)
    Invitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    _, response = register(secret)
    assert response.status_code == 400 and response.json() == {"detail": NEUTRAL}
    assert call(Client(), "post", "/api/kundenportal/register/check", {"secret": secret}).json() == {"detail": NEUTRAL}
    assert not PortalAccount.objects.exists()


def test_organisation_geloescht_gilt_nicht(welt):
    _, secret = invite(welt)
    welt["acme"].delete()
    _, response = register(secret)
    assert response.status_code == 400 and response.json() == {"detail": NEUTRAL}


def test_dieselbe_meldung_fuer_jeden_ungueltigen_link(welt):
    _, used = invite(welt)
    register(used)
    _, revoked = invite(welt)
    Invitation.objects.filter(key_hash=digest(revoked)).update(revoked_at=timezone.now())
    _, expired = invite(welt)
    Invitation.objects.filter(key_hash=digest(expired)).update(expires_at=timezone.now())
    answers = {json.dumps(call(Client(REMOTE_ADDR=f"10.0.0.{n}"), "post", "/api/kundenportal/register/check",
                               {"secret": secret}).json())
               for n, secret in enumerate([used, revoked, expired, new_secret(), "", "x" * 300])}
    assert answers == {json.dumps({"detail": NEUTRAL})}


def test_bremse_gegen_raten(welt):
    _, secret = invite(welt)
    client = Client()
    for _ in range(5):
        assert call(client, "post", "/api/kundenportal/register/check", {"secret": new_secret()}).status_code == 400
    # Jetzt ist die Adresse gesperrt - auch für einen gültigen Link, auch beim Einlösen.
    assert call(client, "post", "/api/kundenportal/register/check", {"secret": secret}).status_code == 429
    assert register(secret, client=client)[1].status_code == 429
    assert not PortalAccount.objects.exists()


def test_csrf_beim_einloesen(welt):
    _, secret = invite(welt)
    client = Client(enforce_csrf_checks=True)
    _, response = register(secret, client=client)
    assert response.status_code == 403 and not PortalAccount.objects.exists()
    assert call(client, "post", "/api/kundenportal/register/check", {"secret": secret}).status_code == 403
    client.get("/api/auth/config")
    _, response = register(secret, client=client, **{})
    assert response.status_code == 403  # Keks allein reicht nicht - das Zeichen muss im Kopf stehen
    response = call(client, "post", "/api/kundenportal/register",
                    {"secret": secret, "email": "neu@acme.example", "first_name": "Nina", "password": NEW_PASSWORD,
                     "password2": NEW_PASSWORD}, HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value)
    assert response.status_code == 200, response.content


def test_passwortregeln_von_django_und_link_bleibt(welt):
    _, secret = invite(welt)
    _, response = register(secret, password="123", password2="123")
    assert response.status_code == 400
    _, response = register(secret, password2="anders-als-oben-2026")
    assert response.status_code == 400
    assert not PortalAccount.objects.exists()
    assert Invitation.objects.get().used_at is None  # ein Fehler im Formular verbraucht den Link nicht
    assert register(secret)[1].status_code == 200


def test_benutzername_still_aus_der_adresse(welt):
    get_user_model().objects.create_user("neu@acme.example", password=PASSWORD)  # ein Teamkonto mit diesem Namen
    _, secret = invite(welt)
    _, response = register(secret)
    assert response.status_code == 200
    assert "neu@acme.example" not in response.content.decode()
    assert PortalAccount.objects.get().user.username == "neu@acme.example-2"


def test_kontakt_nur_derselben_organisation(welt):
    Contact = apps.get_model("crm", "Contact")
    _, secret = invite(welt)
    assert register(secret)[1].status_code == 200
    contact_id = access_of(PortalAccount.objects.get()).contact_id
    contact = Contact.objects.get(pk=contact_id)
    assert contact.organization_id == welt["acme"].id  # nicht der fremde mit derselben Adresse
    _, second = invite(welt, email="paula@acme.example")
    assert register(second, email="paula@acme.example")[1].status_code == 200
    paula = PortalAccount.objects.get(user__email="paula@acme.example")
    assert access_of(paula).contact_id == str(welt["paula"].id)  # der vorhandene Kontakt


def test_einladung_mit_adresse_gilt_nur_fuer_diese(welt):
    _, secret = invite(welt, email="paula@acme.example")
    _, response = register(secret, email="mallory@boese.example")
    assert response.status_code == 400 and not PortalAccount.objects.exists()
    assert Invitation.objects.get().used_at is None
    _, response = register(secret, email=" PAULA@acme.example ")
    assert response.status_code == 200, response.content
    assert PortalAccount.objects.get().user.email == "paula@acme.example"


def test_ohne_adresse_weder_admin_noch_vorhandener_kontakt(welt):
    """Eine selbst gewaehlte, unbestaetigte Adresse macht nicht zum Admin und uebernimmt keinen Kontakt."""
    _, secret = invite(welt)
    assert register(secret, email="paula@acme.example")[1].status_code == 200
    account = PortalAccount.objects.get(user__email="paula@acme.example")
    assert not rights_of(account).admin
    assert access_of(account).contact_id != str(welt["paula"].id)


def test_angemeldetes_portal_konto_kann_einloesen_und_wechselt(welt):
    create_portal_user(username="otto", email="otto@fremd.example", password=PASSWORD, module="kundenportal",
                       subject=str(welt["fremd"].id))
    client = login("otto")
    _, secret = invite(welt)
    assert call(client, "post", "/api/kundenportal/register/check", {"secret": secret}).status_code == 200
    _, response = register(secret, client=client)
    assert response.status_code == 200
    assert client.get("/api/auth/me").json()["username"] == "neu@acme.example"


# --- Spalte „Portal“ im CRM ----------------------------------------------------------------


def test_stand_an_der_organisation(welt, django_capture_on_commit_callbacks):
    Organization = apps.get_model("crm", "Organization")

    def portal():
        return (Organization.objects.get(pk=welt["acme"].pk).attributes or {}).get("kundenportal.portal")

    with django_capture_on_commit_callbacks(execute=True):
        data, secret = invite(welt)
    assert portal() == "invited"
    with django_capture_on_commit_callbacks(execute=True):
        login("team").delete(f"/api/kundenportal/invitations/{data['invitation']['id']}")
    assert portal() is None
    with django_capture_on_commit_callbacks(execute=True):
        _, secret = invite(welt)
        register(secret)
    assert portal() == "registered"
    # Eine Einladung läuft ab, ohne dass jemand etwas tut - der Zeitplan räumt auf.
    PortalAccount.objects.all().delete()
    Invitation.objects.update(expires_at=timezone.now())
    state.sync_all()
    assert portal() is None


# --- Einladung erneut senden (im Portal) ------------------------------------------------------


def test_portal_admin_sendet_die_einladung_erneut(welt):
    chefin = create_portal_user(username="chefin", email="chefin@acme.example", password=PASSWORD,
                                module="kundenportal", subject=str(welt["acme"].id))
    assert access_of(chefin.portal_account).admin
    ida = create_portal_user(username="ida", email="ida@acme.example", password=None, module="kundenportal",
                             subject=str(welt["acme"].id))
    otto = create_portal_user(username="otto", email="otto@fremd.example", password=None, module="kundenportal",
                              subject=str(welt["fremd"].id))
    client = login("chefin")
    response = call(client, "post", f"/api/portal/accounts/{ida.pk}/invite")
    assert response.status_code == 200, response.content
    assert mail.outbox[-1].to == ["ida@acme.example"]
    assert "link" not in response.json() and "/login/link#" not in response.content.decode()
    # Gleich noch einmal: Pause. Fremde Organisation: gibt es nicht.
    assert call(client, "post", f"/api/portal/accounts/{ida.pk}/invite").status_code == 429
    assert call(client, "post", f"/api/portal/accounts/{otto.pk}/invite").status_code == 404
    stale(client)
    cache.clear()
    assert call(client, "post", f"/api/portal/accounts/{ida.pk}/invite").json()["code"] == "reauth_required"


# --- Namen in Mails, Rennen beim Einloesen -----------------------------------------------------


def test_name_in_der_einladung_ist_reiner_text(welt):
    invite(welt, email="neu@acme.example", first_name="Nina https://evil.example/x " + "y" * 80, send=True)
    greeting = mail.outbox[-1].body.splitlines()[0]
    assert "evil.example" not in greeting and "://" not in greeting and len(greeting) < 60


def test_einloesen_sperrt_die_organisation(welt, monkeypatch):
    """Zwei gleichzeitige Einladungen derselben Organisation werden nicht beide Admin: das Einloesen
    sperrt die Organisation, bevor es nach einem Admin fragt."""
    from . import access as access_module

    _, secret = invite(welt)
    locked = []
    original = access_module.lock_organization
    monkeypatch.setattr(access_module, "lock_organization", lambda org, company: (locked.append(str(org)), original(org, company))[1])
    _, response = register(secret)
    assert response.status_code == 200 and locked == [str(welt["acme"].id)]


def test_einloesen_prueft_die_adresse_wie_die_anmeldung(welt, monkeypatch):
    """`host_allows` gilt auch hier - sagt die Regel nein, bleibt weder Zugang noch Anmeldung."""
    from . import invitations as invitations_module

    _, secret = invite(welt, email="neu@acme.example")
    monkeypatch.setattr(invitations_module, "host_allows", lambda request, user: False)
    client, response = register(secret)
    assert response.status_code == 400 and response.json() == {"detail": NEUTRAL}
    assert not PortalAccount.objects.exists() and Invitation.objects.get().used_at is None
    assert client.get("/api/auth/me").status_code in (401, 403)
