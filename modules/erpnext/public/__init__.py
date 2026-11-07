"""
Die oeffentliche Schnittstelle der Buchhaltung fuer Python - fuer das Kunden-Portal
(Erweiterung `kundenportal.rechnungen`, Kunden-Portal 0.4).

Alles hier nimmt die Organisation des Kunden **und** das Unternehmen seines Zugangs mit (Core 1.3.5,
Stufe 5: Rechnungen nur aus der Company dieses Unternehmens in ERPNext - auch wenn derselbe Customer
bei zwei Companies kauft) und gibt nur heraus, was dazu gehoert und ein Kunde lesen darf: **gebuchte** Rechnungen (keine Entwuerfe, keine stornierten) mit Nummer, Datum,
Faelligkeit, Betrag, offenem Betrag und Stand - aus dem Zwischenspeicher, nicht aus ERPNext. Nur
das PDF kommt frisch aus ERPNext. Die Pruefung steht hier und nicht beim Aufrufer, damit sie nicht
vergessen werden kann. Wer hier importiert, braucht `erpnext` in `depends_on`.
"""

import logging

from django.core.exceptions import ValidationError

from modules.erpnext.backend.models import Invoice

log = logging.getLogger(__name__)

__all__ = ["InvoiceNotFound", "InvoiceUnavailable", "customer_invoice_pdf", "customer_invoices", "load_test_invoices",
           "remove_load_test_invoices"]

#: Gebucht (ERPNext `docstatus`): 0 waere ein Entwurf, 2 storniert - beides sieht kein Kunde.
SUBMITTED = 1


class InvoiceNotFound(LookupError):
    """Keine gebuchte Rechnung dieser Organisation mit dieser Nummer - auch wenn es eine anderer gibt."""


class InvoiceUnavailable(RuntimeError):
    """Das PDF ist gerade nicht zu haben (ERPNext nicht erreichbar, nicht eingerichtet) - die Meldung ohne Einzelheiten."""


def _of(organization_id, company_id):
    if not organization_id or not company_id:
        return Invoice.objects.none()
    try:
        return Invoice.objects.filter(organization_id=organization_id, company_id=company_id, docstatus=SUBMITTED)
    except (ValueError, ValidationError):
        return Invoice.objects.none()


def _out(invoice: Invoice) -> dict:
    return {
        "number": invoice.name,
        "posting_date": invoice.posting_date.isoformat() if invoice.posting_date else None,
        "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
        "grand_total": str(invoice.grand_total),
        "outstanding_amount": str(invoice.outstanding_amount),
        "currency": invoice.currency or "EUR",
        # ERPNext nennt ihn: Unpaid, Paid, Overdue, Partly Paid, Return, Credit Note Issued …
        "status": invoice.status,
    }


def customer_invoices(organization_id, *, company_id) -> list[dict]:
    """Die gebuchten Rechnungen der Organisation in diesem Unternehmen, neueste zuerst - ohne Unternehmen keine."""
    try:
        return [_out(i) for i in _of(organization_id, company_id).order_by("-posting_date", "-name")]
    except (ValueError, ValidationError):  # keine gueltige Kennung
        return []


def customer_invoice_pdf(organization_id, number: str, *, company_id) -> bytes:
    """
    Das PDF einer gebuchten Rechnung der Organisation in diesem Unternehmen - sonst `InvoiceNotFound`. Nur echte PDFs
    (`%PDF-` am Anfang): eine Fehlerseite von ERPNext geht nie als Datei an den Kunden.
    """
    from modules.erpnext.backend import sync

    try:
        found = _of(organization_id, company_id).filter(name=str(number)[:140]).exists()
    except (ValueError, ValidationError):
        found = False
    if not found:
        raise InvoiceNotFound(number)
    try:
        content = sync.client().pdf("Sales Invoice", str(number))
    except Exception as error:  # noqa: BLE001 - keine Einzelheiten von ERPNext an den Kunden, nur ins Protokoll
        log.warning("PDF %s fuer das Portal: %s", number, error)
        raise InvoiceUnavailable("Die Rechnung lässt sich gerade nicht laden – bitte später noch einmal.") from error
    if not content.startswith(b"%PDF-"):
        raise InvoiceUnavailable("Die Rechnung lässt sich gerade nicht laden – bitte später noch einmal.")
    return content


#: Nummern der Rechnungen aus dem Leistungstest - nur sie raeumt `remove_load_test_invoices` weg.
LOAD_TEST_PREFIX = "LT-RE-"


def load_test_invoices(organization_id, *, company_id, count: int, drafts: int = 0, rng=None) -> int:
    """
    Masse fuer den Leistungstest (Core 1.3.8): `count` gebuchte Rechnungen und `drafts` Entwuerfe der Organisation im
    Zwischenspeicher - ohne ERPNext und ohne `CustomerLink`, damit der Abgleich sie nicht anfasst. Nur auf einer Demo.
    """
    import random
    from datetime import timedelta
    from decimal import Decimal

    from django.utils import timezone

    from core.backend.platform.demo import require_demo

    require_demo()
    rng = rng or random.Random(0)
    today = timezone.localdate()
    statuses = ("Paid", "Paid", "Paid", "Unpaid", "Overdue", "Partly Paid")
    rows = []
    for index in range(count + drafts):
        posted = today - timedelta(days=rng.randint(0, 1800))
        amount = Decimal(rng.randint(5000, 500000)) / 100
        draft = index >= count
        status = "Draft" if draft else rng.choice(statuses)
        rows.append(Invoice(
            name=f"{LOAD_TEST_PREFIX}{index + 1:05d}", organization_id=organization_id, company_id=company_id,
            customer="Leistungstest", posting_date=posted, due_date=posted + timedelta(days=14), grand_total=amount,
            outstanding_amount=Decimal(0) if status == "Paid" else amount, status=status, docstatus=0 if draft else 1,
            currency="EUR"))
    Invoice.objects.bulk_create(rows, batch_size=500, ignore_conflicts=True)
    return count


def remove_load_test_invoices() -> int:
    """Die Rechnungen aus `load_test_invoices` - sonst nichts."""
    return Invoice.objects.filter(name__startswith=LOAD_TEST_PREFIX).delete()[0]
