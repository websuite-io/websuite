"""Messpunkt von `projekte.deck` fuer den Leistungstest (Core 1.3.8, `register_load_check`)."""


def _project(context):
    """Das Projekt mit den meisten Karten - dort ist die Liste der Karten (`cards`) am laengsten."""
    from django.db.models import Count

    from .models import CardLink

    row = (CardLink.objects.values("task__project_id").annotate(n=Count("id")).order_by("-n")
           .values_list("task__project_id", flat=True).first())
    return f"/api/projekte/deck/projects/{row}" if row else None


CHECKS = [
    {"name": "projekte.deck.project", "label": "Deck: Board und Karten eines Projekts", "path": _project,
     "max_ms": 300, "max_queries": 10},
]
