"""
Rechte je Portal-Zugang (Kunden-Portal 0.5): Projekte, Rechnungen, nur lesen - am Server, an jedem
Endpunkt des Portals und seiner Erweiterungen. Jede Prüfung hat hier einen Test, der ohne sie scheitert.
"""

import json
from datetime import date
from decimal import Decimal

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile

from core.backend.database.actor import acting_as
from core.backend.platform.portal import create_portal_user

from .access import access_of
from .models import PortalAccess

PASSWORD = "ein-langes-Passwort-17"
#: Das PDF aus ERPNext, im Test ersetzt.
PDF = "modules.kundenportal.extensions.rechnungen.backend.api.customer_invoice_pdf"


def post(client, url, body=None):
    return client.post(url, data=json.dumps(body or {}), content_type="application/json")


@pytest.fixture
def welt(db, settings, tmp_path):
    """
    Die Acme mit den Projekten IT und Web (freigegeben), Support und einem internen; je ein Anliegen,
    je eine Leistung mit Rechnung, dazu eine Leistung ohne Projekt und eine Rechnung ohne Leistung.
    Zugänge: `chefin` (Admin, zuerst angelegt) und `it` (nur IT).
    """
    settings.DATA_DIR = tmp_path
    User = get_user_model()
    team = User.objects.create_user("team", password=PASSWORD, is_staff=True, first_name="Tom")
    Organization = apps.get_model("crm", "Organization")
    Project = apps.get_model("projekte", "Project")
    Ticket = apps.get_model("tickets", "Ticket")
    Service = apps.get_model("leistungen", "Service")
    Invoice = apps.get_model("erpnext", "Invoice")
    acme = Organization.objects.create(user=team, name="Acme")
    fremd = Organization.objects.create(user=team, name="Fremd")
    it = Project.objects.create(user=team, name="IT", organization=acme, portal_visible=True, status="active")
    web = Project.objects.create(user=team, name="Web", organization=acme, portal_visible=True, status="active")
    intern = Project.objects.create(user=team, name="Intern", organization=acme)
    with acting_as(team):
        t_it = Ticket.objects.create(user=team, title="Drucker", organization=acme, project_id=str(it.id))
        t_web = Ticket.objects.create(user=team, title="Webseite", organization=acme, project_id=str(web.id))
        t_support = Ticket.objects.create(user=team, title="Frage", organization=acme)  # -> Support
        t_fremd = Ticket.objects.create(user=team, title="Geheim", organization=fremd)
    support = Project.objects.get(organization=acme, support=True)
    Event = apps.get_model("tickets", "TicketEvent")
    Event.objects.create(ticket=t_web, user=team, kind="comment", body="Antwort Web", public=True)
    for title, project, number in (("Server", it, "RE-IT"), ("Hosting", web, "RE-WEB"), ("Beratung", None, "RE-OHNE")):
        Service.objects.create(user=team, organization=acme, title=title, project_id=project.id if project else None,
                               invoice_numbers=[number])
    for number in ("RE-IT", "RE-WEB", "RE-OHNE", "RE-LOSE"):
        Invoice.objects.create(name=number, organization=acme, customer="Acme", docstatus=1, status="Unpaid",
                               posting_date=date(2026, 10, 1), grand_total=Decimal("10.00"),
                               outstanding_amount=Decimal("10.00"))
    chefin = create_portal_user(username="chefin", email="chefin@acme.de", password=PASSWORD, module="kundenportal",
                                subject=str(acme.id), first_name="Clara")
    assert access_of(chefin.portal_account).admin  # die erste ist Admin
    nur_it = create_portal_user(username="it", email="it@acme.de", password=PASSWORD, module="kundenportal",
                                subject=str(acme.id), first_name="Ida")
    set_rights(nur_it, projects=[it.id], invoices="projects", read_only=False)
    return {"team": team, "acme": acme, "fremd": fremd, "it": it, "web": web, "intern": intern, "support": support,
            "t_it": t_it, "t_web": t_web, "t_support": t_support, "t_fremd": t_fremd, "chefin": chefin, "nur_it": nur_it}


def set_rights(user, *, projects="all", invoices="none", read_only=False, manage=False, admin=False):
    access = access_of(user.portal_account)
    access.admin, access.read_only, access.manage_accounts, access.invoices = admin, read_only, manage, invoices
    access.all_projects = projects == "all"
    access.project_ids = [] if projects == "all" else [str(p) for p in projects]
    access.save()


