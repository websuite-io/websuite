"""
Projektstand im Kunden-Portal (Kunden-Portal 0.3, seit 21.10.2026 eine Erweiterung).

Jede Anfrage holt zuerst Organisation und Rechte des Zugangs (`portal_scope`) und reicht die
Organisation an `modules/projekte/public/` weiter, das nur freigegebene Projekte dieser Organisation
herausgibt; davon sieht der Zugang nur die, die er nach seinen Rechten sehen darf (0.5). Eine fremde,
interne oder nicht erlaubte Projekt-id ergibt 404.

Dazu meldet die Erweiterung dem Portal, welche Projekte man einem Zugang geben kann und zu welchem
Projekt ein Anliegen gehört (`ProjectSource`, `register_project_source`).
"""

from ninja import Router
from ninja.errors import HttpError
from ninja.security import django_auth

from modules.kundenportal.public import limit_downloads, portal_scope
from modules.projekte.public import (
    ProjectNotFound,
    customer_project,
    customer_project_choices,
    customer_projects,
    customer_task_attachment,
    link_customer_ticket,
    serve_attachment,
    ticket_project_ids,
)
from core.backend.i18n import tr

router = Router(auth=django_auth)

#: Was das Team in der Kundenansicht braucht, um dasselbe zu sehen: Projekte und ihre Anliegen.
SEES = ("projekte", "tickets")


class ProjectSource:
    """Für die Rechte im Portal (`register_project_source`): Projekte zur Wahl, Projekt eines Anliegens."""

    def choices(self, organization_id, company_id) -> list[dict]:
        return customer_project_choices(organization_id, company_id)

    def ticket_projects(self, organization_id, ticket_ids) -> dict[str, str]:
        return ticket_project_ids(ticket_ids)


def summary(scope) -> str:
    """Die freigegebenen Projekte in Worten fuer die KI im Portal (`register_portal_summary`)."""
    lines = []
    for project in [p for p in customer_projects(scope.organization_id, scope.company_id)
                    if scope.allows_project(p["id"])][:20]:
        parts = [f"{project['number']} {project['name']}".strip(), tr("Status: {status}", status=project["status"])]
        if project.get("due_date"):
            parts.append(tr("fällig am {date}", date=project["due_date"]))
        if project.get("tasks_total"):
            parts.append(tr("{done} von {total} Aufgaben erledigt", done=project["tasks_done"], total=project["tasks_total"]))
        if project.get("description"):
            parts.append(str(project["description"]).strip().replace("\n", " ")[:300])
        lines.append("- " + ", ".join(parts))
    return "\n".join(lines)


@router.get("")
def projects(request):
    """Die Projekte der eigenen Organisation, die das Team fuers Portal freigegeben hat - und dieser Zugang sehen darf."""
    scope = portal_scope(request, preview_modules=SEES)
    return {"projects": [p for p in customer_projects(scope.organization_id, scope.company_id)
                         if scope.allows_project(p["id"])]}


@router.get("/{project_id}")
def project(request, project_id: str):
    scope = portal_scope(request, preview_modules=SEES)
    try:
        if not scope.allows_project(project_id):
            raise ProjectNotFound(project_id)
        return customer_project(scope.organization_id, project_id, scope.company_id)
    except ProjectNotFound as error:
        raise HttpError(404, tr("Dieses Projekt gibt es nicht.")) from error


@router.get("/{project_id}/attachments/{attachment_id}")
def attachment(request, project_id: str, attachment_id: str, download: bool = False):
    """
    Ein Anhang einer freigegebenen Aufgabe (Projekt 0.9) - nur, wenn das Team ihn selbst freigegeben hat
    (`customer_task_attachment` prueft Organisation, Unternehmen, Projekt, Aufgabe und Anhang). Gebremst
    wie Dokumente und Anhaenge der Tickets (`limit_downloads`).
    """
    scope = portal_scope(request, preview_modules=SEES)
    try:
        if not scope.allows_project(project_id):
            raise ProjectNotFound(project_id)
        found = customer_task_attachment(scope.organization_id, project_id, attachment_id, scope.company_id)
    except ProjectNotFound as error:
        raise HttpError(404, tr("Diesen Anhang gibt es nicht.")) from error
    limit_downloads(request)
    return serve_attachment(found, download=download)


def parent_of_customer_ticket(sender, organization_id, data, company_id=None, **kwargs):
    """Mit gewähltem Projekt steht es vorn in der Nummer des Anliegens (`O3305PR1T1`) - nur eines des Unternehmens."""
    project_id = data.get("project_id")
    if not project_id:
        return None
    try:
        return customer_project(organization_id, project_id, company_id)["number"]
    except ProjectNotFound:
        return None  # meldet `on_customer_ticket_created`


def on_customer_ticket_created(sender, organization_id, ticket_id, data, company_id=None, **kwargs):
    """Ein neues Anliegen mit `project_id` - an das Projekt haengen, nur an eines, das der Kunde sieht (seines Unternehmens)."""
    project_id = data.get("project_id")
    if not project_id:
        return
    try:
        link_customer_ticket(organization_id, project_id, ticket_id, company_id)
    except ProjectNotFound as error:
        # `ValueError`: das Portal legt dann nichts an und meldet es dem Kunden (400).
        raise ValueError(tr("Dieses Projekt gibt es nicht.")) from error
