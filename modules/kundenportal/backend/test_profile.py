"""
Das eigene Konto im Portal (Kunden-Portal 0.6): Benachrichtigungen, Aktivität und „überall abmelden“,
E-Mail ändern - nur der Zugang selbst, Heikles frisch angemeldet, gebremst.
"""

import json
import re

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.platform.portal import create_portal_user, has_login_link, issue_login_link

from . import activity
from .models import EmailChange, PortalAccess, PortalLogin

PASSWORD = "ein-langes-Passwort-17"


@pytest.fixture
def welt(db, settings):
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    settings.MAIL_CONFIGURED = True
    User = get_user_model()
    chefin = User.objects.create_user("chefin", email="chefin@team.de", password=PASSWORD, is_staff=True)
    Organization = apps.get_model("crm", "Organization")
    acme = Organization.objects.create(user=chefin, name="Acme")
    kai = create_portal_user(username="kai@acme.de", email="kai@acme.de", password=PASSWORD, module="kundenportal",
                             subject=str(acme.id), first_name="Kai")
    lea = create_portal_user(username="lea", email="lea@acme.de", password=PASSWORD, module="kundenportal",
                             subject=str(acme.id), first_name="Lea")
    from core.backend.platform.portal import portal_account

    from .access import ADMIN, DEFAULT, access_of, save_rights

    save_rights(access_of(portal_account(kai)), ADMIN)
    save_rights(access_of(portal_account(lea)), DEFAULT)
    return {"chefin": chefin, "acme": acme, "kai": kai, "lea": lea}


def post(client, url, body=None):
    return client.post(url, data=json.dumps(body or {}), content_type="application/json")


def put(client, url, body):
    return client.put(url, data=json.dumps(body), content_type="application/json")


