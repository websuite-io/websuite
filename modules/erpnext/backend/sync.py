"""
Abgleich mit ERPNext: Kunden zuordnen, Rechnungen holen.

Kunden fuehrt das CRM: eine Organisation wird einem *Customer* zugeordnet (von Hand, mit
Vorschlag nach Namen) oder dort angelegt. Rechnungen werden nur gelesen und gespeichert -
gebucht, gemahnt und nummeriert wird in ERPNext.

**Unternehmen** (Buchhaltung 0.1.1, Core 1.3.5 Stufe 5): jedes Unternehmen der WebSuite hat
hoechstens eine *Company* in ERPNext (`ErpCompany`). Eine Rechnung gehoert dem Unternehmen ihrer
Company; Rechnungen einer Company ohne Unternehmen holt der Abgleich gar nicht. Gibt es noch keine
Zuordnung, gehoert alles dem ersten Unternehmen (wie vor Stufe 5) - und hat ERPNext genau eine
Company, ordnet der Abgleich sie ihm von selbst zu. Ein *Customer* ist in ERPNext firmenuebergreifend
(kein Feld `company`), also bleibt es bei einem Kunden je Organisation; getrennt wird ueber die
Company der Rechnung.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from core.backend.database.companies import first_company
from core.backend.i18n import tr
from modules.crm.public import organization_summary
from modules.frappe.public import FrappeClient as Client

from .client import ErpError, client_for
from .models import CustomerLink, ErpCompany, ErpSettings, Invoice

INVOICE_FIELDS = ("name", "customer", "company", "posting_date", "due_date", "grand_total", "outstanding_amount",
                  "currency", "status", "docstatus")

#: Wie beim ersten Start des Frappe-Images (`FRAPPE_CHART_OF_ACCOUNTS`), wenn ERPNext keinen nennt.
DEFAULT_CHART = "SKR03 mit Kontonummern"
#: Eine neue Company: Waehrung und Land wie beim ersten Start (`compose.frappe.yaml`).
CURRENCY, COUNTRY = "EUR", "Germany"
#: Das Kuerzel einer Company in ERPNext - vor die Nummern ihrer Konten und Belege gesetzt.
ABBR = re.compile(r"^[A-Z0-9]{1,10}\Z")
#: Eine neue Company anzulegen (mit Kontenrahmen) dauert in ERPNext etwas.
CREATE_TIMEOUT = 120.0


def client(settings: ErpSettings | None = None) -> Client:
    """Der Client fuer ERPNext: die gewaehlte Verbindung, sonst die des Moduls Frappe."""
    settings = settings or ErpSettings.load()
    return client_for(settings.connection_id)


def configured(settings: ErpSettings | None = None) -> bool:
    """Ob es eine Verbindung gibt - ohne Frappe zu fragen."""
    try:
        client(settings)
    except ErpError:
        return False
    return True


def customers(erp: Client) -> list[dict]:
    return [{"name": c["name"], "title": c.get("customer_name") or c["name"]}
            for c in erp.list("Customer", fields=("name", "customer_name"), filters=[["disabled", "=", 0]], limit=2000)]


def suggest(name: str, found: list[dict]) -> str:
    """Der Kunde mit demselben Namen (ohne Gross/Klein) - oder leer."""
    key = name.strip().lower()
    return next((c["name"] for c in found if c["title"].strip().lower() == key or c["name"].lower() == key), "")


def link(organization_id: str, customer: str, title: str = "") -> CustomerLink:
    CustomerLink.objects.filter(customer=customer).exclude(organization_id=organization_id).delete()
    entry, _ = CustomerLink.objects.update_or_create(organization_id=organization_id,
                                                     defaults={"customer": customer, "customer_title": title or customer})
    return entry


def create_customer(erp: Client, organization_id: str) -> CustomerLink:
    """Die Organisation in ERPNext als Kunde anlegen und zuordnen."""
    summary = organization_summary(organization_id)
    if summary is None:
        raise ErpError(tr("Diese Organisation gibt es nicht."))
    created = erp.insert("Customer", {"customer_name": summary["name"], "customer_type": "Company"})
    return link(organization_id, created["name"], created.get("customer_name") or summary["name"])


def _date(value):
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


# --- Unternehmen ↔ Company -----------------------------------------------------------------------


def company_links() -> dict[str, str]:
    """Company in ERPNext → Kennung des Unternehmens der WebSuite - leer, solange nichts zugeordnet ist."""
    return {name: str(pk) for name, pk in ErpCompany.objects.values_list("erp_company", "company_id")}


def owner(erp_company: str, links: dict[str, str]) -> str | None:
    """Das Unternehmen einer Rechnung dieser Company - ohne jede Zuordnung das erste, sonst nur zugeordnete."""
    if not links:
        return str(first_company().pk)
    return links.get(erp_company or "")


def erp_companies(erp: Client) -> list[dict]:
    """Die Companies in ERPNext - Name, Kuerzel, Waehrung, Kontenrahmen."""
    rows = erp.list("Company", fields=("name", "abbr", "default_currency", "chart_of_accounts"), limit=200)
    return [{"name": str(r.get("name") or ""), "abbr": str(r.get("abbr") or ""),
             "currency": str(r.get("default_currency") or ""), "chart": str(r.get("chart_of_accounts") or "")}
            for r in rows if r.get("name")]


def adopt_single(erp: Client, found: list[dict] | None = None) -> bool:
    """
    Ohne jede Zuordnung und mit genau einer Company in ERPNext: sie gehoert dem ersten Unternehmen
    (Migration zu Stufe 5 - die bisherige, einzige Company). Sonst nichts.
    """
    if ErpCompany.objects.exists():
        return False
    found = erp_companies(erp) if found is None else found
    if len(found) != 1:
        return False
    with transaction.atomic():
        if ErpCompany.objects.exists():
            return False
        ErpCompany.objects.create(company=first_company(), erp_company=found[0]["name"])
    return True


def assign_company(company_id: str, erp_company: str, found: list[dict]) -> None:
    """
    Dem Unternehmen eine Company geben (`erp_company`) oder nehmen (leer). Die Company muss es in
    ERPNext geben (`found`) und darf keinem anderen Unternehmen gehoeren. Der Zwischenspeicher des
    Unternehmens wird geleert - der naechste Abgleich holt seine Rechnungen neu.
    """
    erp_company = (erp_company or "").strip()
    with transaction.atomic():
        if erp_company:
            if erp_company not in {c["name"] for c in found}:
                raise ValueError(tr("Diese Company gibt es in ERPNext nicht."))
            taken = ErpCompany.objects.filter(erp_company=erp_company).exclude(company_id=company_id).first()
            if taken is not None:
                raise ValueError(tr("Diese Company gehört schon zu einem anderen Unternehmen."))
            ErpCompany.objects.update_or_create(company_id=company_id, defaults={"erp_company": erp_company})
        else:
            ErpCompany.objects.filter(company_id=company_id).delete()
        # Was bisher hier lag, gehoert vielleicht jetzt einem anderen - neu holen statt umraten.
        Invoice.objects.filter(company_id=company_id).delete()
        if company_links():
            Invoice.objects.exclude(erp_company__in=list(company_links())).exclude(erp_company="").delete()


def chart_of(found: list[dict]) -> str:
    """Der Kontenrahmen einer neuen Company: der der vorhandenen (wie beim ersten Start), sonst SKR03."""
    return next((c["chart"] for c in found if c.get("chart")), DEFAULT_CHART)


def create_company(erp: Client, name: str, abbr: str, found: list[dict]) -> str:
    """
    Eine Company in ERPNext anlegen - Waehrung EUR, Land Deutschland, Kontenrahmen wie die vorhandenen.
    Gibt ihren `name` zurueck. Name und Kuerzel sind vorher geprueft (`api.py`).
    """
    erp.timeout = max(erp.timeout, CREATE_TIMEOUT)
    created = erp.insert("Company", {
        "company_name": name, "abbr": abbr, "default_currency": CURRENCY, "country": COUNTRY,
        "create_chart_of_accounts_based_on": "Standard Template", "chart_of_accounts": chart_of(found),
    })
    return str(created.get("name") or name)


# --- Rechnungen ---------------------------------------------------------------------------------


def invoices_for(erp: Client, links: list[CustomerLink]) -> int:
    """
    Die Rechnungen dieser Kunden holen und speichern - nur aus Companies, die einem Unternehmen
    gehoeren (ohne jede Zuordnung: alle, fuer das erste Unternehmen). Verschwundene werden entfernt.
    """
    if not links:
        return 0
    by_customer = {entry.customer: entry.organization_id for entry in links}
    companies = company_links()
    filters = [["customer", "in", list(by_customer)]]
    if companies:
        filters.append(["company", "in", list(companies)])
    rows = erp.list("Sales Invoice", fields=INVOICE_FIELDS, filters=filters, order_by="posting_date desc", limit=5000)
    seen = set()
    for row in rows:
        company = owner(str(row.get("company") or ""), companies)
        if company is None or row.get("customer") not in by_customer:
            continue
        seen.add(row["name"])
        Invoice.objects.update_or_create(name=row["name"], defaults={
            "company_id": company, "erp_company": str(row.get("company") or "")[:140],
            "organization_id": by_customer[row["customer"]], "customer": row["customer"],
            "posting_date": _date(row.get("posting_date")), "due_date": _date(row.get("due_date")),
            "grand_total": Decimal(str(row.get("grand_total") or 0)),
            "outstanding_amount": Decimal(str(row.get("outstanding_amount") or 0)),
            "currency": str(row.get("currency") or "EUR")[:10], "status": str(row.get("status") or "")[:40],
            "docstatus": int(row.get("docstatus") or 0),
        })
    Invoice.objects.filter(customer__in=list(by_customer)).exclude(name__in=seen).delete()
    return len(rows)


def refresh_organization(organization_id: str) -> int:
    entry = CustomerLink.objects.filter(organization_id=organization_id).first()
    return invoices_for(client(), [entry]) if entry else 0


def run() -> str:
    """Als Aufgabe des Core (stuendlich): alle Rechnungen der zugeordneten Kunden."""
    settings = ErpSettings.load()
    if not configured(settings):
        return "Nicht eingerichtet."
    try:
        erp = client(settings)
        adopt_single(erp)
        count = invoices_for(erp, list(CustomerLink.objects.all()))
    except ErpError as error:
        ErpSettings.objects.filter(pk=1).update(last_error=str(error)[:300], last_sync_at=timezone.now())
        raise
    ErpSettings.objects.filter(pk=1).update(last_error="", last_sync_at=timezone.now())
    return f"{count} Rechnungen von {CustomerLink.objects.count()} Kunden"


def test_connection(connection) -> dict:
    """Die Pruefung der Verbindung aus Sicht der Buchhaltung: Benutzer und Firmen in ERPNext."""
    try:
        erp = Client.for_connection(connection, purpose="erpnext")
        user = erp.logged_user()
        companies = [c["name"] for c in erp.list("Company", fields=("name",))]
    except ErpError as error:
        return {"ok": False, "detail": str(error)}
    return {"ok": True, "detail": tr("angemeldet als {user} · {count} Firmen", user=user, count=len(companies)),
            "extra": {"companies": companies}}
