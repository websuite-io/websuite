"""
Was die Leistungen zur Sicherung beitragen - nach dem Muster der Projekte.

Exportiert wird alles (Katalog und Leistungen gehören dem Team). Eingelesen wird nur, was fehlt;
„Alles ersetzen" löscht nichts. Kennungen der Produkte kommen aus der Datei. Eine Leistung, deren
Organisation es nicht gibt, fällt weg; ein Kontakt oder Produkt, das fehlt oder nicht passt, wird
geleert; eine Projekt-Kennung, die keine UUID ist, ebenso.
"""

from datetime import date
from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model

from core.backend.database.errors import DataRuleError
from core.backend.database.companies import first_company, restore_company
from core.backend.platform.backup import as_int, as_time, as_uuid
from modules.crm.public import organization_fits_company

from .models import BILLINGS, ONE_TIME, Product, Service, invoice_numbers, project_id


def _date(value):
    moment = as_time(value)
    if moment is not None:
        return moment.date()
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def _money(value):
    if value in (None, ""):
        return None
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return amount.quantize(Decimal("0.01")) if amount.is_finite() and abs(amount) < Decimal("1e10") else None


def _web(value):
    """Nur Web-Adressen wie beim Speichern (`Product.save`) - sonst leer statt eines Abbruchs."""
    url = str(value or "").strip()[:500]
    return url if url.lower().startswith(("https://", "http://")) else ""


def _invoices(value):
    """Die Rechnungsnummern wie beim Speichern (`invoice_numbers`) - Unbrauchbares wird leer statt eines Abbruchs."""
    try:
        return invoice_numbers(value)
    except DataRuleError:
        return []


def _project(value):
    """
    Die Kennung des Projekts nur, wenn sie eine gültige UUID ist - sonst leer (nicht `as_uuid`, das
    aus Unsinn eine neue Kennung macht). Ob es das Projekt gibt, prüft hier niemand (`Service.project_id`).
    """
    try:
        return project_id(value)
    except DataRuleError:
        return None


def _count(value):
    number = as_int(value, None)
    return number if number is not None and number >= 0 else None


class LeistungenBackup:
    module = "leistungen"
    order = 43

    def tables(self):
        return ("leistungen_products", "leistungen_services")

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths):
        known_companies: dict = {}

        def company_of(value):
            """Das Unternehmen der Zeile - meist schon vom Core gesetzt (`with_companies`), sonst wie dort."""
            key = str(value or "")
            if key not in known_companies:
                known_companies[key] = as_uuid(restore_company(user, value) or first_company().pk)
            return known_companies[key]

        users = set(get_user_model().objects.values_list("pk", flat=True))
        Organization = Service._meta.get_field("organization").related_model
        Contact = Service._meta.get_field("contact").related_model
        organizations = set(Organization.objects.values_list("pk", flat=True))
        contacts = dict(Contact.objects.values_list("pk", "organization_id"))
        products = set(Product.objects.values_list("pk", flat=True))
        services = set(Service.objects.values_list("pk", flat=True))
        numbers = set(Product.objects.exclude(number=None).values_list("number", flat=True))
        billings = dict(BILLINGS)
        statuses, payments = dict(Service.STATUSES), dict(Service.PAYMENT_STATUSES)
        skipped = 0
        # `external_id` ist eindeutig, wo nicht leer - eine Kennung, die schon vergeben ist, faellt weg.
        # (Ohne Adminrecht steht sie gar nicht erst in `data`: `backup.restorable`.)
        external = {Product: set(Product.objects.exclude(external_id="").values_list("external_id", flat=True)),
                    Service: set(Service.objects.exclude(external_id="").values_list("external_id", flat=True))}

        def external_id(model, value):
            value = str(value or "")[:100]
            if not value or value in external[model]:
                return ""
            external[model].add(value)
            return value

        def person(value):
            pk = as_int(value, None)
            return pk if pk in users else None

        # Produkte einzeln: eine Nummer, die hier schon vergeben ist, bekommt beim Speichern eine neue.
        new_products = 0
        for row in data.get("leistungen_products") or []:
            pk = as_uuid(row.get("id"))
            if pk is None or pk in products:
                skipped += pk is not None
                continue
            number = as_int(row.get("number"), None)
            free = number is not None and number > 0 and number not in numbers
            product = Product(
                id=pk, user_id=person(row.get("user_id")) or user.pk,
                number=number if free else None,
                display_id=f"P{number}" if free else "",
                name=str(row.get("name") or "")[:200] or "Ohne Namen",
                category=str(row.get("category") or "")[:80], description=str(row.get("description") or ""),
                default_price=_money(row.get("default_price")),
                default_billing=row.get("default_billing") if row.get("default_billing") in billings else ONE_TIME,
                template_url=_web(row.get("template_url")),
                active=row.get("active") is not False,
                external_id=external_id(Product, row.get("external_id")),
            )
            product.save()
            products.add(pk)
            numbers.add(product.number)
            new_products += 1

        new_services = []
        for row in data.get("leistungen_services") or []:
            pk, org = as_uuid(row.get("id")), as_uuid(row.get("organization_id"))
            company = company_of(row.get("company_id"))
            # Je Unternehmen (Core 1.3.5): `company_id` setzt der Core; eine Organisation eines anderen
            # Unternehmens (getrennte Kartei) traegt keine Leistung - die Zeile faellt weg.
            if pk is None or pk in services or org not in organizations or not organization_fits_company(org, company):
                skipped += pk is not None
                continue
            contact, product = as_uuid(row.get("contact_id")), as_uuid(row.get("product_id"))
            billing = row.get("billing") if row.get("billing") in billings else ONE_TIME
            new_services.append(Service(
                id=pk, user_id=person(row.get("user_id")) or user.pk, organization_id=org, company_id=company,
                contact_id=contact if contact in contacts and contacts[contact] == org else None,
                product_id=product if product in products else None,
                title=str(row.get("title") or "")[:200] or "Ohne Bezeichnung",
                price_net=_money(row.get("price_net")), billing=billing,
                installments=_count(row.get("installments")) if billing == "installments" else None,
                sold_on=_date(row.get("sold_on")), start_date=_date(row.get("start_date")),
                end_date=_date(row.get("end_date")), notice_months=_count(row.get("notice_months")),
                status=row.get("status") if row.get("status") in statuses else Service.ACTIVE,
                payment_status=row.get("payment_status") if row.get("payment_status") in payments else "",
                sold_by_id=person(row.get("sold_by_id")), notes=str(row.get("notes") or ""),
                external_ref=str(row.get("external_ref") or "")[:120],
                portal_visible=row.get("portal_visible") is not False,
                invoice_numbers=_invoices(row.get("invoice_numbers")),
                project_id=_project(row.get("project_id")),
                external_id=external_id(Service, row.get("external_id")),
            ))
            services.add(pk)
        # `bulk_create` ohne `save()`: die Prüfungen oben ersetzen die des Modells.
        Service.objects.bulk_create(new_services)

        written = {"Produkte": new_products, "Leistungen": len(new_services)}
        if skipped:
            written["Leistungen: schon vorhanden oder ohne Bezug"] = skipped
        return written
