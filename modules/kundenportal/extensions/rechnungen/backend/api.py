"""
Rechnungen im Kunden-Portal (Kunden-Portal 0.4).

Jede Anfrage holt zuerst Organisation und Rechte des Zugangs (`portal_scope`) und reicht die
Organisation an `modules/erpnext/public/` weiter, das nur gebuchte Rechnungen dieser Organisation
herausgibt - und nur aus der Company des Unternehmens des Zugangs (`scope.company_id`, Core 1.3.5
Stufe 5). Davon sieht der Zugang keine, die seiner Projekte (an Leistungen, die er sieht) oder alle
(0.5). Eine fremde oder nicht erlaubte Nummer oder ein Entwurf ergibt 404. Das PDF geht als Datei mit `nosniff` hinaus, nie als Seite.

Zwei Router:

- `router` (`/api/portal/invoices`) - fuer Portal-Konten: die Rechnungen, ihr PDF und ob es die
  eigene Seite „Rechnungen“ gibt (`/settings`, nur lesen)
- `team_router` (`/api/kundenportal-rechnungen`) - fuer Admins des Teams: diese Einstellung
  lesen und stellen (in den Einstellungen des CRM, Platz `kundenportal.settings`)
"""

from django.http import HttpResponse
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from modules.erpnext.public import InvoiceNotFound, InvoiceUnavailable, customer_invoice_pdf, customer_invoices
from modules.kundenportal.public import limit_downloads, portal_scope
from core.backend.i18n import tr

from .models import InvoicePortalSettings

router = Router(auth=django_auth)
team_router = Router(auth=django_auth)

#: Was das Team in der Kundenansicht braucht, um dieselben Rechnungen zu sehen - wie in `modules/erpnext/`.
SEES = {"preview_modules": ("erpnext",), "preview_rights": ("erpnext.invoices",)}


def settings_out(settings: InvoicePortalSettings) -> dict:
    return {"own_page": settings.own_page}


# --- Team (Admins) --------------------------------------------------------------


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Die Rechnungen im Portal stellt nur ein Administrator ein."))


@team_router.get("/settings")
def team_settings(request):
    require_admin(request)
    return settings_out(InvoicePortalSettings.load())


@team_router.put("/settings")
def put_team_settings(request, body: dict = Body(...)):
    require_admin(request)
    own_page = body.get("own_page")
    if not isinstance(own_page, bool):
        raise HttpError(400, tr("„own_page“ muss wahr oder falsch sein."))
    settings = InvoicePortalSettings.load()
    settings.own_page = own_page
    settings.save(update_fields=["own_page"])
    return settings_out(settings)


# --- Portal ---------------------------------------------------------------------


@router.get("/settings")
def portal_settings(request):
    """Ob es die eigene Seite „Rechnungen“ gibt - nur fuer Portal-Konten, wie die Rechnungen selbst."""
    portal_scope(request, **SEES)
    return settings_out(InvoicePortalSettings.load())


def summary(scope) -> str:
    """Die Rechnungen in Worten fuer die KI im Portal (`register_portal_summary`) - nur, wenn der Zugang sie sieht."""
    wanted = scope.invoice_filter()
    if wanted is not None and not wanted:
        return ""
    lines = []
    for invoice in [i for i in customer_invoices(scope.organization_id, company_id=scope.company_id) if wanted is None or i["number"] in wanted][:30]:
        parts = [invoice["number"], tr("vom {date}", date=invoice["posting_date"] or "-"),
                 f"{invoice['grand_total']} {invoice['currency']}", tr("Stand: {status}", status=invoice["status"])]
        if invoice.get("due_date"):
            parts.append(tr("fällig am {date}", date=invoice["due_date"]))
        if invoice["outstanding_amount"] not in ("0", "0.0", "0.00"):
            parts.append(tr("offen: {amount} {currency}", amount=invoice["outstanding_amount"], currency=invoice["currency"]))
        lines.append("- " + ", ".join(parts))
    return "\n".join(lines)


def export_part(scope) -> dict:
    """Die Rechnungen, die der Zugang sieht, für „Eigene Daten mitnehmen“ (Kunden-Portal 1.0) - als Liste, ohne PDF."""
    import json

    wanted = scope.invoice_filter()
    if wanted is not None and not wanted:
        return {}
    found = [i for i in customer_invoices(scope.organization_id, company_id=scope.company_id)
             if wanted is None or i["number"] in wanted]
    return {"rechnungen.json": json.dumps(found, ensure_ascii=False, indent=2, default=str).encode()} if found else {}


@router.get("")
def invoices(request):
    """Die gebuchten Rechnungen der eigenen Organisation, neueste zuerst - die dieser Zugang sehen darf."""
    scope = portal_scope(request, **SEES)
    wanted = scope.invoice_filter()
    if wanted is not None and not wanted:
        return {"invoices": []}
    return {"invoices": [i for i in customer_invoices(scope.organization_id, company_id=scope.company_id) if wanted is None or i["number"] in wanted]}


#: Jedes PDF erzeugt ERPNext frisch (bis 30 s) - so viele je Zugang und Minute, dazu die Grenze aller Downloads.
PDFS_PER_MINUTE = 10


def _limit_pdfs(request) -> None:
    from datetime import timedelta

    from core.backend.accounts import throttle

    limit_downloads(request)
    if throttle.too_often(f"kundenportal-invoice-pdf:{request.user.pk}", PDFS_PER_MINUTE, timedelta(minutes=1)):
        raise HttpError(429, tr("Zu viele Rechnungen in kurzer Zeit - bitte einen Moment warten."))


@router.get("/{number}/pdf")
def invoice_pdf(request, number: str, download: bool = False):
    scope = portal_scope(request, **SEES)
    _limit_pdfs(request)
    try:
        if not scope.allows_invoice(number):
            raise InvoiceNotFound(number)
        content = customer_invoice_pdf(scope.organization_id, number, company_id=scope.company_id)
    except InvoiceNotFound as error:
        raise HttpError(404, tr("Diese Rechnung gibt es nicht.")) from error
    except InvoiceUnavailable as error:
        raise HttpError(503, str(error)) from error
    response = HttpResponse(content, content_type="application/pdf")
    safe = "".join(c for c in number if c.isalnum() or c in "-_.") or "rechnung"
    response["Content-Disposition"] = f'{"attachment" if download else "inline"}; filename="{safe}.pdf"'
    response["X-Content-Type-Options"] = "nosniff"
    # Wie die Anhaenge der Tickets: auch ein PDF laeuft in einer Sandbox, ohne Zugriff auf die Seite.
    response["Content-Security-Policy"] = "sandbox"
    return response
