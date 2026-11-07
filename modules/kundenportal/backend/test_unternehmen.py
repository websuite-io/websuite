"""
Kunden-Portal je Unternehmen (Core 1.3.5, Stufe 4) - die Grenze zwischen zwei Unternehmen.

Eine Organisation („Acme“, gemeinsame Kundenkartei) ist Kunde bei BIT-TAG (erstes Unternehmen) und bei
OpenMoto. Je Unternehmen ein Zugang, ein Anliegen, ein Projekt, eine Leistung. Geprüft wird, dass ein
Zugang nur sein Unternehmen sieht (Anliegen, Projekte, Leistungen, Rechnungen, Ansprechpartner, Zugänge),
dass Einladungen und Anmeldung an die Portal-Adresse gebunden sind, dass Mails Link und Absender des
Unternehmens tragen, und dass das Logo nur ein Bild ist und nur Admins es ändern.
"""

import json
from datetime import date
from decimal import Decimal

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client

from core.backend.database.actor import acting_as
from core.backend.database.companies import first_company
from core.backend.platform.models import Company
from core.backend.platform.portal import create_portal_user, issue_login_link

from .models import PortalContact

PASSWORD = "ein-langes-Passwort-17"
HOST_A, HOST_B = "portal.bit-tag.example", "portal.openmoto.example"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'


def post(client, url, body=None, **extra):
    return client.post(url, data=json.dumps(body or {}), content_type="application/json", **extra)


def fresh(client):
    """Frisch angemeldet - wie nach `/api/auth/reauth` (Anlegen braucht es)."""
    session = client.session
    from core.backend.accounts.reauth import SESSION_KEY
    from django.utils import timezone

    session[SESSION_KEY] = timezone.now().timestamp()
    session.save()


