"""
`/api/erpnext` - Einstellungen (Admins), Kunden zuordnen, Rechnungen einer Organisation, PDF.

Lesen darf jedes Konto mit dem Recht „Rechnungen sehen“ (`erpnext.invoices`); Einstellungen,
Zuordnen und Anlegen nur ein Administrator.

**Unternehmen** (Buchhaltung 0.1.1, Core 1.3.5 Stufe 5): jede Rechnung gehoert dem Unternehmen ihrer
Company in ERPNext. Gelesen wird nur, was zu den Unternehmen gehoert, die das Konto gerade sieht
(Umschalter oder `X-Company`; unter „Alle“ alle eigenen) - die Organisation nur, wenn das Konto sie
sieht (getrennte Kundenkartei). Fremdes gibt es nicht (404).

`company_router` (`/api/erpnext/companies`): welche Company zu welchem Unternehmen gehoert, und eine
neue in ERPNext anlegen - nur Admins, nur mit Sitzung (`session_only`), frisch angemeldet.
"""

from django.core.exceptions import ValidationError
from django.http import HttpResponse
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.database import companies
from core.backend.registry.rights import require_right
from modules.crm.public import organization_summary, visible_organizations

from . import sync
from .client import ErpError, chosen_connection
from .models import CustomerLink, ErpCompany, ErpSettings, Invoice
from core.backend.i18n import tr

router = Router(auth=django_auth)
company_router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das richtet nur ein Administrator ein."))


def erp_error(error: ErpError):
    return HttpError(502, str(error))


@router.get("/settings")
def get_settings(request):
    require_admin(request)
    settings = ErpSettings.load()
    return {"connection_id": settings.connection_id,
            "last_sync_at": settings.last_sync_at.isoformat() if settings.last_sync_at else None,
            "last_error": settings.last_error, "linked": CustomerLink.objects.count(),
            # Ohne eigene Wahl gilt die Verbindung des Moduls Frappe - ob es eine gibt.
            "configured": sync.configured(settings)}


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    require_admin(request)
    settings = ErpSettings.load()
    if "connection_id" in body:
        connection_id = str(body.get("connection_id") or "").strip()
        if connection_id and chosen_connection(connection_id) is None:
            raise HttpError(400, tr("Diese Verbindung gibt es nicht."))
        settings.connection_id = connection_id
    settings.save()
    return get_settings(request)


@router.get("/customers")
def list_customers(request, organization_id: str = "", organization_name: str = ""):
    """Die Kunden in ERPNext - mit Vorschlag fuer eine Organisation (nach ihrem Namen)."""
    require_admin(request)
    if organization_id and not organization_name:
        organization_name = (organization_summary(organization_id) or {}).get("name", "")
    try:
        found = sync.customers(sync.client())
    except ErpError as error:
        raise erp_error(error) from error
    return {"customers": found, "suggested": sync.suggest(organization_name, found) if organization_name else ""}


def invoice_out(invoice: Invoice) -> dict:
    return {"name": invoice.name, "company_id": str(invoice.company_id), "posting_date": invoice.posting_date.isoformat() if invoice.posting_date else None,
            "due_date": invoice.due_date.isoformat() if invoice.due_date else None,
            "grand_total": str(invoice.grand_total), "outstanding_amount": str(invoice.outstanding_amount),
            "currency": invoice.currency, "status": invoice.status, "docstatus": invoice.docstatus}


def visible_invoices(user):
    """Die Rechnungen der Unternehmen, die das Konto gerade sieht - jeder Weg liest nur ueber diese Abfrage."""
    return Invoice.objects.filter(company_id__in=companies.visible_ids(user))


def require_organization(user, organization_id: str) -> None:
    """Nur eine Organisation, die das Konto sieht (getrennte Kundenkartei: die seiner Unternehmen) - sonst 404."""
    try:
        found = visible_organizations(user).filter(pk=organization_id).exists()
    except (ValueError, ValidationError):  # keine gueltige Kennung
        found = False
    if not found:
        raise HttpError(404, tr("Diese Organisation gibt es nicht."))


@router.get("/organizations/{organization_id}")
def organization(request, organization_id: str, refresh: bool = False):
    """Zuordnung und Rechnungen einer Organisation - mit `refresh` frisch aus ERPNext."""
    require_right(request.user, "erpnext.invoices")
    require_organization(request.user, organization_id)
    entry = CustomerLink.objects.filter(organization_id=organization_id).first()
    error = ""
    ready = sync.configured()
    if entry and refresh and ready:
        try:
            sync.refresh_organization(organization_id)
        except ErpError as problem:
            error = str(problem)
    return {
        "configured": ready,
        "customer": {"name": entry.customer, "title": entry.customer_title} if entry else None,
        "invoices": [invoice_out(i) for i in visible_invoices(request.user).filter(organization_id=organization_id)],
        "error": error,
    }


@router.put("/organizations/{organization_id}/customer")
def set_customer(request, organization_id: str, body: dict = Body(...)):
    """Zuordnen (`customer`), loesen (`customer: null`) oder in ERPNext anlegen (`create: true`)."""
    require_admin(request)
    require_organization(request.user, organization_id)
    try:
        if body.get("create"):
            sync.create_customer(sync.client(), organization_id)
        elif body.get("customer"):
            sync.link(organization_id, str(body["customer"])[:140], str(body.get("title") or "")[:200])
        else:
            CustomerLink.objects.filter(organization_id=organization_id).delete()
            Invoice.objects.filter(organization_id=organization_id).delete()
        if CustomerLink.objects.filter(organization_id=organization_id).exists():
            sync.refresh_organization(organization_id)
    except ErpError as error:
        raise erp_error(error) from error
    return organization(request, organization_id)


