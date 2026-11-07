"""
Was eine KI über MCP mit den Projekten tun kann.

Projekte sind gemeinsam: jedes Konto sieht alle. Eine Organisation sucht man mit `crm_search`;
hier wird nur ihre id gebraucht. Ein Projekt findet man über id oder Kennung (`O12PR3`).

Zusatzfelder (Core 1.3.4) kommen über `custom` - geprüft wie in `/api/db`, die Pflicht eingeschlossen.

Je Unternehmen (Core 1.3.5, Stufe 3): jedes Werkzeug sieht, was `/api/db` zeigt (`X-Company` wählt
eines); ein neues Projekt kommt ins gewählte Unternehmen, unter „Alle“ ins genannte (`company_id`).

Projekt 0.8: Aufgaben mit Status, Frist, Zuständigem (nur aus dem Team des Unternehmens - das prüft
das Modell auf jedem Weg), „Meine Aufgaben“, Kommentare, Projekt aus einer Vorlage. Kommentare und
Vorlagen gehen über dieselben Zeilen wie `/api/projekte` (`base_queryset`).
"""

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from ninja.errors import HttpError

from core.backend.database import companies
from core.backend.database.custom_fields_mcp import CUSTOM, checked, written
from core.backend.database.db_api import base_queryset
from core.backend.database.errors import DataRuleError
from core.backend.registry import TABLES, McpTool, McpToolError
from modules.crm.public import visible_organizations

from . import notify, templates
from .models import Project, Task, TaskComment
from core.backend.i18n import tr

STATUSES = dict(Project.STATUSES)
TASK_STATUSES = dict(Task.STATUSES)


def text(arguments: dict, name: str, limit: int, required=False) -> str:
    value = arguments.get(name)
    if value is None or value == "":
        if required:
            raise McpToolError(tr("{name} fehlt.", name=name))
        return ""
    if not isinstance(value, str):
        raise McpToolError(tr("{name} muss Text sein.", name=name))
    return value.strip()[:limit]


def person(username, company_id=None):
    """Ein Konto aus dem Team des Unternehmens - nie ein Portal-Konto (`companies.team_members`)."""
    if not username:
        return None
    found = companies.team_members([company_id] if company_id else []).filter(username=username).first() \
        if company_id else get_user_model().objects.filter(username=username, portal_account__isnull=True).first()
    if found is None:
        raise McpToolError(tr("Kein Konto namens {username} im Team.", username=repr(username)))
    return found


def day(arguments: dict, name: str):
    value = arguments.get(name)
    if value in (None, ""):
        return None
    from datetime import date

    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise McpToolError(tr("{name} als Datum JJJJ-MM-TT.", name=name)) from None


def find_task(user, value, *, write=False) -> Task:
    try:
        task = base_queryset(TABLES["projekte_tasks"], user, write=write).select_related(
            "milestone", "assigned_to", "project").filter(pk=value).first() if value else None
    except (ValueError, ValidationError):
        task = None
    if task is None:
        raise McpToolError(tr("Diese Aufgabe gibt es nicht. Erst projekte_get aufrufen."))
    return task


def visible_projects(user):
    """Die Projekte, die dieses Konto sieht - die seiner Unternehmen bzw. des gewaehlten, wie `/api/db`."""
    return base_queryset(TABLES["projekte_projects"], user)


def find(user, value) -> Project:
    value = str(value or "").strip()
    query = visible_projects(user).select_related("organization", "owner")
    project = query.filter(display_id__iexact=value).first()
    if project is None:
        try:
            project = query.filter(pk=value).first()
        except Exception:  # keine UUID
            project = None
    if project is None:
        raise McpToolError(tr("Ein Projekt {value} gibt es nicht. Erst projekte_list aufrufen.", value=repr(value)))
    return project


def task_out(task: Task) -> dict:
    return {"id": str(task.id), "title": task.title, "done": task.done, "status": task.status,
            "description": task.description,
            "milestone": task.milestone.title if task.milestone_id else None,
            "assigned_to": task.assigned_to.get_username() if task.assigned_to_id else None,
            "start_date": task.start_date.isoformat() if task.start_date else None,
            "due_date": task.due_date.isoformat() if task.due_date else None,
            "project": {"id": str(task.project_id), "number": task.project.display_id}}


def project_out(project: Project, *, tasks=False) -> dict:
    out = {
        "id": str(project.id), "number": project.display_id, "name": project.name,
        "description": project.description, "status": project.status, "status_label": STATUSES[project.status],
        "organization": {"id": str(project.organization_id), "name": project.organization.name} if project.organization_id else None,
        "owner": project.owner.get_username() if project.owner_id else None,
        "company": project.company.name,
        "due_date": project.due_date.isoformat() if project.due_date else None,
        "tasks_open": project.tasks.filter(done=False).count(), "tasks_done": project.tasks.filter(done=True).count(),
    }
    if tasks:
        out["tasks"] = [task_out(t) for t in project.tasks.select_related("milestone", "assigned_to")]
        out["milestones"] = [{"title": m.title, "done": m.done, "due_date": m.due_date.isoformat() if m.due_date else None}
                             for m in project.milestones.all()]
    return out


