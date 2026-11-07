"""
Was die Projekte zur Suche in der Kopfzeile beitragen (Projekt 0.8, Core 1.3.8 `register_search`).

Projekte nach Name, Kennung (auch mit Strichen, `O3305-PR1`) und Organisation, dazu Aufgaben nach Titel - nur, was das Konto sieht
(`base_queryset`, derselbe Weg wie `/api/db`, je Unternehmen, ohne Papierkorb).
"""

from django.db.models import Q

from core.backend.database.db_api import base_queryset
from core.backend.database.numbers import number_condition
from core.backend.registry import TABLES


def search(user, text: str, limit: int) -> list[dict]:
    projects = base_queryset(TABLES["projekte_projects"], user).select_related("organization")
    condition = Q(name__icontains=text) | Q(display_id__iexact=text) | Q(organization__name__icontains=text)
    dashed = number_condition("display_id", text)
    if dashed is not None:
        condition |= dashed
    hits = [
        {"title": project.name, "kind": "projekte.search.project", "href": f"/projekte/projekt/{project.pk}",
         "number": project.display_id, "detail": project.organization.name if project.organization_id else ""}
        for project in projects.filter(condition).order_by("-updated_at")[:limit]
    ]
    if len(hits) < limit:
        tasks = base_queryset(TABLES["projekte_tasks"], user).select_related("project")
        for task in tasks.filter(title__icontains=text).order_by("done", "-updated_at")[: limit - len(hits)]:
            hits.append({"title": task.title, "kind": "projekte.search.task",
                         "href": f"/projekte/projekt/{task.project_id}?aufgabe={task.pk}",
                         "number": task.project.display_id, "detail": task.project.name})
    return hits
