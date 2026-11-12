"""
Was eine KI ueber MCP und im Chat mit ERPNext tun kann - nur lesen (Rechnungen und offene Posten).

Gelesen wird der Zwischenspeicher der Rechnungen (`Invoice`, abgeglichen von `sync.py`) ueber dieselben Pruefungen
wie die App: das Recht „Rechnungen sehen“ (`erpnext.invoices`), nur Unternehmen, die das Konto sieht
(`visible_invoices`), nur Organisationen, die es sieht. Schreiben in ERPNext gibt es hier nicht - das bleibt in
ERPNext bzw. bei der Zuordnung durch einen Administrator.
"""

from core.backend.i18n import tr
from core.backend.registry import McpTool, McpToolError
from core.backend.registry.rights import has_right
from modules.crm.public import visible_organizations

#: Hoechstens so viele Rechnungen je Antwort - ein Modell braucht keine ganze Buchhaltung.
LIMIT = 50


def _check(user) -> None:
    if not has_right(user, "erpnext.invoices"):
        raise McpToolError(tr("Dafür fehlt dir das Recht „Rechnungen sehen“."))


def _invoice(invoice, with_organization: bool = False) -> dict:
    from .api import invoice_out

    row = invoice_out(invoice)
    if with_organization:
        row.update(organization_id=str(invoice.organization_id), organization_name=invoice.organization.name)
    return row


def invoices(user, arguments: dict) -> dict:
    """Die Rechnungen einer Organisation - neueste zuerst, wahlweise nur offene."""
    from .api import visible_invoices

    _check(user)
    organization_id = str(arguments.get("organization_id") or "")
    try:
        found = visible_organizations(user).filter(pk=organization_id).first() if organization_id else None
    except Exception:  # noqa: BLE001 - keine gueltige Kennung
        found = None
    if found is None:
        raise McpToolError(tr("Diese Organisation gibt es nicht."))
    rows = visible_invoices(user).filter(organization_id=found.pk)
    if arguments.get("only_open"):
        rows = rows.filter(docstatus=1, outstanding_amount__gt=0)
    return {"organization": found.name, "invoices": [_invoice(i) for i in rows[:LIMIT]]}


def open_items(user, arguments: dict) -> dict:
    """Offene Posten ueber alle Kunden, die das Konto sieht - die aeltesten zuerst."""
    from .api import visible_invoices

    _check(user)
    organizations = visible_organizations(user).values_list("pk", flat=True)
    rows = (visible_invoices(user).filter(docstatus=1, outstanding_amount__gt=0, organization_id__in=organizations)
            .select_related("organization").order_by("due_date", "name"))
    return {"invoices": [_invoice(i, with_organization=True) for i in rows[:LIMIT]], "limit": LIMIT}


TOOLS = [
    McpTool(
        name="erpnext_invoices",
        title="Rechnungen einer Organisation",
        description="Die Rechnungen einer Organisation aus ERPNext (Nummer, Datum, fällig, Betrag, offen, Status) - "
                    "neueste zuerst, höchstens 50. organization_id aus crm_search.",
        input_schema={"type": "object", "properties": {
            "organization_id": {"type": "string", "description": "Kennung der Organisation (UUID)"},
            "only_open": {"type": "boolean", "description": "nur offene Rechnungen"},
        }, "required": ["organization_id"]},
        handler=invoices, module="erpnext",
    ),
    McpTool(
        name="erpnext_open_items",
        title="Offene Posten",
        description="Offene Rechnungen über alle Kunden aus ERPNext - älteste Fälligkeit zuerst, höchstens 50.",
        input_schema={"type": "object", "properties": {}},
        handler=open_items, module="erpnext",
    ),
]