@pytest.fixture
def welt(db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.ALLOWED_HOSTS = [*settings.ALLOWED_HOSTS, HOST_A, HOST_B]
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    settings.MAIL_CONFIGURED = True
    settings.MODULSTACK_PUBLIC_URL = "https://websuite.example"
    User = get_user_model()
    chefin = User.objects.create_user("chefin", email="chefin@team.de", password=PASSWORD, is_staff=True)
    ben = User.objects.create_user("ben", password=PASSWORD)
    a = first_company()
    Company.objects.filter(pk=a.pk).update(portal_host=HOST_A, mail_from="BIT-TAG <support@bit-tag.example>")
    a.refresh_from_db()
    b = Company.objects.create(name="OpenMoto", short="OM", position=1, portal_host=HOST_B, color="#0a7f5a",
                               mail_from="OpenMoto <hallo@openmoto.example>", groups=["*"])
    Organization = apps.get_model("crm", "Organization")
    Ticket = apps.get_model("tickets", "Ticket")
    Project = apps.get_model("projekte", "Project")
    Service = apps.get_model("leistungen", "Service")
    Invoice = apps.get_model("erpnext", "Invoice")
    acme = Organization.objects.create(user=chefin, name="Acme", company=a)
    with acting_as(chefin):
        ticket_a = Ticket.objects.create(user=chefin, title="Drucker bei BIT-TAG", organization=acme, company=a)
        ticket_b = Ticket.objects.create(user=chefin, title="Motorrad bei OpenMoto", organization=acme, company=b)
    projekt_a = Project.objects.create(user=chefin, name="Webseite", organization=acme, portal_visible=True, company=a)
    projekt_b = Project.objects.create(user=chefin, name="Werkstatt", organization=acme, portal_visible=True, company=b)
    Service.objects.create(user=chefin, organization=acme, title="Hosting A", company=a, invoice_numbers=["RE-A"])
    Service.objects.create(user=chefin, organization=acme, title="Inspektion B", company=b, invoice_numbers=["RE-B"])
    # Stufe 5: derselbe Customer „Acme“ kauft bei beiden Companies in ERPNext - je Rechnung das Unternehmen ihrer Company.
    for number, company, erp_company in (("RE-A", a, "BIT-TAG GmbH"), ("RE-B", b, "OpenMoto GmbH"),
                                         ("RE-X", a, "BIT-TAG GmbH")):
        Invoice.objects.create(name=number, organization=acme, customer="Acme", docstatus=1, status="Unpaid",
                               company=company, erp_company=erp_company, posting_date=date(2026, 10, 1),
                               grand_total=Decimal("10"), outstanding_amount=Decimal("10"))
    kunde_a = create_portal_user(username="kunde-a", email="k@acme.example", password=PASSWORD, module="kundenportal",
                                 subject=str(acme.id), company=a, first_name="Kai")
    kunde_b = create_portal_user(username="kunde-b", email="k@acme.example", password=PASSWORD, module="kundenportal",
                                 subject=str(acme.id), company=b, first_name="Kai")
    # Je der Erste seiner Organisation in seinem Unternehmen - also je Portal-Admin.
    from .access import access_of

    assert access_of(kunde_a.portal_account).admin and access_of(kunde_b.portal_account).admin
    return {"a": a, "b": b, "acme": acme, "chefin": chefin, "ben": ben, "ticket_a": ticket_a, "ticket_b": ticket_b,
            "projekt_a": projekt_a, "projekt_b": projekt_b, "kunde_a": kunde_a, "kunde_b": kunde_b}


def login(username, host=None) -> Client:
    client = Client(HTTP_HOST=host) if host else Client()
    response = post(client, "/api/auth/login", {"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.content
    return client


def titles(response, key):
    assert response.status_code == 200, response.content
    return sorted(row.get("title") or row.get("name") or row.get("number") for row in response.json()[key])


# --- Was ein Zugang sieht -----------------------------------------------------------------------


def test_zugang_sieht_nur_sein_unternehmen(welt):
    a, b = login("kunde-a"), login("kunde-b")
    assert titles(a.get("/api/portal/tickets"), "tickets") == ["Drucker bei BIT-TAG"]
    assert titles(b.get("/api/portal/tickets"), "tickets") == ["Motorrad bei OpenMoto"]
    assert titles(a.get("/api/portal/projects"), "projects") == ["Webseite"]
    assert titles(b.get("/api/portal/projects"), "projects") == ["Werkstatt"]
    assert titles(a.get("/api/portal/services"), "services") == ["Hosting A"]
    assert titles(b.get("/api/portal/services"), "services") == ["Inspektion B"]


def test_fremdes_anliegen_und_projekt_gibt_es_nicht(welt):
    b = login("kunde-b")
    ticket_a, projekt_a = welt["ticket_a"].id, welt["projekt_a"].id
    assert b.get(f"/api/portal/tickets/{ticket_a}").status_code == 404
    assert post(b, f"/api/portal/tickets/{ticket_a}/replies", {"body": "hallo"}).status_code == 404
    assert post(b, f"/api/portal/tickets/{ticket_a}/resolve").status_code == 404
    assert post(b, f"/api/portal/tickets/{ticket_a}/cancel").status_code == 404
    assert b.get(f"/api/portal/projects/{projekt_a}").status_code == 404
    # Ein Anliegen im Projekt des anderen Unternehmens anlegen geht nicht.
    response = post(b, "/api/portal/tickets", {"title": "Schmuggel", "project_id": str(projekt_a)})
    assert response.status_code == 400
    assert not apps.get_model("tickets", "Ticket").objects.filter(title="Schmuggel").exists()


def test_neues_anliegen_gehoert_dem_unternehmen_des_zugangs(welt):
    b = login("kunde-b")
    response = post(b, "/api/portal/tickets", {"title": "Bremsen quietschen"})
    assert response.status_code == 200, response.content
    ticket = apps.get_model("tickets", "Ticket").objects.get(title="Bremsen quietschen")
    assert ticket.company_id == welt["b"].pk
    assert titles(login("kunde-a").get("/api/portal/tickets"), "tickets") == ["Drucker bei BIT-TAG"]


def test_rechnungen_nur_aus_der_company_des_unternehmens(welt):
    """
    Stufe 5: „alle“ heisst alle der Organisation in der Company des eigenen Unternehmens - auch bei
    gemeinsamem Customer sieht der Zugang von B keine Rechnung der Company von A, nicht einmal, wenn
    eine Leistung von B ihre Nummer traegt.
    """
    PortalAccess = apps.get_model("kundenportal", "PortalAccess")
    PortalAccess.objects.filter(account__user__username__in=["kunde-a", "kunde-b"]).update(invoices="all")
    assert titles(login("kunde-a").get("/api/portal/invoices"), "invoices") == ["RE-A", "RE-X"]
    b = login("kunde-b")
    assert titles(b.get("/api/portal/invoices"), "invoices") == ["RE-B"]
    assert b.get("/api/portal/invoices/RE-A/pdf").status_code == 404
    # „Rechnungen ihrer Projekte“ mit einer fremden Nummer an der eigenen Leistung: trotzdem nicht.
    Service = apps.get_model("leistungen", "Service")
    Service.objects.filter(title="Inspektion B").update(invoice_numbers=["RE-B", "RE-A"])
    PortalAccess.objects.filter(account__user__username="kunde-b").update(invoices="projects")
    assert titles(b.get("/api/portal/invoices"), "invoices") == ["RE-B"]
    assert b.get("/api/portal/invoices/RE-A/pdf").status_code == 404


def test_ansprechpartner_je_unternehmen(welt):
    PortalContact.objects.create(company=welt["a"], name="Anna von BIT-TAG", active=True)
    PortalContact.objects.create(company=welt["b"], name="Otto von OpenMoto", active=True)
    assert login("kunde-a").get("/api/portal/contact").json()["contact"]["name"] == "Anna von BIT-TAG"
    assert login("kunde-b").get("/api/portal/contact").json()["contact"]["name"] == "Otto von OpenMoto"


def test_portal_admin_verwaltet_nur_die_zugaenge_seines_unternehmens(welt):
    # Beide sind die ersten ihrer Organisation in ihrem Unternehmen - also je Portal-Admin.
    a = login("kunde-a")
    response = a.get("/api/portal/accounts")
    assert response.status_code == 200
    assert [x["id"] for x in response.json()["accounts"]] == [welt["kunde_a"].pk]
    assert a.delete(f"/api/portal/accounts/{welt['kunde_b'].pk}").status_code == 404
    assert post(a, f"/api/portal/accounts/{welt['kunde_b'].pk}/invite").status_code in (403, 404)


# --- Anmeldung, Einladung, Mails ----------------------------------------------------------------


def test_anmelden_nur_im_eigenen_portal(welt):
    assert login("kunde-a", HOST_A)
    assert login("kunde-a")  # die Adresse der WebSuite selbst gehört keinem Unternehmen
    client = Client(HTTP_HOST=HOST_B)
    response = post(client, "/api/auth/login", {"username": "kunde-a", "password": PASSWORD})
    assert response.status_code == 401
    # Das Team meldet sich überall an.
    assert login("chefin", HOST_B)
    # Der Anmeldelink von A gilt nicht im Portal von B.
    secret = issue_login_link(welt["kunde_a"])
    assert post(Client(HTTP_HOST=HOST_B), "/api/auth/link", {"secret": secret}).status_code == 401
    assert post(Client(HTTP_HOST=HOST_A), "/api/auth/link", {"secret": secret}).status_code == 200


def test_einladung_von_a_gilt_nicht_fuer_b(welt):
    from . import invitations

    _, secret = invitations.create(organization_id=str(welt["acme"].id), company=welt["a"], email="neu@acme.example")
    body = {"secret": secret, "email": "neu@acme.example", "first_name": "Neu", "password": "Ein-Neues-Passwort-42",
            "password2": "Ein-Neues-Passwort-42"}
    assert post(Client(HTTP_HOST=HOST_B), "/api/kundenportal/register/check", {"secret": secret}).status_code == 400
    assert post(Client(HTTP_HOST=HOST_B), "/api/kundenportal/register", body).status_code == 400
    check = post(Client(HTTP_HOST=HOST_A), "/api/kundenportal/register/check", {"secret": secret})
    assert check.status_code == 200 and check.json()["company"]["name"] == welt["a"].name
    client = Client(HTTP_HOST=HOST_A)
    assert post(client, "/api/kundenportal/register", body).status_code == 200
    user = get_user_model().objects.get(email="neu@acme.example")
    assert str(user.portal_account.company_id) == str(welt["a"].pk)
    # Der neue Zugang sieht nur BIT-TAG.
    assert titles(client.get("/api/portal/tickets"), "tickets") == ["Drucker bei BIT-TAG"]


def test_team_legt_zugang_im_gewaehlten_unternehmen_an_mit_link_unter_dessen_adresse(welt):
    client = Client()
    assert client.login(username="chefin", password=PASSWORD)
    fresh(client)
    response = post(client, "/api/kundenportal/accounts", {"organization_id": str(welt["acme"].id), "username": "neu-b",
                                                           "email": "n@acme.example", "company_id": str(welt["b"].pk)})
    assert response.status_code == 200, response.content
    assert response.json()["link"].startswith(f"https://{HOST_B}/login/link#")
    user = get_user_model().objects.get(username="neu-b")
    assert user.portal_account.company_id == welt["b"].pk
    # Der Erste seiner Organisation bei OpenMoto ist schon `kunde-b` - also kein Admin.
    assert not user.portal_account.kundenportal_access.admin
    # Ein Unternehmen, das es nicht gibt, gibt es nicht.
    response = post(client, "/api/kundenportal/accounts", {"organization_id": str(welt["acme"].id), "username": "x",
                                                           "company_id": "00000000-0000-0000-0000-000000000000"})
    assert response.status_code == 404


def test_team_sieht_nur_zugaenge_des_gewaehlten_unternehmens(welt):
    client = Client()
    assert client.login(username="chefin", password=PASSWORD)
    url = f"/api/kundenportal/accounts?organization_id={welt['acme'].id}"
    assert {a["username"] for a in client.get(url).json()["accounts"]} == {"kunde-a", "kunde-b"}
    assert client.put("/api/companies/active", data=json.dumps({"company": str(welt["a"].pk)}),
                      content_type="application/json").status_code == 200
    assert {a["username"] for a in client.get(url).json()["accounts"]} == {"kunde-a"}
    assert client.delete(f"/api/kundenportal/accounts/{welt['kunde_b'].pk}").status_code == 404


def test_mail_an_kunden_mit_link_und_absender_des_unternehmens(welt, django_capture_on_commit_callbacks):
    Event = apps.get_model("tickets", "TicketEvent")
    with django_capture_on_commit_callbacks(execute=True), acting_as(welt["chefin"]):
        Event.objects.create(ticket=welt["ticket_b"], user=welt["chefin"], kind="comment", body="Ist repariert",
                             public=True)
    to_customers = [m for m in mail.outbox if m.to == ["k@acme.example"]]
    assert len(to_customers) == 1, [m.to for m in mail.outbox]
    message = to_customers[0]
    assert message.from_email == "OpenMoto <hallo@openmoto.example>"
    assert f"https://{HOST_B}/kundenportal/ticket/{welt['ticket_b'].id}" in message.body
    assert HOST_A not in message.body and "OpenMoto" in message.body


def test_anmeldelink_per_mail_von_dem_unternehmen(welt):
    from core.backend.accounts.password_reset import send_login_link, send_password_link

    assert send_login_link(welt["kunde_b"], "https://x/login/link#y")
    assert mail.outbox[-1].from_email == "OpenMoto <hallo@openmoto.example>" and "OpenMoto" in mail.outbox[-1].subject
    welt["kunde_b"].set_password(PASSWORD)
    welt["kunde_b"].save()
    assert send_password_link(welt["kunde_b"])
    assert f"https://{HOST_B}/passwort?" in mail.outbox[-1].body


# --- Aussehen und Logo --------------------------------------------------------------------------


def test_aussehen_nach_adresse_und_zugang(welt):
    look = Client(HTTP_HOST=HOST_B).get("/api/brand").json()["portal"]
    assert look == {"name": "OpenMoto", "color": "#0a7f5a", "logo": None}
    assert Client().get("/api/brand").json()["portal"] is None
    # Angemeldet: das Unternehmen des Zugangs, gleich unter welcher Adresse.
    assert login("kunde-b").get("/api/brand").json()["portal"]["name"] == "OpenMoto"
    # Das Team sieht die WebSuite, wie sie ist.
    team = Client(HTTP_HOST=HOST_B)
    assert team.login(username="chefin", password=PASSWORD)
    assert team.get("/api/brand").json()["portal"] is None


def test_logo_nur_bilder_nur_admins_nie_als_seite(welt):
    url = f"/api/companies/admin/{welt['b'].pk}/logo"
    ben = Client()
    assert ben.login(username="ben", password=PASSWORD)
    assert ben.post(url, {"file": _upload("logo.png", PNG)}).status_code == 403
    admin = Client()
    assert admin.login(username="chefin", password=PASSWORD)
    assert admin.post(url, {"file": _upload("logo.svg", SVG)}).status_code == 400
    assert admin.post(url, {"file": _upload("logo.png", b"<html><script>x</script>" + PNG)}).status_code == 400
    response = admin.post(url, {"file": _upload("logo.png", PNG)})
    assert response.status_code == 200, response.content
    logo = response.json()["logo"]
    assert logo.startswith(f"/api/brand/company/{welt['b'].pk}?v=")
    served = Client().get(logo)
    assert served.status_code == 200 and served["Content-Type"] == "image/png"
    assert served["X-Content-Type-Options"] == "nosniff" and served["Content-Security-Policy"] == "sandbox"
    assert Client(HTTP_HOST=HOST_B).get("/api/brand").json()["portal"]["logo"] == logo
    assert admin.delete(url).status_code == 200
    assert Client().get(logo).status_code == 404


def test_einstellungen_des_logos_nicht_mit_schluessel(welt):
    from core.backend.platform.access import session_only_paths

    assert any(f"/api/companies/admin/{welt['b'].pk}/logo".startswith(p) for p in session_only_paths())


def _upload(name, content):
    from django.core.files.uploadedfile import SimpleUploadedFile

    return SimpleUploadedFile(name, content, content_type="image/png")


def test_ein_unternehmen_kein_eigenes_aussehen(db, settings):
    from core.backend.platform.portal_brand import look, mail_label, portal_base

    settings.MODULSTACK_PUBLIC_URL = "https://websuite.example"
    only = first_company()
    assert look(only) is None
    assert mail_label(only) == (getattr(settings.PRODUCT, "label", "") or "modulstack.app")
    assert portal_base(only) == "https://websuite.example"


def test_kundenansicht_nur_fuer_organisationen_des_unternehmens(welt, monkeypatch):
    """Bei getrennter Kundenkartei zeigt die Kundenansicht nur Organisationen des Unternehmens, in dem man arbeitet."""
    import modules.crm.public as crm_public

    Organization = apps.get_model("crm", "Organization")
    monkeypatch.setattr(crm_public._states, "shared", lambda: False)  # getrennte Kundenkartei
    nur_b = Organization.objects.create(user=welt["chefin"], name="Nur bei B", company=welt["b"])
    chefin = login("chefin")
    assert client_put(chefin, "/api/companies/active", {"company": str(welt["a"].pk)}).status_code == 200
    response = post(chefin, "/api/kundenportal/preview", {"organization_id": str(nur_b.id)})
    assert response.status_code == 400
    assert post(chefin, "/api/kundenportal/preview", {"organization_id": str(welt["acme"].id)}).status_code == 200
    # Wechselt das Konto danach das Unternehmen, passt die laufende Vorschau nicht mehr.
    assert client_put(chefin, "/api/companies/active", {"company": str(welt["b"].pk)}).status_code == 200
    assert chefin.get("/api/portal/me").status_code in (403, 404)


def client_put(client, url, body):
    return client.put(url, data=json.dumps(body), content_type="application/json")
