"""
Was die Leistungen zur Suche in der Kopfzeile beitragen (Leistungen 1.0, Core 1.3.8 `register_search`).

Leistungen nach Titel, Organisation und Produkt, dazu Produkte des Katalogs nach Name und Nummer - nur, was das
Konto über `/api/db` liest (`base_queryset`: Leistungen je Unternehmen, der Katalog gemeinsam). Eigene Rechte
haben die Leistungen nicht: wer das Modul sieht, liest alles darin (der Core fragt nur dann).
"""

from django.db.models import Q

from core.backend.database.db_api import base_queryset
from core.backend.database.numbers import number_condition
from core.backend.registry import TABLES


def search(user, text: str, limit: int) -> list[dict]:
    text = (text or "").strip()[:100]
    if not text:
        return []
    org_number = number_condition("organization__display_id", text) or Q(pk__in=[])
    product_number = number_condition("display_id", text) or Q(pk__in=[])
    services = (base_queryset(TABLES["leistungen_services"], user).select_related("organization")
                .filter(Q(title__icontains=text) | Q(organization__name__icontains=text)
                        | Q(organization__display_id__iexact=text) | org_number | Q(product__name__icontains=text))
                .order_by("-updated_at")[:limit])
    hits = [{"title": s.title, "kind": "leistungen.search.service", "href": f"/leistungen/leistung/{s.pk}",
             "number": s.organization.display_id, "detail": s.organization.name}
            for s in services]
    if len(hits) < limit:
        products = (base_queryset(TABLES["leistungen_products"], user)
                    .filter(Q(name__icontains=text) | Q(display_id__iexact=text) | product_number)
                    .only("id", "name", "display_id", "category").order_by("-active", "name")[: limit - len(hits)])
        hits += [{"title": p.name, "kind": "leistungen.search.product", "href": f"/leistungen/produkte?produkt={p.pk}",
                  "number": p.display_id, "detail": p.category or ""} for p in products]
    return hits
