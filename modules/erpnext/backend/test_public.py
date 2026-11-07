"""`modules/erpnext/public/` fuers Kunden-Portal: nur gebuchte Rechnungen der Organisation, nur echte PDFs."""

from datetime import date
from decimal import Decimal

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from modules.erpnext.backend import sync
from modules.erpnext.backend.client import ErpError
from modules.erpnext.backend.models import Invoice
from modules.erpnext.public import InvoiceNotFound, InvoiceUnavailable, customer_invoice_pdf, customer_invoices


@pytest.fixture
def welt(db):
    admin = get_user_model().objects.create_user("chefin", password="x", is_staff=True)
    Organization = apps.get_model("crm", "Organization")
    acme, fremd = Organization.objects.create(user=admin, name="Acme"), Organization.objects.create(user=admin, name="Fremd")
    for name, org, docstatus, status in (("RE-1", acme, 1, "Paid"), ("RE-2", acme, 1, "Overdue"),
                                        ("RE-3", acme, 0, "Draft"), ("RE-4", acme, 2, "Cancelled"),
                                        ("RE-9", fremd, 1, "Unpaid")):
        Invoice.objects.create(name=name, organization=org, customer=org.name, docstatus=docstatus, status=status,
                               posting_date=date(2026, 10, int(name[-1])), grand_total=Decimal("119.00"),
                               outstanding_amount=Decimal("0" if status == "Paid" else "119.00"))
    from core.backend.database.companies import first_company

    return {"acme": acme, "fremd": fremd, "company": str(first_company().pk)}


class Erp:
    def __init__(self, content=b"%PDF-1.7 ...", error=None):
        self.content, self.error, self.asked = content, error, []

    def pdf(self, doctype, name):
        self.asked.append((doctype, name))
        if self.error:
            raise self.error
        return self.content


def test_nur_gebuchte_der_eigenen_organisation(welt):
    assert [i["number"] for i in customer_invoices(welt["acme"].id, company_id=welt["company"])] == ["RE-2", "RE-1"]
    assert customer_invoices("", company_id=welt["company"]) == [] and customer_invoices("keine-uuid", company_id=welt["company"]) == []
    # Ohne Unternehmen keine (Stufe 5).
    assert customer_invoices(welt["acme"].id, company_id="") == []
    assert set(customer_invoices(welt["acme"].id, company_id=welt["company"])[0]) == {"number", "posting_date", "due_date", "grand_total",
                                                          "outstanding_amount", "currency", "status"}


def test_pdf_nur_eigene_und_gebuchte(welt, monkeypatch):
    erp = Erp()
    monkeypatch.setattr(sync, "client", lambda: erp)
    assert customer_invoice_pdf(welt["acme"].id, "RE-1", company_id=welt["company"]).startswith(b"%PDF-")
    for fremde in ("RE-9", "RE-3", "RE-4", "gibt-es-nicht"):
        with pytest.raises(InvoiceNotFound):
            customer_invoice_pdf(welt["acme"].id, fremde, company_id=welt["company"])
    assert erp.asked == [("Sales Invoice", "RE-1")]  # nach fremden wurde ERPNext gar nicht gefragt


def test_keine_fehlerseite_als_pdf(welt, monkeypatch):
    monkeypatch.setattr(sync, "client", lambda: Erp(content=b"<html><script>alert(1)</script>"))
    with pytest.raises(InvoiceUnavailable):
        customer_invoice_pdf(welt["acme"].id, "RE-1", company_id=welt["company"])
    monkeypatch.setattr(sync, "client", lambda: Erp(error=ErpError("Frappe: interner Pfad /home/frappe/…")))
    with pytest.raises(InvoiceUnavailable) as raised:
        customer_invoice_pdf(welt["acme"].id, "RE-1", company_id=welt["company"])
    assert "frappe" not in str(raised.value).lower()


def test_nur_aus_der_company_des_unternehmens(welt, monkeypatch):
    """Stufe 5: derselbe Kunde bei zwei Companies - jedes Unternehmen sieht nur die Rechnungen seiner."""
    from core.backend.platform.models import Company

    b = Company.objects.create(name="OpenMoto", short="OM", position=1)
    Invoice.objects.create(name="OM-1", organization=welt["acme"], customer="Acme", docstatus=1, status="Unpaid",
                           company=b, erp_company="OpenMoto GmbH", posting_date=date(2026, 10, 5))
    assert [i["number"] for i in customer_invoices(welt["acme"].id, company_id=str(b.pk))] == ["OM-1"]
    assert "OM-1" not in [i["number"] for i in customer_invoices(welt["acme"].id, company_id=welt["company"])]
    erp = Erp()
    monkeypatch.setattr(sync, "client", lambda: erp)
    with pytest.raises(InvoiceNotFound):
        customer_invoice_pdf(welt["acme"].id, "OM-1", company_id=welt["company"])
    with pytest.raises(InvoiceNotFound):
        customer_invoice_pdf(welt["acme"].id, "RE-1", company_id=str(b.pk))
    assert erp.asked == []


def test_masse_fuer_den_leistungstest(welt, settings):
    """`load_test_invoices` (Kunden-Portal 1.0): nur auf einer Demo; Entwuerfe sieht kein Kunde; weg raeumt nur die Masse."""
    from core.backend.platform.demo import DemoRefused
    from modules.erpnext.public import load_test_invoices, remove_load_test_invoices

    with pytest.raises(DemoRefused):
        load_test_invoices(welt["acme"].id, company_id=welt["company"], count=3)
    settings.DEMO = True
    assert load_test_invoices(welt["acme"].id, company_id=welt["company"], count=30, drafts=5) == 30
    numbers = [i["number"] for i in customer_invoices(welt["acme"].id, company_id=welt["company"])]
    assert len(numbers) == 32 and "RE-2" in numbers  # 30 dazu, die zwei gebuchten von vorher
    assert customer_invoices(welt["fremd"].id, company_id=welt["company"])[0]["number"] == "RE-9"
    assert remove_load_test_invoices() == 35
    assert Invoice.objects.count() == 5