def anmelden(username, *, agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) Firefox/131.0", ip="203.0.113.77"):
    client = Client(HTTP_USER_AGENT=agent, REMOTE_ADDR=ip)
    response = post(client, "/api/auth/login", {"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.content
    return client


def alt(client):
    session = client.session
    session[SESSION_KEY] = 0
    session.save()


# --- Benachrichtigungen ---------------------------------------------------------------


def test_benachrichtigungen_lesen_und_schalten(welt):
    kai = anmelden("kai@acme.de")
    data = kai.get("/api/portal/profile").json()
    assert data["notifications"] == {"replies": True, "status": True, "rating": True,
                                     "rating_available": data["notifications"]["rating_available"],
                                     # Mails der Erweiterungen (`register_mail_kind`) - je nach Produkt.
                                     "more": data["notifications"]["more"]}
    assert all(m["on"] is True for m in data["notifications"]["more"])
    assert put(kai, "/api/portal/profile/notifications", {"replies": False}).json()["replies"] is False
    assert put(kai, "/api/portal/profile/notifications", {"status": "nein"}).status_code == 400
    assert PortalAccess.objects.get(account__user=welt["kai"]).notify_replies is False
    # Lea ist davon unberührt.
    assert PortalAccess.objects.filter(account__user=welt["lea"], notify_replies=False).count() == 0


def test_abgeschaltete_antworten_kommen_nicht(welt, django_capture_on_commit_callbacks):
    kai = anmelden("kai@acme.de")
    put(kai, "/api/portal/profile/notifications", {"replies": False})
    Ticket = apps.get_model("tickets", "Ticket")
    ticket = Ticket.objects.create(user=welt["chefin"], title="VPN", organization=welt["acme"])
    team = Client()
    assert team.login(username="chefin", password=PASSWORD)
    with django_capture_on_commit_callbacks(execute=True):
        r = post(team, f"/api/tickets/{ticket.id}/comments", {"body": "Antwort", "public": True})
    assert r.status_code == 200, r.content
    from . import notify
    assert [m.to for m in mail.outbox] == [["lea@acme.de"]]
    mail.outbox.clear()
    put(kai, "/api/portal/profile/notifications", {"status": False})
    put(anmelden("lea"), "/api/portal/profile/notifications", {"status": False})
    with django_capture_on_commit_callbacks(execute=True):
        ticket.status = "done"
        ticket.save()
    assert mail.outbox == []


def test_team_und_kundenansicht_haben_kein_konto_hier(welt):
    team = Client()
    assert team.login(username="chefin", password=PASSWORD)
    assert team.get("/api/portal/profile").status_code == 403
    assert post(team, "/api/portal/profile/email", {"email": "x@y.de"}).status_code == 403


# --- Aktivität ------------------------------------------------------------------------


def test_anmeldungen_ohne_volle_adresse(welt):
    kai = anmelden("kai@acme.de")
    anmelden("kai@acme.de", agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Safari/604.1",
             ip="2001:db8:abcd:12::1")
    logins = kai.get("/api/portal/profile/activity").json()["logins"]
    assert len(logins) == 2
    assert {row["device"] for row in logins} == {"Firefox · macOS", "Safari · iOS"}
    assert {row["origin"] for row in logins} == {"203.0.113.x", "2001:db8:abcd::/48"}
    assert [row["current"] for row in logins].count(True) == 1 and all(row["active"] for row in logins)
    text = json.dumps(logins)
    assert "203.0.113.77" not in text and "2001:db8:abcd:12::1" not in text
    # In der Tabelle steht nie ein Schlüssel einer Sitzung, nur sein Hash.
    keys = {kai.session.session_key}
    assert not PortalLogin.objects.filter(session_hash__in=keys).exists()
    # Lea sieht nur ihre eigenen.
    lea = anmelden("lea")
    assert len(lea.get("/api/portal/profile/activity").json()["logins"]) == 1


def test_ueberall_abmelden_nur_eigene_und_frisch(welt):
    kai = anmelden("kai@acme.de")
    handy = anmelden("kai@acme.de")
    lea = anmelden("lea")
    alt(kai)
    response = post(kai, "/api/portal/profile/activity/others")
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    assert handy.get("/api/portal/me").status_code == 200
    session = kai.session
    import time

    session[SESSION_KEY] = time.time()
    session.save()
    assert post(kai, "/api/portal/profile/activity/others").json()["ended"] == 1
    assert handy.get("/api/portal/me").status_code in (401, 403)
    assert kai.get("/api/portal/me").status_code == 200
    assert lea.get("/api/portal/me").status_code == 200


def test_eine_sitzung_beenden_nur_eigene(welt):
    kai = anmelden("kai@acme.de")
    handy = anmelden("kai@acme.de")
    lea = anmelden("lea")
    lea_login = PortalLogin.objects.get(account__user=welt["lea"])
    assert kai.delete(f"/api/portal/profile/activity/{lea_login.pk}").status_code == 404
    assert lea.get("/api/portal/me").status_code == 200
    own = PortalLogin.objects.get(session_hash=activity.session_hash(kai.session.session_key))
    assert kai.delete(f"/api/portal/profile/activity/{own.pk}").status_code == 400
    other = PortalLogin.objects.get(session_hash=activity.session_hash(handy.session.session_key))
    assert kai.delete(f"/api/portal/profile/activity/{other.pk}").json()["ended"] == 1
    assert handy.get("/api/portal/me").status_code in (401, 403)


def test_aufbewahrung(welt):
    from core.backend.platform.portal import portal_account
    from django.utils import timezone

    account = portal_account(welt["kai"])
    for _ in range(PortalLogin.KEEP + 5):
        PortalLogin.objects.create(account=account, at=timezone.now())
    activity.prune(account)
    assert PortalLogin.objects.filter(account=account).count() == PortalLogin.KEEP


def test_aus_heisst_aus(welt, settings):
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"kundenportal"})))
    client = Client()
    assert client.login(username="kai@acme.de", password=PASSWORD)
    assert not PortalLogin.objects.exists()


# --- E-Mail ändern ------------------------------------------------------------------------


def secret_from_mail() -> str:
    found = re.search(r"/kundenportal/konto#email=(\S+)", mail.outbox[-1].body)
    assert found, mail.outbox[-1].body
    return found.group(1)


def test_email_aendern_mit_bestaetigung(welt, django_capture_on_commit_callbacks):
    kai = anmelden("kai@acme.de")
    handy = anmelden("kai@acme.de")
    issue_login_link(welt["kai"])
    with django_capture_on_commit_callbacks(execute=True):
        response = post(kai, "/api/portal/profile/email", {"email": "kai.neu@acme.de"})
    assert response.status_code == 200 and response.json()["pending_email"] == "kai.neu@acme.de"
    assert mail.outbox[-1].to == ["kai.neu@acme.de"]
    secret = secret_from_mail()
    change = EmailChange.objects.get()
    assert secret not in change.token_hash
    welt["kai"].refresh_from_db()
    assert welt["kai"].email == "kai@acme.de"  # erst die Bestätigung ändert
    with django_capture_on_commit_callbacks(execute=True):
        response = post(kai, "/api/portal/profile/email/confirm", {"secret": secret})
    assert response.status_code == 200 and response.json()["email"] == "kai.neu@acme.de"
    welt["kai"].refresh_from_db()
    assert welt["kai"].email == "kai.neu@acme.de" and welt["kai"].username == "kai.neu@acme.de"
    # Die alte Adresse erfährt es - die neue nur gekürzt.
    notice = mail.outbox[-1]
    assert notice.to == ["kai@acme.de"] and "kai.neu@acme.de" not in notice.body and "k•••@acme.de" in notice.body
    # Der Anmeldelink ging an die alte Adresse - er gilt nicht mehr; andere Sitzungen enden.
    assert not has_login_link(welt["kai"])
    assert handy.get("/api/portal/me").status_code in (401, 403)
    assert kai.get("/api/portal/me").status_code == 200
    # Einmal.
    assert post(kai, "/api/portal/profile/email/confirm", {"secret": secret}).status_code == 400
    # Der zweite Faktor und die Rechte bleiben; der Zugang hängt am selben Kontakt.
    assert PortalAccess.objects.filter(account__user=welt["kai"]).exists()