def login(client, username):
    response = post(client, "/api/auth/login", {"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.content
    return client


# --- Anliegen -------------------------------------------------------------------------


def test_liste_nur_anliegen_erlaubter_projekte(client, welt):
    login(client, "it")
    assert [t["title"] for t in client.get("/api/portal/tickets").json()["tickets"]] == ["Drucker"]


def test_admin_sieht_alle_anliegen(client, welt):
    login(client, "chefin")
    assert sorted(t["title"] for t in client.get("/api/portal/tickets").json()["tickets"]) == ["Drucker", "Frage", "Webseite"]


def test_filter_nach_projekt(client, welt):
    """Projektfilter in der Suche (Kunden-Portal 0.6): nur erlaubte Projekte, ein fremdes findet nichts."""
    login(client, "chefin")
    data = client.get("/api/portal/tickets", {"project": str(welt["web"].id)}).json()
    assert [t["title"] for t in data["tickets"]] == ["Webseite"]
    assert {p["name"] for p in data["projects"]} >= {"IT", "Web"} and "Intern" not in {p["name"] for p in data["projects"]}
    assert client.get("/api/portal/tickets", {"project": str(welt["intern"].id)}).json()["tickets"] == []
    assert client.get("/api/portal/tickets", {"project": "quatsch"}).json()["tickets"] == []
    client.logout()
    login(client, "it")
    data = client.get("/api/portal/tickets", {"project": str(welt["web"].id)}).json()
    assert data["tickets"] == [] and [p["name"] for p in data["projects"]] == ["IT"]
    assert [t["title"] for t in client.get("/api/portal/tickets", {"project": str(welt["it"].id), "q": "druck"}).json()["tickets"]] == ["Drucker"]


def test_support_nur_wenn_freigegeben(client, welt):
    set_rights(welt["nur_it"], projects=[welt["it"].id, welt["support"].id])
    login(client, "it")
    assert sorted(t["title"] for t in client.get("/api/portal/tickets").json()["tickets"]) == ["Drucker", "Frage"]


def test_anliegen_ohne_projekt_nur_mit_allen_projekten(client, welt):
    Link = apps.get_model("projekte_tickets", "TicketLink")
    Link.objects.filter(ticket=welt["t_support"]).delete()
    set_rights(welt["nur_it"], projects=[welt["it"].id, welt["support"].id])
    login(client, "it")
    assert [t["title"] for t in client.get("/api/portal/tickets").json()["tickets"]] == ["Drucker"]
    set_rights(welt["nur_it"], projects="all")
    assert "Frage" in [t["title"] for t in client.get("/api/portal/tickets").json()["tickets"]]


def test_fremdes_projekt_anliegen_gibt_es_nicht(client, welt):
    login(client, "it")
    web = welt["t_web"].id
    assert client.get(f"/api/portal/tickets/{web}").status_code == 404
    assert post(client, f"/api/portal/tickets/{web}/replies", {"body": "x"}).status_code == 404
    assert post(client, f"/api/portal/tickets/{web}/resolve").status_code == 404
    assert post(client, f"/api/portal/tickets/{web}/cancel").status_code == 404
    upload = SimpleUploadedFile("a.txt", b"hallo", content_type="text/plain")
    assert client.post(f"/api/portal/tickets/{web}/attachments", {"files": [upload]}).status_code == 404
    assert client.get(f"/api/portal/tickets/{welt['t_it'].id}").status_code == 200
    # Die Organisation bleibt die Grenze: ein fremdes Anliegen ist nie zu sehen.
    assert client.get(f"/api/portal/tickets/{welt['t_fremd'].id}").status_code == 404


def test_anhang_eines_anliegens_ausserhalb_der_projekte(client, welt):
    login(client, "chefin")
    upload = SimpleUploadedFile("a.txt", b"hallo", content_type="text/plain")
    response = client.post(f"/api/portal/tickets/{welt['t_web'].id}/attachments", {"files": [upload]})
    assert response.status_code == 200, response.content
    url = response.json()[0]["url"]
    assert client.get(url).status_code == 200
    client.logout()
    login(client, "it")
    assert client.get(url).status_code == 404


def test_ungelesen_zaehlt_nur_sichtbare(client, welt):
    login(client, "it")
    data = client.get("/api/portal/tickets").json()
    assert data["unread"] == 0  # die Antwort steht am Anliegen „Web“, das `it` nicht sieht


def test_neues_anliegen_nur_in_erlaubten_projekten(client, welt):
    login(client, "it")
    verboten = post(client, "/api/portal/tickets", {"title": "x", "project_id": str(welt["web"].id)})
    assert verboten.status_code == 400
    erlaubt = post(client, "/api/portal/tickets", {"title": "Maus", "project_id": str(welt["it"].id)})
    assert erlaubt.status_code == 200, erlaubt.content
    # Ohne Wahl und ohne Support: das erste erlaubte Projekt.
    ohne = post(client, "/api/portal/tickets", {"title": "Tastatur"})
    assert ohne.status_code == 200, ohne.content
    assert ohne.json()["number"].startswith(welt["it"].display_id)
    titles = [t["title"] for t in client.get("/api/portal/tickets").json()["tickets"]]
    assert "Maus" in titles and "Tastatur" in titles


def test_ohne_wahl_nach_support_wenn_erlaubt(client, welt):
    set_rights(welt["nur_it"], projects=[welt["it"].id, welt["support"].id])
    login(client, "it")
    response = post(client, "/api/portal/tickets", {"title": "Allgemein"})
    assert response.status_code == 200, response.content
    assert response.json()["number"].startswith(welt["support"].display_id)


def test_ohne_projekt_kein_neues_anliegen(client, welt):
    set_rights(welt["nur_it"], projects=[])
    login(client, "it")
    assert post(client, "/api/portal/tickets", {"title": "x"}).status_code == 400
    assert client.get("/api/portal/tickets").json()["tickets"] == []


# --- Nur lesen ------------------------------------------------------------------------


def test_nur_lesen_schreibt_nichts(client, welt):
    set_rights(welt["nur_it"], projects="all", read_only=True)
    login(client, "it")
    t = welt["t_it"].id
    assert client.get(f"/api/portal/tickets/{t}").status_code == 200
    assert post(client, "/api/portal/tickets", {"title": "x"}).status_code == 403
    assert post(client, f"/api/portal/tickets/{t}/replies", {"body": "x"}).status_code == 403
    assert post(client, f"/api/portal/tickets/{t}/resolve").status_code == 403
    assert post(client, f"/api/portal/tickets/{t}/cancel").status_code == 403
    upload = SimpleUploadedFile("a.txt", b"hallo", content_type="text/plain")
    assert client.post(f"/api/portal/tickets/{t}/attachments", {"files": [upload]}).status_code == 403
    assert client.get("/api/portal/me").json()["access"]["read_only"] is True


# --- Projekte und Leistungen -----------------------------------------------------------


def test_projekte_nur_erlaubte(client, welt):
    login(client, "it")
    assert [p["name"] for p in client.get("/api/portal/projects").json()["projects"]] == ["IT"]
    assert client.get(f"/api/portal/projects/{welt['web'].id}").status_code == 404
    assert client.get(f"/api/portal/projects/{welt['it'].id}").status_code == 200


def test_leistungen_nur_erlaubter_projekte(client, welt):
    login(client, "it")
    data = client.get("/api/portal/services").json()
    assert [s["title"] for s in data["services"]] == ["Server"]
    assert [p["name"] for p in data["projects"]] == ["IT"]


def test_leistungen_ohne_projekt_nur_mit_allen(client, welt):
    set_rights(welt["nur_it"], projects="all", invoices="none")
    login(client, "it")
    data = client.get("/api/portal/services").json()
    assert sorted(s["title"] for s in data["services"]) == ["Beratung", "Hosting", "Server"]
    # Ohne Rechnungen auch keine Rechnungsnummern an den Leistungen.
    assert all(s["invoice_numbers"] == [] for s in data["services"])


# --- Rechnungen -----------------------------------------------------------------------


def numbers(client):
    return sorted(i["number"] for i in client.get("/api/portal/invoices").json()["invoices"])


def test_rechnungen_keine(client, welt, monkeypatch):
    # Als Text, nicht importiert - das Modul importiert nie aus seinen Erweiterungen (Schichtregel).
    monkeypatch.setattr(PDF, lambda organization, number, company_id: b"%PDF-1.7")
    set_rights(welt["nur_it"], projects="all", invoices="none")
    login(client, "it")
    assert numbers(client) == []
    assert client.get("/api/portal/invoices/RE-IT/pdf").status_code == 404


def test_rechnungen_ihrer_projekte(client, welt, monkeypatch):
    # Als Text, nicht importiert - das Modul importiert nie aus seinen Erweiterungen (Schichtregel).
    monkeypatch.setattr(PDF, lambda organization, number, company_id: b"%PDF-1.7")
    login(client, "it")
    assert numbers(client) == ["RE-IT"]
    assert client.get("/api/portal/invoices/RE-IT/pdf").status_code == 200
    assert client.get("/api/portal/invoices/RE-WEB/pdf").status_code == 404
    assert client.get("/api/portal/invoices/RE-LOSE/pdf").status_code == 404
    services = client.get("/api/portal/services").json()["services"]
    assert services[0]["invoice_numbers"] == ["RE-IT"]


def test_rechnungen_ihrer_projekte_mit_allen_projekten(client, welt):
    set_rights(welt["nur_it"], projects="all", invoices="projects")
    login(client, "it")
    # An Leistungen, die der Zugang sieht - auch der ohne Projekt; die lose nicht.
    assert numbers(client) == ["RE-IT", "RE-OHNE", "RE-WEB"]


def test_rechnungen_alle(client, welt):
    set_rights(welt["nur_it"], projects=[welt["it"].id], invoices="all")
    login(client, "it")
    assert numbers(client) == ["RE-IT", "RE-LOSE", "RE-OHNE", "RE-WEB"]


def test_ohne_leistungen_heisst_ihrer_projekte_keine(client, welt, settings):
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"kundenportal.leistungen"})))
    login(client, "it")
    assert numbers(client) == []
    login(client, "chefin")
    assert len(numbers(client)) == 4


