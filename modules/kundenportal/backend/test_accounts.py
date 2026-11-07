"""
Zugänge verwalten (Kunden-Portal 0.5) - im Portal durch Portal-Admins und Zugänge mit „Zugänge
verwalten“, im CRM durch das Team: eigene Organisation, keine Eskalation, letzter Admin bleibt,
frische Anmeldung, Bremse, Kontakt im CRM.
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.platform.models import PortalAccount
from core.backend.platform.portal import create_portal_user

from . import accounts as accounts_module
from .access import access_of
from .models import PortalAccess
from .test_rights import set_rights

PASSWORD = "ein-langes-Passwort-17"


def call(client, method, url, body=None):
    return getattr(client, method)(url, data=json.dumps(body or {}), content_type="application/json")


@pytest.fixture
def welt(db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    settings.MAIL_CONFIGURED = True
    team = get_user_model().objects.create_user("team", password=PASSWORD, is_staff=True)
    Organization = apps.get_model("crm", "Organization")
    Project = apps.get_model("projekte", "Project")
    acme = Organization.objects.create(user=team, name="Acme")
    fremd = Organization.objects.create(user=team, name="Fremd")
    it = Project.objects.create(user=team, name="IT", organization=acme, portal_visible=True)
    web = Project.objects.create(user=team, name="Web", organization=acme, portal_visible=True)
    fremdes = Project.objects.create(user=team, name="Fremdes", organization=fremd, portal_visible=True)

    def konto(name, organization):
        return create_portal_user(username=name, email=f"{name}@example.org", password=PASSWORD, module="kundenportal",
                                  subject=str(organization.id), first_name=name.title())

    chefin = konto("chefin", acme)
    assert access_of(chefin.portal_account).admin
    vera = konto("vera", acme)  # verwaltet, sieht nur IT
    set_rights(vera, projects=[it.id], invoices="projects", manage=True)
    ida = konto("ida", acme)
    set_rights(ida, projects=[it.id])
    otto = konto("otto", fremd)  # Admin der fremden Organisation
    return {"team": team, "acme": acme, "fremd": fremd, "it": it, "web": web, "fremdes": fremdes,
            "chefin": chefin, "vera": vera, "ida": ida, "otto": otto}


def login(username) -> Client:
    client = Client()
    response = call(client, "post", "/api/auth/login", {"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.content
    return client


def stale(client) -> None:
    session = client.session
    session[SESSION_KEY] = 0
    session.save()


# --- Wer verwaltet ------------------------------------------------------------------


def test_admin_sieht_die_zugaenge_seiner_organisation(welt):
    data = login("chefin").get("/api/portal/accounts").json()
    assert sorted(a["first_name"] for a in data["accounts"]) == ["Chefin", "Ida", "Vera"]
    assert [p["name"] for p in data["projects"]] == ["IT", "Web"]
    assert "username" not in data["accounts"][0] and "link_active" not in data["accounts"][0]


def test_ohne_verwalten_kein_zugriff(welt):
    client = login("ida")
    assert client.get("/api/portal/accounts").status_code == 403
    assert call(client, "post", "/api/portal/accounts", {"email": "x@example.org"}).status_code == 403
    assert call(client, "put", f"/api/portal/accounts/{welt['vera'].pk}", {"active": False}).status_code == 403
    assert client.delete(f"/api/portal/accounts/{welt['vera'].pk}").status_code == 403
    assert client.get("/api/portal/me").json()["access"]["manage_accounts"] is False


def test_fremde_organisation_gibt_es_nicht(welt):
    client = login("chefin")
    otto = welt["otto"].pk
    assert call(client, "put", f"/api/portal/accounts/{otto}", {"active": False}).status_code == 404
    assert client.delete(f"/api/portal/accounts/{otto}").status_code == 404
    assert get_user_model().objects.get(pk=otto).is_active


def test_fremdes_projekt_laesst_sich_nicht_vergeben(welt):
    client = login("chefin")
    response = call(client, "put", f"/api/portal/accounts/{welt['ida'].pk}", {"projects": [str(welt["fremdes"].id)]})
    assert response.status_code == 400
    assert access_of(welt["ida"].portal_account).project_ids == [str(welt["it"].id)]


def test_das_team_kommt_nicht_an_die_verwaltung_im_portal(welt):
    client = Client()
    assert client.login(username="team", password=PASSWORD)
    assert client.get("/api/portal/accounts").status_code == 403


# --- Anlegen ----------------------------------------------------------------------------


def test_anlegen_mit_einladung_und_kontakt(welt):
    Contact = apps.get_model("crm", "Contact")
    vorhanden = Contact.objects.create(organization=welt["acme"], first_name="Nina", email="nina@acme.de")
    # Gleiche Adresse an einer fremden Organisation - wird nie verknüpft.
    Contact.objects.create(organization=welt["fremd"], first_name="Nina", email="neu@acme.de")
    client = login("chefin")
    response = call(client, "post", "/api/portal/accounts",
                    {"first_name": "Nina", "email": "nina@acme.de", "projects": [str(welt["web"].id)], "invoices": "none"})
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["invited"] is True
    assert body["account"]["rights"]["projects"] == [str(welt["web"].id)] and body["account"]["rights"]["admin"] is False
    assert body["account"]["contact_id"] == str(vorhanden.id)
    assert [m.to for m in mail.outbox] == [["nina@acme.de"]] and "/login/link#" in mail.outbox[0].body
    neu = call(client, "post", "/api/portal/accounts", {"first_name": "Neu", "email": "neu@acme.de"}).json()["account"]
    contact = Contact.objects.get(pk=neu["contact_id"])
    assert contact.organization_id == welt["acme"].id
    # Der Zugang gehört zur eigenen Organisation, ohne Passwort.
    account = PortalAccount.objects.get(user_id=neu["id"])
    assert account.subject == str(welt["acme"].id) and not account.user.has_usable_password()


def test_fremde_adresse_vom_verwalter_ordnet_keine_mail_zu(welt):
    """
    Sicherheit (Runde Kunden-Portal 30.10.2026): ein Verwalter des Kunden legt einen Zugang mit einer
    Adresse an, die sonst niemand im CRM hat. Der neue Kontakt steht als unbestätigt und ordnet keine
    Mail und kein Formular dieser Adresse seiner Organisation zu - bis das Team die Adresse bestätigt.
    """
    from modules.crm.public import contact_by_email, organization_from_form

    Contact = apps.get_model("crm", "Contact")
    client = login("chefin")
    neu = call(client, "post", "/api/portal/accounts", {"first_name": "Opfer", "email": "opfer@andere.example"})
    assert neu.status_code == 200, neu.content
    contact = Contact.objects.get(pk=neu.json()["account"]["contact_id"])
    assert contact.organization_id == welt["acme"].id and contact.email_unconfirmed is True
    assert contact_by_email("opfer@andere.example") is None
    # Ein Formular mit dieser Adresse landet nicht bei Acme, sondern bei einer eigenen Organisation.
    found = organization_from_form(user=welt["team"], first_name="Opfer", company="Andere AG",
                                   email="opfer@andere.example")
    assert found["organization_id"] != str(welt["acme"].id)
    # Das Portal kommt nicht an den Kontakt; das Team bestätigt die Adresse im CRM (`/api/db`). Dann gilt
    # sie wieder - hier an zwei Organisationen: niemand.
    assert client.patch(f"/api/db/crm_contacts?id=eq.{contact.pk}", data=json.dumps({"email_unconfirmed": False}),
                        content_type="application/json").status_code == 403
    team = login("team")
    response = team.patch(f"/api/db/crm_contacts?id=eq.{contact.pk}", data=json.dumps({"email_unconfirmed": False}),
                          content_type="application/json")
    assert response.status_code == 200, response.content
    assert contact_by_email("opfer@andere.example") is None
    Contact.objects.filter(email__iexact="opfer@andere.example").exclude(pk=contact.pk).delete()
    assert contact_by_email("opfer@andere.example")["organization_id"] == str(welt["acme"].id)


def test_adresse_vom_team_gilt_als_bestaetigt(welt):
    Contact = apps.get_model("crm", "Contact")
    team = login("team")
    response = call(team, "post", "/api/kundenportal/accounts",
                    {"organization_id": str(welt["acme"].id), "username": "tina", "email": "tina@acme.de"})
    assert response.status_code == 200, response.content
    assert Contact.objects.get(pk=response.json()["account"]["contact_id"]).email_unconfirmed is False


def test_anlegen_braucht_frische_anmeldung(welt):
    client = login("chefin")
    stale(client)
    response = call(client, "post", "/api/portal/accounts", {"email": "x@acme.de"})
    assert response.status_code == 403 and response.json().get("code") == "reauth_required"
    assert not get_user_model().objects.filter(email="x@acme.de").exists()


def test_anlegen_hat_eine_bremse(welt, monkeypatch):
    """Die Bremse zaehlt ueber die Zeit - Loeschen setzt sie nicht zurueck."""
    monkeypatch.setattr(accounts_module, "CREATE_LIMIT", 2)
    client = login("chefin")
    for email in ("a@acme.de", "b@acme.de"):
        created = call(client, "post", "/api/portal/accounts", {"email": email})
        assert created.status_code == 200
        assert client.delete(f"/api/portal/accounts/{created.json()['account']['id']}").status_code == 200
    assert call(client, "post", "/api/portal/accounts", {"email": "c@acme.de"}).status_code == 429
    assert not get_user_model().objects.filter(email="c@acme.de").exists()


def test_doppelte_adresse_und_ohne_adresse(welt):
    client = login("chefin")
    assert call(client, "post", "/api/portal/accounts", {"email": "ida@example.org"}).status_code == 400
    assert call(client, "post", "/api/portal/accounts", {"first_name": "Ohne"}).status_code == 400


def test_benutzername_verraet_nichts(welt):
    """Gibt es den Namen schon (auch im Team), bekommt der neue Zugang still einen anderen."""
    get_user_model().objects.create_user("max@acme.de", password=PASSWORD)
    client = login("chefin")
    response = call(client, "post", "/api/portal/accounts", {"email": "max@acme.de"})
    assert response.status_code == 200, response.content
    assert get_user_model().objects.get(pk=response.json()["account"]["id"]).username == "max@acme.de-2"


# --- Keine Eskalation ------------------------------------------------------------------


def test_verwalter_ernennt_keine_admins(welt):
    client = login("vera")
    assert call(client, "post", "/api/portal/accounts", {"email": "a@acme.de", "admin": True}).status_code == 403
    assert call(client, "put", f"/api/portal/accounts/{welt['ida'].pk}", {"admin": True}).status_code == 403
    assert not access_of(welt["ida"].portal_account).admin


def test_verwalter_gibt_nicht_mehr_als_er_hat(welt):
    client = login("vera")
    ida = f"/api/portal/accounts/{welt['ida'].pk}"
    assert call(client, "put", ida, {"projects": "all"}).status_code == 403
    assert call(client, "put", ida, {"projects": [str(welt["web"].id)]}).status_code == 403
    assert call(client, "put", ida, {"invoices": "all"}).status_code == 403
    assert call(client, "post", "/api/portal/accounts", {"email": "a@acme.de", "projects": "all"}).status_code == 403
    # Was er selbst hat, darf er geben.
    assert call(client, "put", ida, {"invoices": "projects", "manage_accounts": True}).status_code == 200
    access = access_of(welt["ida"].portal_account)
    assert access.invoices == "projects" and access.manage_accounts


def test_verwalter_nur_lesen_gibt_kein_schreiben(welt):
    set_rights(welt["vera"], projects=[welt["it"].id], read_only=True, manage=True)
    set_rights(welt["ida"], projects=[welt["it"].id], read_only=True)
    client = login("vera")
    assert call(client, "put", f"/api/portal/accounts/{welt['ida'].pk}", {"read_only": False}).status_code == 403


def test_verwalter_fasst_admins_und_maechtigere_nicht_an(welt):
    client = login("vera")
    chefin = welt["chefin"].pk
    assert call(client, "put", f"/api/portal/accounts/{chefin}", {"active": False}).status_code == 403
    assert client.delete(f"/api/portal/accounts/{chefin}").status_code == 403
    set_rights(welt["ida"], projects="all")
    assert client.delete(f"/api/portal/accounts/{welt['ida'].pk}").status_code == 403
    assert get_user_model().objects.filter(pk=welt["ida"].pk).exists()


def test_rechte_aendern_braucht_frische_anmeldung(welt):
    client = login("chefin")
    stale(client)
    response = call(client, "put", f"/api/portal/accounts/{welt['ida'].pk}", {"projects": "all"})
    assert response.status_code == 403 and response.json().get("code") == "reauth_required"
    assert not access_of(welt["ida"].portal_account).all_projects
    # Sperren nimmt nur weg - ohne frische Anmeldung.
    assert call(client, "put", f"/api/portal/accounts/{welt['ida'].pk}", {"active": False}).status_code == 200


# --- Letzter Admin, Sperren, Löschen ------------------------------------------------------


def test_letzter_admin_bleibt(welt):
    client = login("chefin")
    me = f"/api/portal/accounts/{welt['chefin'].pk}"
    assert call(client, "put", me, {"admin": False}).status_code == 400
    assert call(client, "put", me, {"active": False}).status_code == 400  # sich selbst sperrt man nicht
    team = Client()
    assert team.login(username="team", password=PASSWORD)
    session = team.session
    session[SESSION_KEY] = 9_999_999_999
    session.save()
    team_url = f"/api/kundenportal/accounts/{welt['chefin'].pk}"
    assert call(team, "put", team_url, {"admin": False}).status_code == 400
    assert call(team, "put", team_url, {"active": False}).status_code == 400
    assert team.delete(team_url).status_code == 400
    # Mit einem zweiten Admin geht es.
    assert call(team, "put", f"/api/kundenportal/accounts/{welt['vera'].pk}", {"admin": True}).status_code == 200
    assert call(client, "put", me, {"admin": False}).status_code == 200


def test_einziger_zugang_darf_das_team_loeschen(welt):
    team = Client()
    assert team.login(username="team", password=PASSWORD)
    assert team.delete(f"/api/kundenportal/accounts/{welt['otto'].pk}").status_code == 200


def test_sperren_beendet_sitzungen_und_loeschen(welt):
    ida = login("ida")
    assert ida.get("/api/portal/tickets").status_code == 200
    chefin = login("chefin")
    assert call(chefin, "put", f"/api/portal/accounts/{welt['ida'].pk}", {"active": False}).status_code == 200
    assert ida.get("/api/portal/tickets").status_code in (401, 403)
    assert chefin.delete(f"/api/portal/accounts/{welt['ida'].pk}").status_code == 200
    assert not get_user_model().objects.filter(pk=welt["ida"].pk).exists()
    assert chefin.delete(f"/api/portal/accounts/{welt['chefin'].pk}").status_code == 400


def test_rechte_wirken_sofort(welt):
    client = login("chefin")
    assert call(client, "put", f"/api/portal/accounts/{welt['ida'].pk}", {"read_only": True}).status_code == 200
    ida = login("ida")
    assert call(ida, "post", "/api/portal/tickets", {"title": "x"}).status_code == 403


# --- Team im CRM ---------------------------------------------------------------------------


def test_team_sieht_und_aendert_rechte(welt):
    team = Client()
    assert team.login(username="team", password=PASSWORD)
    data = team.get(f"/api/kundenportal/accounts?organization_id={welt['acme'].id}").json()
    rights = {a["username"]: a["rights"] for a in data["accounts"]}
    assert rights["chefin"]["admin"] is True and rights["ida"]["projects"] == [str(welt["it"].id)]
    assert [p["name"] for p in data["projects"]] == ["IT", "Web"]
    response = call(team, "put", f"/api/kundenportal/accounts/{welt['ida'].pk}", {"invoices": "all"})
    assert response.status_code == 200 and response.json()["account"]["rights"]["invoices"] == "all"


def test_team_rechte_aendern_braucht_frische_anmeldung(welt):
    team = Client()
    assert team.login(username="team", password=PASSWORD)
    stale(team)
    response = call(team, "put", f"/api/kundenportal/accounts/{welt['ida'].pk}", {"invoices": "all"})
    assert response.status_code == 403 and response.json().get("code") == "reauth_required"


def test_erster_zugang_einer_organisation_wird_admin(welt):
    Organization = apps.get_model("crm", "Organization")
    neu = Organization.objects.create(user=welt["team"], name="Neu")
    team = login("team")
    response = call(team, "post", "/api/kundenportal/accounts",
                    {"organization_id": str(neu.id), "username": "erste", "email": "erste@neu.de", "read_only": True})
    assert response.status_code == 200, response.content
    assert response.json()["account"]["rights"]["admin"] is True
    second = call(team, "post", "/api/kundenportal/accounts",
                  {"organization_id": str(neu.id), "username": "zweite", "email": "zweite@neu.de"})
    assert second.json()["account"]["rights"]["admin"] is False
    assert PortalAccess.objects.filter(account__subject=str(neu.id), admin=True).count() == 1


# --- Entsperren, Sperre des Teams, Rennen ---------------------------------------------------------


def team_client(fresh=True) -> Client:
    team = Client()
    assert team.login(username="team", password=PASSWORD)
    session = team.session
    session[SESSION_KEY] = 9_999_999_999 if fresh else 0
    session.save()
    return team


def test_entsperren_nur_frisch_angemeldet(welt):
    client = login("chefin")
    ida = f"/api/portal/accounts/{welt['ida'].pk}"
    assert call(client, "put", ida, {"active": False}).status_code == 200
    stale(client)
    response = call(client, "put", ida, {"active": True})
    assert response.status_code == 403 and response.json().get("code") == "reauth_required"
    assert not get_user_model().objects.get(pk=welt["ida"].pk).is_active
    team_url = f"/api/kundenportal/accounts/{welt['ida'].pk}"
    response = call(team_client(fresh=False), "put", team_url, {"active": True})
    assert response.status_code == 403 and response.json().get("code") == "reauth_required"


def test_sperre_des_teams_hebt_nur_das_team_auf(welt):
    team_url = f"/api/kundenportal/accounts/{welt['ida'].pk}"
    assert call(team_client(), "put", team_url, {"active": False}).status_code == 200
    assert access_of(welt["ida"].portal_account).locked_by_team
    chefin = login("chefin")  # frisch angemeldet
    assert call(chefin, "put", f"/api/portal/accounts/{welt['ida'].pk}", {"active": True}).status_code == 403
    assert not get_user_model().objects.get(pk=welt["ida"].pk).is_active
    assert call(team_client(), "put", team_url, {"active": True}).status_code == 200
    assert get_user_model().objects.get(pk=welt["ida"].pk).is_active
    assert not access_of(welt["ida"].portal_account).locked_by_team
    # Sperrt der Portal-Admin, darf er auch wieder entsperren.
    assert call(chefin, "put", f"/api/portal/accounts/{welt['ida'].pk}", {"active": False}).status_code == 200
    assert not access_of(welt["ida"].portal_account).locked_by_team
    assert call(chefin, "put", f"/api/portal/accounts/{welt['ida'].pk}", {"active": True}).status_code == 200


def test_herabstufen_sperren_loeschen_sperrt_die_organisation(welt, monkeypatch):
    """Zwei Admins, die sich gleichzeitig herabstufen, lassen keinen uebrig - darum sperrt jeder Weg, der
    einen Admin nimmt, erst die Organisation und ihre Admins."""
    from . import access as access_module

    locked = []
    original = access_module.lock_organization
    monkeypatch.setattr(access_module, "lock_organization", lambda org, company: (locked.append(str(org)), original(org, company))[1])
    team = team_client()
    acme = str(welt["acme"].id)
    assert call(team, "put", f"/api/kundenportal/accounts/{welt['vera'].pk}", {"admin": True}).status_code == 200
    assert call(team, "put", f"/api/kundenportal/accounts/{welt['vera'].pk}", {"admin": False}).status_code == 200
    assert call(team, "put", f"/api/kundenportal/accounts/{welt['ida'].pk}", {"active": False}).status_code == 200
    assert team.delete(f"/api/kundenportal/accounts/{welt['ida'].pk}").status_code == 200
    assert locked.count(acme) >= 4


def test_migration_macht_nur_den_aeltesten_zugang_zum_admin(db):
    """Bestehende Zugaenge: alle Projekte, alle Rechnungen, schreibend - Admin nur der aelteste aktive je Organisation."""
    import importlib
    from datetime import timedelta

    from django.utils import timezone

    migration = importlib.import_module("modules.kundenportal.backend.migrations.0001_portal_access")
    team = get_user_model().objects.create_user("team2", password=PASSWORD, is_staff=True)
    Organization = apps.get_model("crm", "Organization")
    a, b = Organization.objects.create(user=team, name="A"), Organization.objects.create(user=team, name="B")

    def alt(name, org, days, active=True):
        user = create_portal_user(username=name, email=f"{name}@example.org", password=PASSWORD,
                                  module="kundenportal", subject=str(org.id))
        PortalAccess.objects.filter(account=user.portal_account).delete()
        PortalAccount.objects.filter(user=user).update(created_at=timezone.now() - timedelta(days=days))
        get_user_model().objects.filter(pk=user.pk).update(is_active=active)
        return user

    gesperrt, erster, zweiter, einzig = alt("gesperrt", a, 30, active=False), alt("erster", a, 20), alt("zweiter", a, 10), alt("einzig", b, 5)
    migration.existing_accounts(apps, None)
    rows = {r.account.user.username: r for r in PortalAccess.objects.select_related("account__user")}
    assert {n for n, r in rows.items() if r.admin} == {"erster", "einzig"}
    assert {n for n, r in rows.items() if r.manage_accounts} == {"erster", "einzig"}
    assert all(r.all_projects and r.invoices == "all" and not r.read_only for r in rows.values())


def test_verwalter_legt_ohne_aktiven_admin_keinen_admin_an(welt):
    """Ist der Admin gesperrt, wird ein Zugang, den ein Verwalter anlegt, nicht von selbst Admin."""
    get_user_model().objects.filter(pk=welt["chefin"].pk).update(is_active=False)
    response = call(login("vera"), "post", "/api/portal/accounts", {"email": "neu@example.org", "first_name": "Neu",
                                                                       "projects": [str(welt["it"].id)]})
    assert response.status_code == 200, response.content
    access = access_of(PortalAccount.objects.get(user__email="neu@example.org"))
    assert not access.admin and not access.manage_accounts


# --- Zweiter Faktor zurücksetzen (Core 1.3.8) ----------------------------------------


def _mit_zweitem_faktor(user):
    from core.backend.accounts import two_factor

    secret = two_factor.begin_setup(user, "Probe")["secret"]
    two_factor.confirm_setup(user, two_factor.totp(secret))


def test_team_setzt_den_zweiten_faktor_zurueck(welt):
    from core.backend.accounts import two_factor

    _mit_zweitem_faktor(welt["ida"])
    team = login("team")
    url = f"/api/kundenportal/accounts/{welt['ida'].pk}/two-factor"
    listed = team.get(f"/api/kundenportal/accounts?organization_id={welt['acme'].id}").json()["accounts"]
    assert {a["first_name"]: a["two_factor"] for a in listed}["Ida"] is True
    stale(team)
    assert call(team, "delete", url).json().get("code") == "reauth_required"
    team = login("team")
    answer = call(team, "delete", url)
    assert answer.status_code == 200 and answer.json()["account"]["two_factor"] is False
    assert not two_factor.enabled(welt["ida"])


def test_zweiten_faktor_setzt_kein_kunde_und_kein_team_ohne_admin_zurueck(welt):
    from core.backend.accounts import two_factor

    _mit_zweitem_faktor(welt["ida"])
    url = f"/api/kundenportal/accounts/{welt['ida'].pk}/two-factor"
    assert call(login("chefin"), "delete", url).status_code == 403
    get_user_model().objects.create_user("anna", password=PASSWORD)
    assert call(login("anna"), "delete", url).status_code == 403
    assert two_factor.enabled(welt["ida"])


def test_zweiten_faktor_zuruecksetzen_nur_admin_und_frisch(welt):
    """Das Team setzt den zweiten Faktor eines Zugangs zurück - nur Admins, frisch angemeldet, nie ein Kunde."""
    from core.backend.accounts import two_factor

    url = f"/api/kundenportal/accounts/{welt['ida'].pk}/two-factor"
    get_user_model().objects.create_user("normal", password=PASSWORD)
    assert call(login("normal"), "delete", url).status_code == 403
    assert call(login("chefin"), "delete", url).status_code == 403
    team = login("team")
    stale(team)
    response = call(team, "delete", url)
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    team = login("team")
    assert call(team, "delete", url).status_code == 200
    assert not two_factor.enabled(welt["ida"])
    assert call(team, "delete", "/api/kundenportal/accounts/999999/two-factor").status_code == 404
