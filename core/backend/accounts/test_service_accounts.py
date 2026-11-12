"""
Dienstkonten (Core 1.3.8): ohne Menschen, nur mit API-Schluessel. Angelegt und mit Schluesseln versehen nur von
einem Administrator, frisch angemeldet, in der Sitzung; nie im Browser angemeldet, nie Administrator, nie in
der Auswahl von Menschen.
"""

import json
import time

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.platform.models import ApiKey, ServiceAccount


@pytest.fixture
def admin(client, db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    assert client.login(username="chefin", password="geheim123")
    frisch(client)
    return client


def frisch(client, alt=False):
    session = client.session
    session[SESSION_KEY] = 0 if alt else int(time.time())
    session.save()


def post(client, path, body=None, **extra):
    return client.post(path, data=json.dumps(body or {}), content_type="application/json", **extra)


def anlegen(client, label="n8n"):
    antwort = post(client, "/api/groups/service-accounts", {"label": label})
    assert antwort.status_code == 200, antwort.content
    return next(a for a in antwort.json()["accounts"] if a["service"] == label)


def test_anlegen_zeigt_es_als_dienstkonto(admin):
    konto = anlegen(admin)
    assert konto["username"] == "dienst-n8n" and konto["is_staff"] is False
    antwort = post(admin, "/api/groups/service-accounts", {"label": "n8n"}).json()
    assert {a["username"] for a in antwort["accounts"] if a["service"]} == {"dienst-n8n", "dienst-n8n-2"}
    # Nur „Daten exportieren“ - sonst gelten seine Schluessel nicht; mehr gibt der Administrator.
    assert konto["rights"] == ["core.export"]
    user = get_user_model().objects.get(username="dienst-n8n")
    assert not user.has_usable_password()


def test_nur_ein_administrator_frisch_angemeldet(admin, client):
    frisch(admin, alt=True)
    assert post(admin, "/api/groups/service-accounts", {"label": "x"}).status_code == 403
    berta = Client()
    get_user_model().objects.create_user("berta", password="geheim123")
    assert berta.login(username="berta", password="geheim123")
    frisch(berta)
    assert post(berta, "/api/groups/service-accounts", {"label": "x"}).status_code == 403
    assert not ServiceAccount.objects.exists()


def test_schluessel_fuer_das_dienstkonto_und_seine_grenzen(admin):
    konto = anlegen(admin)
    antwort = post(admin, f"/api/groups/service-accounts/{konto['id']}/keys", {"name": "n8n", "scope": "write"})
    assert antwort.status_code == 200
    secret = antwort.json()["secret"]
    programm = Client()
    bearer = {"HTTP_AUTHORIZATION": f"Bearer {secret}"}
    assert programm.get("/api/events", **bearer).status_code == 200
    # Wie jeder Schluessel: keine heiklen Wege, kein weiterer Schluessel, keine Konten.
    assert programm.get("/api/groups", **bearer).status_code == 401
    assert post(programm, f"/api/groups/service-accounts/{konto['id']}/keys", {"name": "x"}, **bearer).status_code == 401
    assert programm.get("/api/keys", **bearer).status_code == 401
    # Liste und Widerrufen
    schluessel = admin.get(f"/api/groups/service-accounts/{konto['id']}/keys").json()
    assert [k["name"] for k in schluessel] == ["n8n"] and "secret" not in schluessel[0]
    assert admin.delete(f"/api/groups/service-accounts/{konto['id']}/keys/{schluessel[0]['id']}").status_code == 200
    assert programm.get("/api/events", **bearer).status_code == 401


def test_schluessel_nur_fuer_dienstkonten(admin):
    """Ein Administrator stellt keinem Menschen einen Schluessel aus - nur Dienstkonten."""
    mensch = get_user_model().objects.create_user("berta", password="geheim123")
    antwort = post(admin, f"/api/groups/service-accounts/{mensch.pk}/keys", {"name": "x"})
    assert antwort.status_code == 404
    assert not ApiKey.objects.filter(user=mensch).exists()


def test_abschalten_widerruft_alle_schluessel(admin):
    konto = anlegen(admin)
    secret = post(admin, f"/api/groups/service-accounts/{konto['id']}/keys", {"name": "n8n"}).json()["secret"]
    antwort = admin.delete(f"/api/groups/service-accounts/{konto['id']}")
    assert antwort.status_code == 200
    assert all(a["service"] != "n8n" for a in antwort.json()["accounts"])
    assert Client().get("/api/events", HTTP_AUTHORIZATION=f"Bearer {secret}").status_code == 401


def test_nie_im_browser_angemeldet(admin):
    """Auch mit gesetztem Passwort (von Hand in der Datenbank) bleibt die Anmeldung zu."""
    anlegen(admin)
    user = get_user_model().objects.get(username="dienst-n8n")
    user.set_password("Gesetzt-2026-x")
    user.save()
    antwort = post(Client(), "/api/auth/login", {"username": "dienst-n8n", "password": "Gesetzt-2026-x"})
    assert antwort.status_code == 401


def test_nie_administrator_und_nie_in_der_auswahl(admin):
    from core.backend.database.companies import member_ids, team_members

    anlegen(admin)
    user = get_user_model().objects.get(username="dienst-n8n")
    user.is_staff = True
    user.save()
    ServiceAccount.objects.get(user=user).save()
    user.refresh_from_db()
    assert user.is_staff is False and user.is_superuser is False
    assert not team_members(member_ids(user)).filter(pk=user.pk).exists()
    assert member_ids(user)  # alle Unternehmen - eingeschraenkt wird ueber Gruppen und Rechte


def test_zugang_zu_den_modulen_die_ein_programm_braucht(admin, monkeypatch):
    """Ist ein Modul auf Gruppen beschraenkt, kommt das Dienstkonto in diese Gruppen; nur fuer Administratoren bleibt zu."""
    from django.contrib.auth.models import Group

    from core.backend.accounts import service_accounts
    from core.backend.registry import access

    Group.objects.create(name="Vertrieb")
    freigaben = {"crm": ("Vertrieb",), "tickets": (access.EVERYONE,), "geheim": (access.ADMINS,)}
    monkeypatch.setattr(access, "groups_for", lambda module: freigaben.get(module, ()))
    konto = service_accounts.ensure("Automationen", created_by=None)
    assert service_accounts.ensure("Automationen") == konto  # dasselbe, kein zweites
    assert service_accounts.grant_module_access(konto, ["crm", "tickets", "geheim"]) == ["Vertrieb"]
    assert service_accounts.grant_module_access(konto, ["crm"]) == []
    assert list(konto.groups.values_list("name", flat=True)) == ["Vertrieb"]
    assert konto.is_staff is False
    # Abgeschaltet kommt es nicht still zurueck - es entsteht ein neues.
    type(konto).objects.filter(pk=konto.pk).update(is_active=False)
    assert service_accounts.ensure("Automationen").username == "dienst-automationen-2"
