"""
Vorlagen des Dashboards (0.4) in Sicherung, Suche und Leistungstest - die Beiträge an den Core.
"""

from __future__ import annotations

from django.db.models import Q

from core.backend.database.db_api import base_queryset
from core.backend.registry import TABLES

from .models import BoardTemplate

TABLE = "dashboard_templates"


class TemplatesBackup:
    """
    Die eigenen Vorlagen in der Sicherung des Kontos. Geteilte fremde Vorlagen stehen in der Sicherung
    ihres Besitzers. Eingelesen wird, was fehlt (gleiche Kennung = dieselbe Vorlage); jede Zeile geht
    durch `full_clean` und `pre_save` (`state.check_template`) wie über `/api/db`.
    """

    module = "dashboard"
    order = 70

    def tables(self):
        return (TABLE,)

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        BoardTemplate.objects.filter(user=user).delete()

    def restore(self, user, data, open_file, written_paths):
        from core.backend.platform.backup import as_time, as_uuid

        rows = data.get(TABLE) or []
        existing = set(BoardTemplate.objects.values_list("pk", flat=True))
        count = 0
        for row in rows:
            if not isinstance(row, dict):
                continue
            pk = as_uuid(row.get("id"))
            if pk is not None and pk in existing:
                continue
            template = BoardTemplate(
                user=user,
                name=str(row.get("name") or "")[:80],
                description=str(row.get("description") or "")[:200],
                widgets=row.get("widgets") if isinstance(row.get("widgets"), list) else [],
                default_since=as_time(row.get("default_since")),
            )
            if pk is not None:
                template.pk = pk
            template.save()
            count += 1
        return {TABLE: count} if count else {}


def search(user, text: str, limit: int) -> list[dict]:
    """Vorlagen nach Name und Beschreibung - eigene und für die Gruppen des Kontos freigegebene."""
    templates = base_queryset(TABLES[TABLE], user)
    condition = Q(name__icontains=text) | Q(description__icontains=text)
    return [
        {"title": template.name, "kind": "dashboard.search.template", "href": f"/dashboard?vorlage={template.pk}",
         "detail": template.description}
        for template in templates.filter(condition).order_by("-updated_at")[:limit]
    ]


CHECKS = [
    {"name": "dashboard.templates", "label": "Dashboard: Vorlagen (eigene und geteilte)",
     "path": "/api/db/dashboard_templates?order=name&limit=100", "max_ms": 500, "max_queries": 15},
]
