"""
Die öffentliche Schnittstelle der Leistungen für Python - für das spätere Kunden-Portal.

Alles hier nimmt die Organisation des Kunden mit und gibt nur heraus, was zu ihr gehört, im Portal
gezeigt werden soll (`portal_visible`), schon gilt (nicht `planned`) und ein Kunde lesen darf:
Bezeichnung, Produkt, Preis, Zahlungsart, Laufzeit, Kündigungsfrist, Status, die Nummern der
zugeordneten Rechnungen und die Kennung des Projekts - keine Notizen, keine Personen aus dem Team, keine fremde Belegnummer
(`external_ref`). Die Rechnungsnummern sind nur Verweise; welche Rechnung ein Kunde wirklich sieht,
entscheidet das Portal über die Rechnungen seiner Organisation. Die Prüfung steht hier und nicht beim Aufrufer,
damit sie nicht vergessen werden kann. Wer hier importiert, braucht `leistungen` in `depends_on`
seiner `module.json`.
"""

from django.core.exceptions import ValidationError

from modules.leistungen.backend.models import (
    INSTALLMENTS, MONTHLY, ONE_TIME, QUARTERLY, YEARLY, Product, Service,
)

__all__ = ["customer_services",
           # Nummern nach dem ID-Schema (CRM 0.7, Stufe 2) - das Produkt steht in der Nummer eines Projekts:
           "product_number", "products_of_projects",
           # Übernahme aus NocoDB (Stufe 4): das Produkt zu einer Kennung drüben (für `projekte.nocodb`),
           # und für die eigene Erweiterung `leistungen.nocodb` die Modelle und Zahlungsarten.
           "product_by_external_id", "Product", "Service",
           "ONE_TIME", "MONTHLY", "QUARTERLY", "YEARLY", "INSTALLMENTS"]


def _out(service: Service) -> dict:
    iso = lambda d: d.isoformat() if d else None  # noqa: E731
    return {
        "id": str(service.id),
        "title": service.title,
        "product": service.product.name if service.product_id else None,
        "category": service.product.category if service.product_id else "",
        # Als Text wie in `/api/db` - ein Betrag ist keine Gleitkommazahl.
        "price_net": str(service.price_net) if service.price_net is not None else None,
        "billing": service.billing,
        "installments": service.installments,
        "start_date": iso(service.start_date),
        "end_date": iso(service.end_date),
        "notice_months": service.notice_months,
        "status": service.status,
        "payment_status": service.payment_status,
        "invoice_numbers": list(service.invoice_numbers or []),
        # Nur die Kennung - welches Projekt der Kunde sieht, entscheiden die Projekte (`customer_projects`).
        "project_id": str(service.project_id) if service.project_id else None,
    }


def customer_services(organization_id, company_id=None) -> list[dict]:
    """
    Die Leistungen der Organisation, die ihr Kunde sehen soll: freigegeben (`portal_visible`) und
    nicht nur geplant. Laufende zuerst, dann nach Start, neueste oben. Ohne oder mit ungültiger
    Organisation eine leere Liste. Mit `company_id` (Portal-Zugang, Core 1.3.5 Stufe 4) nur die dieses
    Unternehmens.
    """
    if not organization_id:
        return []
    try:
        query = Service.objects.filter(organization_id=organization_id, portal_visible=True)
        if company_id:
            query = query.filter(company_id=company_id)
        rows = list(
            query
            .exclude(status=Service.PLANNED)
            .select_related("product")
        )
    except (ValueError, ValidationError):
        return []
    rows.sort(key=lambda s: (s.status != Service.ACTIVE, -(s.start_date.toordinal() if s.start_date else 0)))
    return [_out(s) for s in rows]


def product_number(product_id) -> str | None:
    """Die Nummer eines Produkts (`P1001`) - `None`, wenn es das Produkt nicht gibt."""
    if not product_id:
        return None
    try:
        return Product.objects.filter(pk=product_id).values_list("display_id", flat=True).first() or None
    except (ValueError, ValidationError):
        return None


def products_of_projects(project_ids) -> dict[str, str]:
    """
    `{project_id: product_id}` - das Produkt, das **alle** Leistungen eines Projekts gemeinsam haben
    (Leistungen ohne Produkt zaehlen nicht mit). Projekte mit verschiedenen oder ohne Produkte fehlen.
    """
    ids = [str(i) for i in project_ids if i]
    if not ids:
        return {}
    seen: dict[str, set] = {}
    try:
        rows = Service.objects.filter(project_id__in=ids).exclude(product=None).values_list("project_id", "product_id")
        for project, product in rows:
            seen.setdefault(str(project), set()).add(str(product))
    except (ValueError, ValidationError):
        return {}
    return {project: next(iter(found)) for project, found in seen.items() if len(found) == 1}


def product_by_external_id(external_id) -> dict | None:
    """Das übernommene Produkt mit dieser Kennung drüben (NocoDB-Id): `{"id", "number"}` - oder `None`."""
    if not external_id:
        return None
    row = Product.objects.filter(external_id=str(external_id)).values("id", "display_id").first()
    return {"id": str(row["id"]), "number": row["display_id"]} if row else None
