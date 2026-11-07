"""
Demo-Daten der Leistungen (Core 1.3.7) - ein Produktkatalog und je Kunde aus dem CRM ein bis drei
Leistungen (laufend, gekuendigt, beendet, mit Zahlstatus). Die Organisationen kommen aus dem
Ergebnis des CRM (`context.results["crm"]`); geloescht wird mit der Vorgabe (alle Zeilen des Moduls).

Im Leistungstest (Faktor ueber 1, `npm run leistung`) kommen 300 Produkte in den Katalog und je Faktor 40
Leistungen an den Organisationen der Masse des CRM (`--scale 1000`: 40 000).
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from core.backend.database.actor import acting_as
from core.backend.i18n import tr_later

from .models import INSTALLMENTS, MONTHLY, ONE_TIME, QUARTERLY, YEARLY, Product, Service

#: Name, Kategorie, Preis netto, Zahlungsart, Beschreibung.
PRODUCTS = [
    ("Webseite Starter", "Webseite", "1490.00", ONE_TIME, "Fünf Seiten, Kontaktformular, Einrichtung."),
    ("Webseite Pflege", "Webseite", "49.00", MONTHLY, "Updates, Sicherung, kleine Änderungen."),
    ("Hosting Business", "Hosting", "29.00", MONTHLY, "Webspace, E-Mail-Postfächer, Zertifikat."),
    ("Server-Wartung", "Wartung", "390.00", QUARTERLY, "Updates und Überwachung des Servers im Büro."),
    ("IT-Arbeitsplatz einrichten", "Service", "180.00", ONE_TIME, "Rechner, Drucker und Zugänge je Arbeitsplatz."),
    ("Schulung Office", "Schulung", "650.00", ONE_TIME, "Halber Tag vor Ort, bis acht Teilnehmende."),
    ("Kassensystem", "Hardware", "2400.00", INSTALLMENTS, "Kasse mit Drucker, in Raten."),
    ("Support-Paket 10 Stunden", "Support", "850.00", YEARLY, "Zehn Stunden Hilfe im Jahr."),
]


def create(context) -> dict:
    rng = context.random("leistungen")
    today = context.now.date()
    with acting_as(context.admin):
        products = [Product.objects.create(user=context.admin, name=name, category=category,
                                           default_price=Decimal(price), default_billing=billing,
                                           description=description)
                    for name, category, price, billing, description in PRODUCTS]
        customers = [o for o in context.results.get("crm", {}).get("organizations", [])
                     if o["status"] in ("kunde", "gekuendigt")]
        count = 0
        for org in customers:
            for product in rng.sample(products, rng.randint(1, 3)):
                sold = today - timedelta(days=rng.randint(30, 400))
                status = Service.CANCELLED if org["status"] == "gekuendigt" else (
                    Service.ENDED if product.default_billing == ONE_TIME and rng.random() < 0.5 else Service.ACTIVE)
                Service.objects.create(
                    user=context.admin, organization_id=org["id"], company_id=org["company_id"],
                    contact_id=org["contact_ids"][0] if org["contact_ids"] else None, product=product,
                    title=product.name, price_net=product.default_price, billing=product.default_billing,
                    installments=12 if product.default_billing == INSTALLMENTS else None, sold_on=sold,
                    start_date=sold + timedelta(days=7),
                    end_date=today + timedelta(days=60) if status == Service.CANCELLED else None,
                    notice_months=3 if product.default_billing != ONE_TIME else None, status=status,
                    payment_status=rng.choice([Service.PAID, Service.PAID, Service.OPEN, Service.OVERDUE]),
                    sold_by=rng.choice([context.admin, context.team]),
                )
                count += 1
    if getattr(context, "scale", 1) > 1:
        added, extra = bulk(context, products, BULK_PER_SCALE * context.scale)
        count += added
        products += extra
    return {"summary": tr_later("{products} Produkte, {count} Leistungen", products=len(products), count=count),
            "products": [{"id": str(p.pk), "name": p.name} for p in products]}


#: Leistungstest: so viele Produkte mehr im Katalog, je Faktor so viele Leistungen mehr.
BULK_PRODUCTS = 300
BULK_PER_SCALE = 40
BATCH = 2000


def bulk(context, products, count: int) -> tuple[int, list]:
    """Masse fuer den Leistungstest - mit `bulk_create`, an den Organisationen der Masse des CRM."""
    from django.db.models import Max

    orgs = context.results.get("crm", {}).get("bulk") or []
    if not orgs:
        return 0, []
    rng = context.random("leistungen.bulk")
    today = context.now.date()
    start = (Product.objects.aggregate(m=Max("number"))["m"] or 0) + 1
    extra = []
    for index in range(BULK_PRODUCTS):
        name, category, price, billing, description = PRODUCTS[index % len(PRODUCTS)]
        extra.append(Product(user=context.admin, name=f"{name} {index // len(PRODUCTS) + 2}", category=category,
                             default_price=Decimal(price), default_billing=billing, description=description,
                             number=start + index, display_id=f"P{start + index}", active=index % 10 != 0))
    Product.objects.bulk_create(extra)
    catalog = products + extra
    users = [context.admin, context.team]
    statuses = [Service.ACTIVE, Service.ACTIVE, Service.ACTIVE, Service.CANCELLED, Service.ENDED, Service.PLANNED]
    payments = [Service.PAID, Service.PAID, Service.OPEN, Service.OVERDUE]
    for offset in range(0, count, BATCH):
        rows = []
        for index in range(offset, min(count, offset + BATCH)):
            org = orgs[(index * 3) % len(orgs)]
            product = catalog[index % len(catalog)]
            sold = today - timedelta(days=rng.randint(30, 1500))
            status = rng.choice(statuses)
            rows.append(Service(
                user=users[index % 2], organization_id=org["id"], company_id=org["company_id"], product=product,
                title=product.name, price_net=product.default_price, billing=product.default_billing,
                installments=12 if product.default_billing == INSTALLMENTS else None, sold_on=sold,
                start_date=sold + timedelta(days=7),
                end_date=today + timedelta(days=rng.randint(-300, 300)) if status != Service.ACTIVE else None,
                notice_months=3 if product.default_billing != ONE_TIME else None, status=status,
                payment_status=rng.choice(payments), sold_by=users[(index // 2) % 2]))
        Service.objects.bulk_create(rows)
    return count, extra
