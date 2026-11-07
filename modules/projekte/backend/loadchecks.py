"""
Messpunkte der Projekte fuer den Leistungstest (Core 1.3.8, `register_load_check`). Ziel: 20 000 Projekte.
"""


def _tasks(context):
    from .models import Project

    project = Project.objects.order_by("-number").values_list("pk", flat=True).first()
    return f"/api/db/projekte_tasks?project_id=eq.{project}&order=position" if project else None


CHECKS = [
    {"name": "projekte.list", "label": "Projekte: Liste (laufend, 50, mit Zahl)",
     "path": "/api/db/projekte_projects?count=exact&status=eq.active&order=due_date&limit=50", "max_ms": 1000,
     "max_queries": 15},
    {"name": "projekte.list.search", "label": "Projekte: Suche in der Liste",
     "path": "/api/db/projekte_projects?count=exact&q=Webseite&order=name&limit=50", "max_ms": 1000, "max_queries": 15},
    {"name": "projekte.tasks", "label": "Projekte: Aufgaben eines Projekts", "path": _tasks, "max_ms": 300, "max_queries": 15},
]
