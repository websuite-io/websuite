"""
Was die Webseiten zur Suche in der Kopfzeile beitragen (Core 1.3.8 `register_search`).

Seiten nach Name und Adresse - nur, was das Konto auch in der Liste sieht: derselbe Weg wie `/api/db`
(`base_queryset`; ohne Freigabe des Moduls ruft der Core den Anbieter gar nicht). Die Seiten gehoeren
dem Team (`scope="shared"`) und keinem Unternehmen - die Liste zeigt sie in jedem Unternehmen, die Suche
auch. Besucherzahlen (Recht „Besucherzahlen sehen“) stehen nicht im Treffer.
"""

from urllib.parse import urlsplit

from django.db.models import Q

from core.backend.database.db_api import base_queryset
from core.backend.registry import TABLES


def search(user, text: str, limit: int) -> list[dict]:
    sites = base_queryset(TABLES["webseiten_sites"], user)
    condition = Q(name__icontains=text) | Q(url__icontains=text)
    return [
        {"title": site.name, "kind": "webseiten.search.site", "href": f"/webseiten/seite/{site.pk}",
         "detail": urlsplit(site.url).hostname or site.url}
        for site in sites.filter(condition).only("pk", "name", "url").order_by("name")[:limit]
    ]