def test_ohne_projekte_im_portal_sieht_eine_auswahl_keine_anliegen(client, welt, settings):
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"kundenportal.projekte"})))
    login(client, "it")
    assert client.get("/api/portal/tickets").json()["tickets"] == []
    assert client.get(f"/api/portal/tickets/{welt['t_it'].id}").status_code == 404


# --- Mails ---------------------------------------------------------------------------


def test_mails_nur_an_zugaenge_die_das_anliegen_sehen(client, welt, settings, django_capture_on_commit_callbacks):
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    settings.MAIL_CONFIGURED = True
    assert client.login(username="team", password=PASSWORD)
    with django_capture_on_commit_callbacks(execute=True):
        post(client, f"/api/tickets/{welt['t_web'].id}/comments", {"body": "Neu", "public": True})
    assert [m.to for m in mail.outbox] == [["chefin@acme.de"]]
    mail.outbox.clear()
    with django_capture_on_commit_callbacks(execute=True):
        post(client, f"/api/tickets/{welt['t_it'].id}/comments", {"body": "Neu", "public": True})
    assert sorted(m.to[0] for m in mail.outbox) == ["chefin@acme.de", "it@acme.de"]


# --- Kundenansicht und Migration --------------------------------------------------------


def test_kundenansicht_sieht_alles_und_schreibt_nichts(client, welt):
    get_user_model().objects.create_user("ben", password=PASSWORD, is_superuser=False)
    assert client.login(username="team", password=PASSWORD)
    assert post(client, "/api/kundenportal/preview", {"organization_id": str(welt["acme"].id)}).status_code == 200
    assert sorted(t["title"] for t in client.get("/api/portal/tickets").json()["tickets"]) == ["Drucker", "Frage", "Webseite"]
    me = client.get("/api/portal/me").json()["access"]
    assert me["read_only"] is True and me["manage_accounts"] is False
    assert post(client, "/api/portal/tickets", {"title": "x"}).status_code == 403
    assert client.get("/api/portal/accounts").status_code == 403


def test_fehlende_zeile_ist_das_engste_wenn_es_einen_admin_gibt(welt):
    later = create_portal_user(username="spaet", email="", password=None, module="kundenportal",
                               subject=str(welt["acme"].id))
    access = access_of(later.portal_account)
    assert not access.admin and access.read_only and not access.all_projects and access.invoices == "none"
