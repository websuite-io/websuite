"""
Was „Skript üben“ zur Suche in der Kopfzeile beitraegt (1.0, Core 1.3.8 `register_search`).

Skripte nach Titel und Beschreibung, dazu Skripte, in deren Abschnitten der Text steht - nur
eigene und geteilte (`sharing.condition`, derselbe Weg wie `/api/db`), ohne Archiv und Vorlagen.
"""

from django.db.models import Q

from core.backend.database.sharing import condition
from core.backend.registry import TABLES

from .models import Script, ScriptSection


def search(user, text: str, limit: int) -> list[dict]:
    visible = Script.objects.filter(condition(TABLES["scripts"], user), archived=False, is_template=False)
    hits = [
        {"title": script.title, "kind": "scripts.search.script", "href": f"/scripts/{script.pk}",
         "detail": script.description[:120]}
        for script in visible.filter(Q(title__icontains=text) | Q(description__icontains=text)).order_by("title")[:limit]
    ]
    seen = {hit["href"] for hit in hits}
    if len(hits) < limit:
        sections = (ScriptSection.objects.filter(script__in=visible)
                    .filter(Q(section_text__icontains=text) | Q(title__icontains=text) | Q(goal__icontains=text))
                    .select_related("script").order_by("script__title", "section_order")[:limit * 3])
        for section in sections:
            href = f"/scripts/{section.script_id}"
            if href in seen:
                continue
            seen.add(href)
            hits.append({"title": section.script.title, "kind": "scripts.search.section", "href": href,
                         "detail": section.title or section.section_text[:120]})
            if len(hits) >= limit:
                break
    return hits