@router.get("/invoices/{name}/pdf")
def invoice_pdf(request, name: str):
    """Das PDF aus ERPNext - nur fuer Rechnungen, die hier bekannt sind."""
    require_right(request.user, "erpnext.invoices")
    invoice = visible_invoices(request.user).filter(name=name).first()
    if invoice is None:
        raise HttpError(404, tr("Diese Rechnung gibt es nicht."))
    try:
        content = sync.client().pdf("Sales Invoice", name)
    except ErpError as error:
        raise erp_error(error) from error
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{name}.pdf"'
    return response


@router.get("/open")
def open_items(request):
    """Offene Posten ueber alle Kunden - fuer die App und das Widget."""
    require_right(request.user, "erpnext.invoices")
    rows = visible_invoices(request.user).filter(docstatus=1, outstanding_amount__gt=0).select_related("organization")
    return {"invoices": [{**invoice_out(i), "organization_id": str(i.organization_id),
                          "organization_name": i.organization.name} for i in rows]}


# --- Unternehmen ↔ Company (nur Admins, nur Sitzung) -----------------------------------------------


def companies_out(found: list[dict] | None, error: str = "") -> dict:
    from core.backend.platform.models import Company

    links = {str(pk): name for pk, name in ErpCompany.objects.values_list("company_id", "erp_company")}
    return {
        "configured": sync.configured(),
        "companies": [{"id": str(c.pk), "name": c.name, "short": c.short, "color": c.color, "active": c.active,
                       "erp_company": links.get(str(c.pk), "")} for c in Company.objects.order_by("position", "name")],
        # Ohne jede Zuordnung gehoert alles dem ersten Unternehmen (wie vor Stufe 5).
        "fallback": not links,
        "erp_companies": found or [],
        "error": error,
    }


def _found(erp) -> list[dict]:
    try:
        return sync.erp_companies(erp)
    except ErpError as error:
        raise erp_error(error) from error


@company_router.get("")
def list_companies(request):
    """Die Unternehmen mit ihrer Company - und die Companies in ERPNext zur Wahl."""
    require_admin(request)
    if not sync.configured():
        return companies_out(None)
    try:
        erp = sync.client()
        found = sync.erp_companies(erp)
        sync.adopt_single(erp, found)
    except ErpError as error:
        return companies_out(None, str(error))
    return companies_out(found)


def _clean_name(value) -> str:
    name = " ".join(str(value or "").split()) if isinstance(value, str) else ""
    if not name or len(name) > 140 or any(ord(c) < 32 or ord(c) == 127 for c in name) or any(c in name for c in "<>"):
        raise HttpError(400, tr("Der Name der Company hat 1 bis 140 Zeichen."))
    return name


def _clean_abbr(value) -> str:
    abbr = value.strip().upper() if isinstance(value, str) else ""
    if not sync.ABBR.match(abbr):
        raise HttpError(400, tr("Das Kürzel hat 1 bis 10 Zeichen: Großbuchstaben und Ziffern."))
    return abbr


@company_router.put("/{company_id}")
def put_company(request, company_id: str, body: dict = Body(...)):
    """
    Die Company eines Unternehmens: `erp_company` waehlen (leer: keine) oder mit `create: {name, abbr}`
    neu in ERPNext anlegen und zuordnen. Wer wo Rechnungen sieht, haengt daran - frisch angemeldet.
    """
    from core.backend.platform.models import Company

    require_admin(request)
    if not isinstance(body, dict):
        raise HttpError(400, tr("Ungültige Angabe."))
    company = Company.objects.filter(pk=companies.check_company(request.user, company_id)).first()
    if company is None:
        raise HttpError(404, tr("Dieses Unternehmen gibt es nicht."))
    create = body.get("create")
    if create is not None and not isinstance(create, dict):
        raise HttpError(400, tr("Ungültige Angabe."))
    wanted = body.get("erp_company", "")
    if create is None and not isinstance(wanted, str):
        raise HttpError(400, tr("Ungültige Angabe."))
    if create is not None:
        name, abbr = _clean_name(create.get("name") or company.name), _clean_abbr(create.get("abbr") or company.short)
    require_recent_login(request)
    try:
        erp = sync.client()
    except ErpError as error:
        raise erp_error(error) from error
    found = _found(erp)
    if create is not None:
        if any(c["name"].lower() == name.lower() for c in found):
            raise HttpError(400, tr("Eine Company mit diesem Namen gibt es in ERPNext schon - bitte wählen."))
        if any(c["abbr"].upper() == abbr for c in found):
            raise HttpError(400, tr("Dieses Kürzel hat in ERPNext schon eine Company."))
        try:
            wanted = sync.create_company(erp, name, abbr, found)
        except ErpError as error:
            raise erp_error(error) from error
        found = [*found, {"name": wanted, "abbr": abbr, "currency": sync.CURRENCY, "chart": sync.chart_of(found)}]
    try:
        sync.assign_company(str(company.pk), wanted, found)
    except ValueError as error:
        raise HttpError(400, str(error)) from error
    try:
        sync.invoices_for(erp, list(CustomerLink.objects.all()))
    except ErpError as error:
        return companies_out(found, str(error))
    return companies_out(found)
