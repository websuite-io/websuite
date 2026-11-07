"""
Was das CRM zur Suche in der Kopfzeile beitraegt (CRM 0.8, Core 1.3.8 `register_search`).

Organisationen nach Name, Kennung, Ort, E-Mail, Telefon (auch der Kontakte), dazu Kontakte nach Name,
E-Mail und Telefon - nur, was das Konto sieht (`base_queryset`, derselbe Weg wie `/api/db`, je
Unternehmen). Eine Telefonnummer findet auch, wenn sie mit Leerzeichen oder Vorwahl eingegeben wird:
gesucht wird zusaetzlich mit den letzten Ziffern.
"""

import re

from django.db.models import Q

from core.backend.database.db_api import base_queryset
from core.backend.database.numbers import number_condition
from core.backend.registry import TABLES


def search(user, text: str, limit: int) -> list[dict]:
    digits = re.sub(r"\D", "", text)
    tail = digits[-7:] if len(digits) >= 5 else ""
    orgs = base_queryset(TABLES["crm_organizations"], user)
    condition = (Q(name__icontains=text) | Q(display_id__iexact=text) | Q(email__icontains=text)
                 | Q(city__icontains=text) | Q(aliases__old_display_id__iexact=text))
    dashed = number_condition("display_id", text)
    if dashed is not None:
        condition |= dashed
    if tail:
        condition |= Q(phone_number__contains=tail) | Q(contacts__phone_number__contains=tail)
    hits = [
        {"title": org.name, "kind": "crm.search.organization", "href": f"/crm/organisation/{org.pk}",
         "number": org.display_id, "detail": org.city or ""}
        for org in orgs.filter(condition).distinct().order_by("name")[:limit]
    ]
    if len(hits) < limit:
        contacts = base_queryset(TABLES["crm_contacts"], user).select_related("organization")
        condition = (Q(first_name__icontains=text) | Q(last_name__icontains=text) | Q(email__icontains=text))
        if tail:
            condition |= Q(phone_number__contains=tail)
        for contact in contacts.filter(condition).order_by("last_name", "first_name")[: limit - len(hits)]:
            hits.append({"title": contact.name or contact.email, "kind": "crm.search.contact",
                         "href": f"/crm/kontakt/{contact.pk}",
                         "detail": " · ".join(p for p in (contact.organization.name, contact.role) if p)})
    return hits