def test_email_aendern_nur_frisch_und_gebremst(welt, django_capture_on_commit_callbacks):
    kai = anmelden("kai@acme.de")
    alt(kai)
    response = post(kai, "/api/portal/profile/email", {"email": "neu@acme.de"})
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    kai = anmelden("kai@acme.de")
    codes = [post(kai, "/api/portal/profile/email", {"email": f"neu{i}@acme.de"}).status_code for i in range(5)]
    assert codes[:3] == [200, 200, 200] and 429 in codes[3:]
    # Nur die letzte Anfrage gilt.
    assert EmailChange.objects.filter(used_at__isnull=True).count() == 1


def test_link_nur_fuer_denselben_zugang(welt, django_capture_on_commit_callbacks):
    kai = anmelden("kai@acme.de")
    with django_capture_on_commit_callbacks(execute=True):
        post(kai, "/api/portal/profile/email", {"email": "kai.neu@acme.de"})
    secret = secret_from_mail()
    lea = anmelden("lea")
    assert post(lea, "/api/portal/profile/email/confirm", {"secret": secret}).status_code == 400
    welt["lea"].refresh_from_db()
    assert welt["lea"].email == "lea@acme.de"
    assert post(Client(), "/api/portal/profile/email/confirm", {"secret": secret}).status_code in (401, 403)


def test_vergebene_adresse_still(welt, django_capture_on_commit_callbacks):
    """Eine Adresse eines anderen Kontos: dieselbe Antwort, aber keine Mail - nichts verrät, wen es gibt."""
    kai = anmelden("kai@acme.de")
    with django_capture_on_commit_callbacks(execute=True):
        response = post(kai, "/api/portal/profile/email", {"email": "Chefin@team.de"})
    assert response.status_code == 200 and mail.outbox == []
    assert post(kai, "/api/portal/profile/email", {"email": "kein-mail"}).status_code == 400
    assert post(kai, "/api/portal/profile/email", {"email": "KAI@acme.de"}).status_code == 400


def test_abgelaufen_und_abgebrochen(welt, django_capture_on_commit_callbacks):
    from datetime import timedelta

    from django.utils import timezone

    kai = anmelden("kai@acme.de")
    with django_capture_on_commit_callbacks(execute=True):
        post(kai, "/api/portal/profile/email", {"email": "kai.neu@acme.de"})
    secret = secret_from_mail()
    EmailChange.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
    assert post(kai, "/api/portal/profile/email/confirm", {"secret": secret}).status_code == 400
    assert kai.get("/api/portal/profile").json()["pending_email"] == ""
    with django_capture_on_commit_callbacks(execute=True):
        post(kai, "/api/portal/profile/email", {"email": "kai.neu@acme.de"})
    secret = secret_from_mail()
    assert kai.delete("/api/portal/profile/email").status_code == 200
    assert post(kai, "/api/portal/profile/email/confirm", {"secret": secret}).status_code == 400


def test_aktivitaet_ist_gebremst(welt):
    """Jeder Abruf liest alle Sitzungen des Servers - ohne Bremse ließe sich der Server so beschäftigen."""
    from . import profile

    kai = anmelden("kai@acme.de")
    codes = [kai.get("/api/portal/profile/activity").status_code for _ in range(profile.ACTIVITY_LIMIT + 2)]
    assert codes[:profile.ACTIVITY_LIMIT] == [200] * profile.ACTIVITY_LIMIT and codes[-1] == 429
    # Lea ist davon nicht betroffen.
    assert anmelden("lea").get("/api/portal/profile/activity").status_code == 200
