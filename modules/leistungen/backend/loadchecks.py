"""
Messpunkte der Leistungen für den Leistungstest (Core 1.3.8, `register_load_check`) - die Liste, wie die Seite
sie lädt (50 mit Zahl, Filter, Suche), die Karte an der Organisation, eine Leistung und der Katalog. Im
Leistungstest gibt es 40 000 Leistungen und gut 300 Produkte (`demo.bulk`).
"""

LIST = "/api/db/leistungen_services?select=*&count=exact"


def _organization(context):
    """Wie die Karte „Leistungen“ an der Organisation im CRM: alle ihre Leistungen."""
    from .models import Service

    found = Service.objects.order_by("-updated_at").values_list("organization_id", flat=True).first()
    return f"/api/db/leistungen_services?select=*&organization_id=eq.{found}&order=updated_at.desc" if found else None


def _one(context):
    from .models import Service

    found = Service.objects.order_by("-updated_at").values_list("pk", flat=True).first()
    return f"/api/db/leistungen_services?select=*&id=eq.{found}" if found else None


CHECKS = [
    {"name": "leistungen.list", "label": "Leistungen: Liste (50, mit Zahl)",
     "path": f"{LIST}&order=updated_at.desc&limit=50", "max_ms": 1000, "max_queries": 15},
    {"name": "leistungen.list.filter", "label": "Leistungen: Filter Status und Zahlungsart",
     "path": f"{LIST}&status=in.(active,cancelled)&billing=in.(monthly,yearly)&order=updated_at.desc&limit=50",
     "max_ms": 1000, "max_queries": 15},
    {"name": "leistungen.list.search", "label": "Leistungen: Suche in der Liste",
     "path": f"{LIST}&q=Hosting&order=updated_at.desc&limit=50", "max_ms": 1000, "max_queries": 15},
    {"name": "leistungen.organization", "label": "Leistungen einer Organisation", "path": _organization,
     "max_ms": 300, "max_queries": 15},
    {"name": "leistungen.service", "label": "Leistungen: eine Leistung öffnen", "path": _one,
     "max_ms": 300, "max_queries": 15},
    {"name": "leistungen.products", "label": "Leistungen: Katalog (Liste, 50, mit Zahl)",
     "path": "/api/db/leistungen_products?select=*&count=exact&order=name&limit=50", "max_ms": 500,
     "max_queries": 15},
    {"name": "leistungen.products.all", "label": "Leistungen: Katalog zum Auswählen (alle)",
     "path": "/api/db/leistungen_products?select=*&order=name", "max_ms": 500, "max_queries": 15},
]
