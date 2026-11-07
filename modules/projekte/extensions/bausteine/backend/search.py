"""
Was die Bausteine zur Suche in der Kopfzeile beitragen - Bausteine nach Art, Kunde und Antworten, dazu
die Bausteinarten nach Namen. Nur, was das Konto sieht (`base_queryset`, derselbe Weg wie `/api/db`).
"""

from django.db.models import Q

from core.backend.database.db_api import base_queryset
from core.backend.registry import TABLES


def search(user, text: str, limit: int) -> list[dict]:
    assets = base_queryset(TABLES["projekte_assets"], user).select_related("asset_type", "organization")
    condition = Q(asset_type__name__icontains=text) | Q(organization__name__icontains=text) | Q(answers_text__icontains=text)
    hits = [
        {"title": asset.asset_type.name, "kind": "projekte.bausteine.asset", "href": f"/projekte/bausteine/{asset.pk}",
         "detail": asset.organization.name}
        for asset in assets.filter(condition).order_by("-updated_at")[:limit]
    ]
    if len(hits) < limit:
        for kind in base_queryset(TABLES["projekte_asset_types"], user).filter(name__icontains=text).order_by("name")[: limit - len(hits)]:
            hits.append({"title": kind.name, "kind": "projekte.bausteine.types", "href": f"/projekte/bausteine/art/{kind.pk}",
                         "detail": ""})
    return hits
