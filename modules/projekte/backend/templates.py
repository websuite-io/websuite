"""
Vorlagen fuer Projekte (Projekt 0.8) - Meilensteine mit Aufgaben, die ein neues Projekt mitbringt.

Eine Vorlage (`ProjectTemplate`) traegt ihre Eintraege als JSON (`items`); `clean_items` prueft sie auf
jedem Weg (`/api/db`, MCP, Sicherung, „Als Vorlage speichern“): nur bekannte Felder, Text gekuerzt,
hoechstens `MAX_MILESTONES` Meilensteine und `MAX_TASKS` Aufgaben. Termine stehen als Abstand in Tagen
zum Beginn des Projekts (`offset_days`) - so passt eine Vorlage zu jedem Projekt.

`apply_template` legt die Eintraege an einem Projekt an (hinten an, was schon da ist), `from_project`
macht aus einem Projekt eine Vorlage. Ein Meilenstein kann `ext` tragen - Teile von Erweiterungen
(`template_parts.py`, etwa die Bausteine von `projekte.bausteine`). Beide pruefen nichts an Rechten - das tun die Aufrufer
(`api.py`, `mcp_tools.py`) mit `base_queryset`, wie `/api/db`.
"""

from datetime import date, timedelta

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

from .template_parts import apply_parts, clean_ext, collect_parts

MAX_MILESTONES = 50
MAX_TASKS = 500
MAX_OFFSET = 3650


def _text(value, limit: int) -> str:
    return str(value or "").strip()[:limit] if isinstance(value, (str, int, float)) else ""


def _offset(value):
    if value in (None, ""):
        return None
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return max(-MAX_OFFSET, min(MAX_OFFSET, number))


def clean_items(items) -> list[dict]:
    """Die Eintraege einer Vorlage in fester Form - `DataRuleError`, wenn es zu viele sind."""
    if items in (None, ""):
        return []
    if not isinstance(items, list):
        raise DataRuleError(tr("Eine Vorlage ist eine Liste von Meilensteinen."))
    if len(items) > MAX_MILESTONES:
        raise DataRuleError(tr("Höchstens {count} Meilensteine je Vorlage.", count=MAX_MILESTONES))
    out, total = [], 0
    for entry in items:
        if not isinstance(entry, dict):
            continue
        tasks = []
        for task in entry.get("tasks") or []:
            if not isinstance(task, dict) or not _text(task.get("title"), 300):
                continue
            tasks.append({"title": _text(task.get("title"), 300), "description": _text(task.get("description"), 5000),
                          "offset_days": _offset(task.get("offset_days"))})
        total += len(tasks)
        if total > MAX_TASKS:
            raise DataRuleError(tr("Höchstens {count} Aufgaben je Vorlage.", count=MAX_TASKS))
        cleaned = {"title": _text(entry.get("title"), 200), "offset_days": _offset(entry.get("offset_days")),
                   "portal_visible": entry.get("portal_visible") is not False, "tasks": tasks}
        # Was Erweiterungen an den Meilenstein haengen (`template_parts.py`) - nur mit Titel, nur angemeldet.
        ext = clean_ext(entry.get("ext")) if cleaned["title"] else {}
        if ext:
            cleaned["ext"] = ext
        out.append(cleaned)
    return out


def _day(start: date, offset):
    return start + timedelta(days=offset) if offset is not None else None


def apply_template(project, template, user) -> dict:
    """Die Meilensteine und Aufgaben der Vorlage am Projekt anlegen - `{"milestones": n, "tasks": n}`."""
    from .models import Milestone, Task

    start = project.start_date or timezone.localdate()
    with transaction.atomic():
        milestone_at = (Milestone.objects.filter(project=project).aggregate(m=Max("position"))["m"] or -1) + 1
        task_at = (Task.objects.filter(project=project).aggregate(m=Max("position"))["m"] or -1) + 1
        milestones = tasks = 0
        for entry in clean_items(template.items):
            milestone = None
            if entry["title"]:
                milestone = Milestone.objects.create(
                    user=user, project=project, title=entry["title"], position=milestone_at,
                    due_date=_day(start, entry["offset_days"]), portal_visible=entry["portal_visible"])
                milestone_at += 1
                milestones += 1
                apply_parts(milestone, entry.get("ext"))
            for task in entry["tasks"]:
                Task.objects.create(user=user, project=project, milestone=milestone, title=task["title"],
                                    description=task["description"], position=task_at,
                                    due_date=_day(start, task["offset_days"]))
                task_at += 1
                tasks += 1
    return {"milestones": milestones, "tasks": tasks}


def from_project(project, name: str, user):
    """Eine neue Vorlage aus den Meilensteinen und Aufgaben des Projekts (im Unternehmen des Projekts)."""
    from .models import ProjectTemplate

    start = project.start_date

    def offset(day):
        return (day - start).days if day and start else None

    tasks = list(project.tasks.all().order_by("position", "created_at"))
    items = []
    for milestone in project.milestones.all().order_by("position", "created_at"):
        entry = {"title": milestone.title, "offset_days": offset(milestone.due_date),
                 "portal_visible": milestone.portal_visible,
                 "tasks": [{"title": t.title, "description": t.description, "offset_days": offset(t.due_date)}
                           for t in tasks if t.milestone_id == milestone.pk]}
        ext = collect_parts(milestone)
        if ext:
            entry["ext"] = ext
        items.append(entry)
    loose = [t for t in tasks if t.milestone_id is None or t.milestone_id not in {m.pk for m in project.milestones.all()}]
    if loose:
        items.append({"title": "", "offset_days": None, "portal_visible": True,
                      "tasks": [{"title": t.title, "description": t.description, "offset_days": offset(t.due_date)}
                                for t in loose]})
    name = (name or "").strip()[:200] or project.name
    from . import products

    # Das Produkt nur, solange `projekte.leistungen` an ist - sonst nimmt die Vorlage keines an.
    product_id = project.product_id if products.provider() is not None else None
    return ProjectTemplate.objects.create(user=user, company_id=project.company_id, name=name,
                                          description=project.description[:5000], product_id=product_id,
                                          items=items)
