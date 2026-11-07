"""Rechnungen im Portal: nur fuer Portal-Konten, nur die eigene Organisation, PDF als Datei, aus heisst aus."""

import json
from datetime import date
from decimal import Decimal

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.platform.portal import create_portal_user

from . import api

PASSWORD = "ein-langes-Passwort-17"


@pytest.fixture
def welt(db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    admin = get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)
    Organization = apps.get_model("crm", "Organization")
    Invoice = apps.get_model("erpnext", "Invoice")
    acme, fremd = Organization.objects.create(user=admin, name="Acme"), Organization.objects.create(user=admin, name="Fremd")
    Invoice.objects.create(name="RE-1", organization=acme, customer="Acme", docstatus=1, status="Unpaid",
                           posting_date=date(2026, 10, 1), grand_total=Decimal("119.00"), outstanding_amount=Decimal("119.00"))
    Invoice.objects.create(name="RE-9", organization=fremd, customer="Fremd", docstatus=1, status="Paid",
                           posting_date=date(2026, 10, 2), grand_total=Decimal("50.00"))
    create_portal_user(username="kunde", email="k@acme.de", password=PASSWORD, module="kundenportal", subject=str(acme.id))
    return {"acme": acme, "fremd": fremd}


@pytest.fixture
def kunde(client, welt):
    response = client.post("/api/auth/login", data=json.dumps({"username": "kunde", "password": PASSWORD}),
                           content_type="application/json")
    assert response.status_code == 200, response.content
    return client


def test_nur_die_eigenen(kunde):
    assert [i["number"] for i in kunde.get("/api/portal/invoices").json()["invoices"]] == ["RE-1"]


def test_pdf_als_datei_in_der_sandbox(kunde, monkeypatch):
    asked = []

    def pdf(organization_id, number, *, company_id):
        asked.append(number)
        return b"%PDF-1.7 Rechnung"

    monkeypatch.setattr(api, "customer_invoice_pdf", pdf)
    response = kunde.get("/api/portal/invoices/RE-1/pdf?download=true")
    assert response.status_code == 200 and response["Content-Type"] == "application/pdf"
    assert response["X-Content-Type-Options"] == "nosniff" and response["Content-Security-Policy"] == "sandbox"
    assert response["Content-Disposition"] == 'attachment; filename="RE-1.pdf"'


def test_fremde_rechnung_gibt_es_nicht(kunde):
    # Echte Pruefung ueber `modules/erpnext/public/` - ERPNext wird dabei nicht gefragt.
    assert kunde.get("/api/portal/invoices/RE-9/pdf").status_code == 404


def test_nicht_fuer_das_team(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    assert client.get("/api/portal/invoices").status_code in (401, 403)


def test_aus_heisst_aus(kunde, settings):
    from core.backend.registry.state import ModuleState, write_state

    write_state(settings.DATA_DIR, ModuleState(("crm", "tickets", "kundenportal", "erpnext"), frozenset({"kundenportal.rechnungen"})))
    assert kunde.get("/api/portal/invoices").status_code == 404
    write_state(settings.DATA_DIR, ModuleState(("crm", "tickets", "kundenportal", "erpnext"), frozenset({"erpnext"})))
    assert kunde.get("/api/portal/invoices").status_code == 404  # ohne Buchhaltung ruht sie


# --- Eigene Seite „Rechnungen“ (Einstellung fuer Admins) ------------------------


def put(client, body):
    return client.put("/api/kundenportal-rechnungen/settings", data=json.dumps(body), content_type="application/json")


def test_eigene_seite_ist_aus(kunde):
    assert kunde.get("/api/portal/invoices/settings").json() == {"own_page": False}


def test_admin_stellt_ein_und_das_portal_liest(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    assert client.get("/api/kundenportal-rechnungen/settings").json() == {"own_page": False}
    response = put(client, {"own_page": True})
    assert response.status_code == 200 and response.json() == {"own_page": True}
    assert put(client, {"own_page": "ja"}).status_code == 400
    client.logout()
    response = client.post("/api/auth/login", data=json.dumps({"username": "kunde", "password": PASSWORD}),
                           content_type="application/json")
    assert response.status_code == 200
    assert client.get("/api/portal/invoices/settings").json() == {"own_page": True}


def test_nur_admins_stellen_ein(client, welt):
    get_user_model().objects.create_user("anna", password=PASSWORD)
    assert client.login(username="anna", password=PASSWORD)
    assert client.get("/api/kundenportal-rechnungen/settings").status_code == 403
    assert put(client, {"own_page": True}).status_code == 403
    assert client.get("/api/portal/invoices/settings").status_code in (401, 403)  # nur Portal-Konten


def test_kunde_stellt_nicht_ein(kunde):
    assert put(kunde, {"own_page": True}).status_code in (401, 403, 404)
    assert kunde.get("/api/portal/invoices/settings").json() == {"own_page": False}


def test_aus_heisst_aus_auch_die_einstellung(client, welt, settings):
    from core.backend.registry.state import ModuleState, write_state

    assert client.login(username="chefin", password=PASSWORD)
    write_state(settings.DATA_DIR, ModuleState(("crm", "tickets", "kundenportal", "erpnext"), frozenset({"kundenportal.rechnungen"})))
    assert client.get("/api/kundenportal-rechnungen/settings").status_code == 404
    assert put(client, {"own_page": True}).status_code == 404
    assert client.get("/api/portal/invoices/settings").status_code == 404


def test_pdf_mit_bremse(kunde, monkeypatch):
    """Runde Kunden-Portal 30.10.2026: jedes PDF erzeugt ERPNext frisch - je Zugang gebremst wie andere Downloads."""
    from . import api

    asked = []
    monkeypatch.setattr(api, "customer_invoice_pdf", lambda organization_id, number, *, company_id: asked.append(number) or b"%PDF-1.7")
    monkeypatch.setattr(api, "PDFS_PER_MINUTE", 2)
    assert [kunde.get("/api/portal/invoices/RE-1/pdf").status_code for _ in range(3)] == [200, 200, 429]
    assert len(asked) == 2  # ERPNext wurde fuer die dritte gar nicht gefragt
