"""
Leistungstest der Rechnungen im Portal (Core 1.3.8, Kunden-Portal 1.0): die Organisation von `kunde-demo`
bekommt 1 000 gebuchte Rechnungen (und Entwürfe, die kein Kunde sieht) im Zwischenspeicher der
Buchhaltung - nur bei `npm run leistung` (Faktor über 1). Ziel aus dem Plan für 1.0: blättert flüssig.

Gemessen wird aus Sicht von `kunde-demo` (alle Rechnungen) und `it-demo` (nur Rechnungen seiner Projekte -
die Nummern kommen über `register_invoice_source` aus den Leistungen).
"""

from __future__ import annotations

#: So viele gebuchte Rechnungen bekommt die Organisation von `kunde-demo` im Leistungstest.
BULK_INVOICES = 1000
#: Dazu Entwürfe - sie liegen in der Tabelle, aber nie im Portal.
BULK_DRAFTS = 50
#: Die Zugaenge der Demo des Portals (`kundenportal_demo`: `USERNAME`, `IT_USERNAME`) - die Erweiterung
#: importiert nur `public/` ihres Moduls.
USERNAME, IT_USERNAME = "kunde-demo", "it-demo"


def _account(username):
    from core.backend.platform.models import PortalAccount

    return PortalAccount.objects.select_related("user").filter(module="kundenportal", user__username=username).first()


def _customer(context):
    account = _account(USERNAME)
    return account.user if account else None


def _it(context):
    account = _account(IT_USERNAME)
    return account.user if account else None


def create(context) -> dict:
    """Nur im Leistungstest (Faktor über 1) die Masse - die Demo selbst legt `erpnext_demo` an (über `kundenportal_demo`)."""
    from core.backend.i18n import tr_later
    from modules.erpnext.public import load_test_invoices

    account = _account(USERNAME)
    if getattr(context, "scale", 1) <= 1 or account is None:
        return {"summary": ""}
    count = load_test_invoices(account.subject, company_id=account.company_id, count=BULK_INVOICES,
                               drafts=BULK_DRAFTS, rng=context.random("kundenportal.rechnungen"))
    return {"summary": tr_later("{count} Rechnungen", count=count)}


def clear(context) -> None:
    """Nur die Masse des Leistungstests - die Einstellung der Erweiterung bleibt."""
    from modules.erpnext.public import remove_load_test_invoices

    remove_load_test_invoices()


CHECKS = [
    {"name": "kundenportal.rechnungen", "label": "Portal: alle Rechnungen der Organisation",
     "path": "/api/portal/invoices", "user": _customer, "max_ms": 1500, "max_queries": 20},
    {"name": "kundenportal.rechnungen.projekte", "label": "Portal: Rechnungen der eigenen Projekte",
     "path": "/api/portal/invoices", "user": _it, "max_ms": 1500, "max_queries": 25},
]