def projekte_list(user, arguments):
    query = visible_projects(user).select_related("organization", "owner")
    if arguments.get("organization_id"):
        query = query.filter(organization_id=arguments["organization_id"])
    if not arguments.get("include_closed"):
        query = query.exclude(status__in=(Project.DONE, Project.CANCELLED))
    return {"projects": [project_out(p) for p in query[:100]]}


def projekte_get(user, arguments):
    project = find(user, arguments.get("project_id"))
    return {**project_out(project, tasks=True), "custom": written("projekte_projects", project, {})}


def projekte_create(user, arguments):
    status = text(arguments, "status", 20) or Project.PLANNED
    if status not in STATUSES:
        raise McpToolError(tr("Status {status} gibt es nicht: {statuses}.", status=repr(status), statuses=', '.join(STATUSES)))
    organization_id = arguments.get("organization_id") or None
    if organization_id:
        try:
            known = visible_organizations(user).filter(pk=organization_id).exists()
        except (ValueError, ValidationError):
            known = False
        if not known:
            raise McpToolError(tr("Diese Organisation gibt es nicht. Erst crm_search aufrufen."))
    try:
        company = companies.creation_company(user, arguments.get("company_id") or None)
    except HttpError as error:
        raise McpToolError(error.message) from error
    custom = checked("projekte_projects", arguments, user, creating=True)
    try:
        with transaction.atomic():
            project = _create_project(user, arguments, company, organization_id, status)
    except DataRuleError as error:
        raise McpToolError(str(error)) from error
    return {**project_out(Project.objects.select_related("organization", "owner").get(pk=project.pk)),
            "custom": written("projekte_projects", project, custom)}


def _create_project(user, arguments, company, organization_id, status):
    """Projekt und Vorlage in einem Schritt - scheitert die Vorlage, entsteht auch kein Projekt."""
    project = Project.objects.create(
        user=user, company=company, name=text(arguments, "name", 200, required=True),
        description=text(arguments, "description", 20000),
        organization_id=organization_id, status=status,
        owner=person(arguments.get("owner"), company.pk), product_id=arguments.get("product_id") or None,
    )
    if arguments.get("template_id"):
        try:
            template = base_queryset(TABLES["projekte_templates"], user).filter(
                pk=arguments["template_id"], company_id=project.company_id).first()
        except (ValueError, ValidationError):
            template = None
        if template is None:
            raise McpToolError(tr("Diese Vorlage gibt es nicht. Erst projekte_templates aufrufen."))
        templates.apply_template(project, template, user)
    return project


def _task_status(arguments):
    status = text(arguments, "status", 20)
    if status and status not in TASK_STATUSES:
        raise McpToolError(tr("Status {status} gibt es nicht: {statuses}.", status=repr(status),
                              statuses=", ".join(TASK_STATUSES)))
    return status


def projekte_add_task(user, arguments):
    project = find(user, arguments.get("project_id"))
    try:
        task = Task.objects.create(project=project, user=user, title=text(arguments, "title", 300, required=True),
                                   description=text(arguments, "description", 20000),
                                   status=_task_status(arguments) or Task.OPEN,
                                   start_date=day(arguments, "start_date"), due_date=day(arguments, "due_date"),
                                   assigned_to=person(arguments.get("assigned_to"), project.company_id))
    except DataRuleError as error:
        raise McpToolError(str(error)) from error
    return task_out(task)


def projekte_update_task(user, arguments):
    task = find_task(user, arguments.get("task_id"), write=True)
    if "title" in arguments:
        task.title = text(arguments, "title", 300, required=True)
    if "description" in arguments:
        task.description = text(arguments, "description", 20000)
    status = _task_status(arguments)
    if status:
        task.status = status
    if "assigned_to" in arguments:
        task.assigned_to = person(arguments.get("assigned_to"), task.project.company_id)
    for name in ("start_date", "due_date"):
        if name in arguments:
            setattr(task, name, day(arguments, name))
    try:
        task.save()
    except DataRuleError as error:
        raise McpToolError(str(error)) from error
    return task_out(task)


def projekte_complete_task(user, arguments):
    task = find_task(user, arguments.get("task_id"), write=True)
    task.done = arguments.get("done", True) is not False
    task.save()
    return task_out(task)


def projekte_my_tasks(user, arguments):
    """Die offenen Aufgaben des Kontos über alle Projekte, die es sieht - nach Frist."""
    query = base_queryset(TABLES["projekte_tasks"], user).filter(assigned_to=user).select_related(
        "milestone", "assigned_to", "project")
    if not arguments.get("include_done"):
        query = query.filter(done=False)
    rows = sorted(query[:200], key=lambda t: (t.due_date is None, t.due_date or "", t.position))
    return {"tasks": [task_out(t) for t in rows]}


def projekte_comment_task(user, arguments):
    task = find_task(user, arguments.get("task_id"), write=True)
    comment = TaskComment.objects.create(task=task, user=user, body=text(arguments, "body", 10_000, required=True))
    notify.commented(comment)
    return {"id": str(comment.pk), "task_id": str(task.pk), "body": comment.body}


