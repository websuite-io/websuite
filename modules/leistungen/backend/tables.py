"""
Die Tabellen der Leistungen - gemeinsam (`scope="shared"`) wie im CRM, alle schreibbar.

Wie bei den Projekten ohne eigene Rechte (`read_rights`/`write_rights`): wer das Modul sehen darf
(Einstellungen → Gruppen), liest und schreibt alles darin.

Je Unternehmen (Core 1.3.5, Stufe 3): die Leistungen tragen ihr Unternehmen (`company_scoped`); der
Katalog der Produkte ist gemeinsam (siehe `models.py`).
"""

from core.backend.database.tables import Table

from .models import Product, Service

PRODUCT_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "number", "display_id",
    "name", "category", "description", "default_price", "default_billing", "template_url", "active",
    "external_id",
)

SERVICE_COLUMNS = (
    "id", "user_id", "created_at", "updated_at",
    "organization_id", "contact_id", "product_id", "title", "price_net", "billing", "installments",
    "sold_on", "start_date", "end_date", "notice_months", "status", "payment_status", "sold_by_id",
    "notes", "external_ref", "portal_visible", "invoice_numbers", "project_id", "external_id",
    # Abgeleitet - für die Liste, ohne zweite Abfrage.
    "organization_name", "organization_display_id", "product_name", "product_display_id",
    "contact_first_name", "contact_last_name",
)

TABLES = {
    "leistungen_products": Table(
        Product,
        PRODUCT_COLUMNS,
        readonly=("id", "user_id", "created_at", "updated_at", "number", "display_id", "external_id"),
        # Die Nummer aus einer Sicherung bleibt, wenn sie frei ist (`backup_io.py`).
        restore_checked=("number", "display_id"),
        scope="shared",
        search=("name", "category", "description", "display_id"),
        # Zusatzfelder des Core (Einstellungen → Zusatzfelder, Core 1.3.4). Eine eigene Seite hat ein
        # Produkt nicht - die Liste öffnet es mit `?produkt=`.
        customizable=True,
        label="leistungen.products.title",
        label_columns=("name",),
        row_href="/leistungen/produkte?produkt={id}",
    ),
    "leistungen_services": Table(
        Service,
        SERVICE_COLUMNS,
        readonly=("id", "user_id", "created_at", "updated_at", "external_id"),
        scope="shared",
        column_source={
            "organization_name": "organization.name",
            "organization_display_id": "organization.display_id",
            "product_name": "product.name",
            "product_display_id": "product.display_id",
            "contact_first_name": "contact.first_name",
            "contact_last_name": "contact.last_name",
        },
        search=(
            "title", "notes", "external_ref", "organization__name", "product__name",
            "contact__first_name", "contact__last_name",
        ),
        # Zusatzfelder des Core (Core 1.3.4); eine Leistung hat ihre eigene Seite - die alte
        # Adresse `/leistungen?leistung=<id>` leitet die Liste dorthin weiter.
        customizable=True,
        label="leistungen.title",
        label_columns=("title", "organization_name"),
        row_href="/leistungen/leistung/{id}",
        company_scoped=True,
        # Regeln ohne Code (Core 1.3.4).
        rule_columns={
            "status": {"label": "leistungen.field.status", "choices": {
                "planned": "leistungen.status.planned", "active": "leistungen.status.active",
                "cancelled": "leistungen.status.cancelled", "ended": "leistungen.status.ended"}},
            "payment_status": {"label": "leistungen.field.payment", "choices": {
                "open": "leistungen.payment.open", "paid": "leistungen.payment.paid",
                "overdue": "leistungen.payment.overdue"}},
        },
    ),
}
