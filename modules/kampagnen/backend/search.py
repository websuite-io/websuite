"""
Was die Kampagnen zur Suche in der Kopfzeile beitragen (Kampagnen 1.0, Core 1.3.8 `register_search`).

- **Kampagnen** nach ihrem UTM-Wert (`utm_campaign`), je Kampagne ein Treffer mit der Zahl der Einsendungen;
  er öffnet die Einsendungen, gefiltert auf sie. Nur mit dem Recht `kampagnen.analytics` und nur aus den
  Unternehmen, die das Konto sieht (`base_queryset` über `kampagnen_attributions`, derselbe Weg wie die Liste;
  das `read_right` der Tabelle prüft seit Core 1.3.8 auch `base_queryset`).
- **Formulare** nach Name - nur für Administratoren, wie `/api/kampagnen/forms` (`api.visible_forms`); der
  Treffer öffnet das Formular zum Bearbeiten.
"""

from urllib.parse import quote

from django.db.models import Count, Max

from core.backend.database import companies
from core.backend.database.db_api import base_queryset
from core.backend.i18n import tr
from core.backend.registry import TABLES
from core.backend.registry.rights import has_right

from .models import FormHook

RIGHT = "kampagnen.analytics"


def submissions(count: int) -> str:
    return tr("1 Einsendung") if count == 1 else tr("{count} Einsendungen", count=count)


def search(user, text: str, limit: int) -> list[dict]:
    text = (text or "").strip()[:100]
    if not text:
        return []
    hits = []
    if has_right(user, RIGHT):
        campaigns = (base_queryset(TABLES["kampagnen_attributions"], user).filter(utm_campaign__icontains=text)
                     .order_by().values("utm_campaign").annotate(count=Count("id"), last=Max("created_at"))
                     .order_by("-last")[:limit])
        hits += [{"title": c["utm_campaign"], "kind": "kampagnen.search.campaign",
                  "href": f"/kampagnen/einsendungen?kampagne={quote(c['utm_campaign'], safe='')}",
                  "detail": submissions(c["count"])} for c in campaigns]
    if user.is_staff and len(hits) < limit:
        forms = (FormHook.objects.filter(company_id__in=companies.visible_ids(user), name__icontains=text)
                 .only("id", "name").order_by("name")[: limit - len(hits)])
        hits += [{"title": f.name, "kind": "kampagnen.search.form", "href": f"/kampagnen/formulare?formular={f.pk}",
                  "detail": ""} for f in forms]
    return hits