def projekte_templates(user, arguments):
    rows = base_queryset(TABLES["projekte_templates"], user)
    return {"templates": [{"id": str(t.pk), "name": t.name, "description": t.description,
                           "milestones": sum(1 for e in t.items if e.get("title")),
                           "tasks": sum(len(e.get("tasks") or []) for e in t.items)} for t in rows[:100]]}


PROJECT = {"type": "string", "description": "id oder Kennung des Projekts (O12P1PR3)"}
DATES = {"start_date": {"type": ["string", "null"], "description": "JJJJ-MM-TT"},
         "due_date": {"type": ["string", "null"], "description": "Frist, JJJJ-MM-TT"}}

TOOLS = [
    McpTool(
        name="projekte_list", title="Projekte auflisten",
        description="Laufende Projekte, auf Wunsch einer Organisation (id aus crm_search) und mit abgeschlossenen.",
        input_schema={"type": "object", "properties": {
            "organization_id": {"type": "string"}, "include_closed": {"type": "boolean"}}},
        handler=projekte_list,
    ),
    McpTool(
        name="projekte_get", title="Projekt lesen",
        description="Ein Projekt mit Meilensteinen und Aufgaben.",
        input_schema={"type": "object", "properties": {"project_id": PROJECT}, "required": ["project_id"]},
        handler=projekte_get,
    ),
    McpTool(
        name="projekte_create", title="Projekt anlegen", writes=True,
        description="Ein Projekt an einer Organisation anlegen; Status planned, active, paused, done, cancelled. "
                    "Zusatzfelder (auch Pflichtfelder) in custom.",
        input_schema={"type": "object", "properties": {
            "name": {"type": "string"}, "description": {"type": "string"}, "organization_id": {"type": "string"},
            "status": {"type": "string", "enum": list(STATUSES)}, "owner": {"type": "string", "description": "Benutzername"},
            "product_id": {"type": "string", "description": "id eines Produkts aus den Leistungen - steht dann als P… in der Nummer"},
            "company_id": {"type": "string", "description": "Unternehmen, wenn der Zugang mehrere sieht - ohne das gewählte"},
            "template_id": {"type": "string", "description": "id einer Vorlage aus projekte_templates - bringt Meilensteine und Aufgaben mit"},
            "custom": CUSTOM},
            "required": ["name"]},
        handler=projekte_create,
    ),
    McpTool(
        name="projekte_add_task", title="Aufgabe anlegen", writes=True,
        description="Eine Aufgabe an einem Projekt anlegen; zuständig nur jemand aus dem Team (Benutzername).",
        input_schema={"type": "object", "properties": {
            "project_id": PROJECT, "title": {"type": "string"}, "description": {"type": "string"},
            "assigned_to": {"type": "string", "description": "Benutzername"},
            "status": {"type": "string", "enum": list(TASK_STATUSES)}, **DATES},
            "required": ["project_id", "title"]},
        handler=projekte_add_task,
    ),
    McpTool(
        name="projekte_update_task", title="Aufgabe ändern", writes=True,
        description="Titel, Beschreibung, Status (open, in_progress, waiting, done), Zuständigen oder Termine "
                    "einer Aufgabe ändern - nur genannte Felder.",
        input_schema={"type": "object", "properties": {
            "task_id": {"type": "string"}, "title": {"type": "string"}, "description": {"type": "string"},
            "assigned_to": {"type": ["string", "null"], "description": "Benutzername, null: niemand"},
            "status": {"type": "string", "enum": list(TASK_STATUSES)}, **DATES},
            "required": ["task_id"]},
        handler=projekte_update_task,
    ),
    McpTool(
        name="projekte_my_tasks", title="Meine Aufgaben",
        description="Die offenen Aufgaben des Kontos über alle Projekte, nach Frist.",
        input_schema={"type": "object", "properties": {"include_done": {"type": "boolean"}}},
        handler=projekte_my_tasks,
    ),
    McpTool(
        name="projekte_comment_task", title="Aufgabe kommentieren", writes=True,
        description="Einen Kommentar an eine Aufgabe schreiben - nur für das Team, nie im Kunden-Portal.",
        input_schema={"type": "object", "properties": {"task_id": {"type": "string"}, "body": {"type": "string"}},
                      "required": ["task_id", "body"]},
        handler=projekte_comment_task,
    ),
    McpTool(
        name="projekte_templates", title="Vorlagen für Projekte",
        description="Die Vorlagen (Meilensteine mit Aufgaben), aus denen projekte_create ein Projekt anlegt.",
        input_schema={"type": "object", "properties": {}},
        handler=projekte_templates,
    ),
    McpTool(
        name="projekte_complete_task", title="Aufgabe abhaken", writes=True,
        description="Eine Aufgabe als erledigt markieren (done=false öffnet sie wieder).",
        input_schema={"type": "object", "properties": {"task_id": {"type": "string"}, "done": {"type": "boolean"}},
                      "required": ["task_id"]},
        handler=projekte_complete_task,
    ),
]
