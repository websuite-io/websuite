"""
Die oeffentliche Schnittstelle der Projekte fuer Python - fuer das Kunden-Portal (Projekt 0.2).

Alles hier nimmt die Organisation des Kunden mit und gibt nur heraus, was zu ihr gehoert, im
Portal gezeigt werden soll (`portal_visible`) und ein Kunde lesen darf: Kennung, Name,
Beschreibung, Status, Termine, Fortschritt, die freigegebenen Meilensteine und (seit 0.8) die
freigegebenen Aufgaben mit Titel, Stand und Frist - keine Personen, keine Beschreibungen der
Aufgaben, nie Kommentare. Anhaenge (0.9) nur, wenn die Aufgabe **und** der Anhang freigegeben sind
(`customer_task_attachment`). Was im Papierkorb liegt (Core 1.3.8), sieht der Kunde nicht.
Die Pruefung steht hier und nicht beim Aufrufer, damit sie nicht vergessen werden kann. Wer hier
importiert, braucht `projekte` in `depends_on` seiner `module.json`.
"""

from django.core.exceptions import ValidationError
from django.db.models import Count, Q

from core.backend.registry.state import is_enabled
from modules.projekte.backend.attachments import detect as detect_file_type
from modules.projekte.backend.models import Milestone, Project, ProjectTemplate, Task, support_project
from modules.projekte.backend.template_parts import register_template_part
from modules.projekte.backend.numbers import project_renumbered, projects_renumbered, renumber as renumber_projects
from modules.projekte.backend.products import register_products

__all__ = [
    "ProjectNotFound", "customer_project", "customer_projects", "customer_task_attachment", "serve_attachment", "link_customer_ticket", "register_ticket_links",
    # Rechte je Zugang im Kunden-Portal (0.5): welche Projekte man einem Zugang geben kann, und zu
    # welchem Projekt ein Anliegen gehört.
    "customer_project_choices", "ticket_project_ids",
    # Nummern nach dem ID-Schema (Stufen 2 und 3, CRM 0.7) - fuer die Erweiterungen der Projekte:
    # das Produkt eines Projekts (`projekte.leistungen` meldet sich mit `register_products` an),
    # das Projekt eines Tickets (`projekte.tickets`: `ticket_project`, `support_project`), und das
    # einmalige Umstellen (`project_renumbered` je Projekt, `projects_renumbered` am Ende).
    "Project", "register_products", "support_project", "ticket_project", "project_renumbered", "projects_renumbered",
    "renumber_projects",
    # Übernahme aus NocoDB (Stufe 4): ein übernommenes Projekt wiederfinden (`leistungen.nocodb`,
    # `tickets.nocodb`), und die Nummer `PR{n}` vorher prüfen (`project_number_free`).
    "project_by_external_id", "project_number_free",
    # Bausteine (Projekt 1.0, `projekte.bausteine`): ein Meilenstein hat hoechstens einen Baustein -
    # die Erweiterung haengt Teile an Meilensteine in Vorlagen (`register_template_part`) und erkennt den
    # Typ ihrer Dateien wie die Anhaenge (`detect_file_type`, ausgeliefert mit `serve_attachment`).
    "Milestone", "register_template_part", "detect_file_type",
    # Die Demo-Daten der Bausteine haengen ihre Teile an die Beispiel-Vorlagen.
    "ProjectTemplate",
    # Bausteine im Kunden-Portal (`kundenportal.bausteine`): die Erweiterung `projekte.bausteine` meldet an,
    # wie ein Kunde die freigegebenen Fragen eines Bausteins liest und beantwortet (`register_asset_portal`);
    # das Portal fragt `asset_portal()` - ist sie aus, gibt es keinen (`None`).
    "AssetNotFound", "asset_portal", "register_asset_portal",
    # Nextcloud Deck (`projekte.deck` 0.2): Aufgaben mit Karten abgleichen - die Erweiterung hoert auf
    # `post_save` und den Papierkorb der Aufgaben und schreibt Titel und Stand von Deck zurueck.
    "Task",
]

#: Wer Tickets an Projekte haengt - die Erweiterung `projekte.tickets` meldet sich hier an
#: (`register_ticket_links`). Ohne sie (oder abgeschaltet) haben Projekte keine Tickets.
_TICKET_LINKS: dict = {}


def register_ticket_links(provider, *, module: str) -> None:
    """
    `provider.customer_tickets(project)` (Liste fuer den Kunden) und `provider.link(project, ticket_id)`
    - gilt nur, solange `module` eingeschaltet ist.
    """
    _TICKET_LINKS["provider"], _TICKET_LINKS["module"] = provider, module


def _ticket_links():
    provider = _TICKET_LINKS.get("provider")
    return provider if provider is not None and is_enabled(_TICKET_LINKS["module"]) else None


#: Wie Kunden Bausteine beantworten - die Erweiterung `projekte.bausteine` meldet sich hier an
#: (`register_asset_portal`). Ohne sie (oder abgeschaltet) gibt es im Portal keine Bausteine.
_ASSET_PORTAL: dict = {}


class AssetNotFound(LookupError):
    """Kein Baustein dieser Organisation (und dieses Unternehmens) mit dieser id - oder keiner, den das Konto sieht."""


def register_asset_portal(provider, *, module: str) -> None:
    """
    Der Anbieter fuer Bausteine im Kunden-Portal (`projekte.bausteine`, Methoden in deren `portal.py`):
    fuers Team `team_asset(user, asset_id, write=False)`, fuer den Kunden `customer_view`, `customer_save`,
    `customer_missing`, `customer_upload`, `customer_file`, `customer_delete_file` - jede mit Organisation,
    Unternehmen und den freigegebenen Fragen. Gilt nur, solange `module` eingeschaltet ist.
    """
    _ASSET_PORTAL["provider"], _ASSET_PORTAL["module"] = provider, module


def asset_portal():
    """Der angemeldete Anbieter - `None`, wenn es keinen gibt oder seine Erweiterung aus ist („aus heisst aus“)."""
    provider = _ASSET_PORTAL.get("provider")
    return provider if provider is not None and is_enabled(_ASSET_PORTAL["module"]) else None


class ProjectNotFound(LookupError):
    """Kein sichtbares Projekt dieser Organisation mit dieser id - auch wenn es eines anderer gibt."""


def _of(organization_id, company_id=None):
    """
    Die freigegebenen Projekte der Organisation - mit `company_id` (das Unternehmen des Portal-Zugangs,
    Core 1.3.5 Stufe 4) nur die dieses Unternehmens.
    """
    query = Project.objects.filter(organization_id=organization_id, portal_visible=True)
    if company_id:
        query = query.filter(company_id=company_id)
    # Gezaehlt ueber die Verknuepfung - ohne `filter` zaehlten Aufgaben im Papierkorb mit.
    alive = Q(tasks__deleted_at__isnull=True)
    return query.annotate(tasks_total=Count("tasks", filter=alive), tasks_done=Count("tasks", filter=alive & Q(tasks__done=True)))


def _out(project: Project) -> dict:
    return {
        "id": str(project.id), "number": project.display_id, "name": project.name,
        "description": project.description, "status": project.status,
        "start_date": project.start_date.isoformat() if project.start_date else None,
        "due_date": project.due_date.isoformat() if project.due_date else None,
        "closed_at": project.closed_at.isoformat() if project.closed_at else None,
        "updated_at": project.updated_at.isoformat(),
        "tasks_total": project.tasks_total, "tasks_done": project.tasks_done,
    }


def customer_projects(organization_id, company_id=None) -> list[dict]:
    """Die sichtbaren Projekte der Organisation (mit `company_id` nur die dieses Unternehmens), laufende zuerst."""
    if not organization_id:
        return []
    try:
        rows = list(_of(organization_id, company_id))
    except (ValueError, ValidationError):
        return []
    open_first = sorted(rows, key=lambda p: (p.status in (Project.DONE, Project.CANCELLED), -p.updated_at.timestamp()))
    return [_out(p) for p in open_first]


def customer_project(organization_id, project_id, company_id=None) -> dict:
    """Ein sichtbares Projekt der Organisation (und des Unternehmens) mit Meilensteinen - sonst `ProjectNotFound`."""
    try:
        project = _of(organization_id, company_id).filter(pk=project_id).first() if organization_id else None
    except (ValueError, ValidationError):
        project = None
    if project is None:
        raise ProjectNotFound(project_id)
    links = _ticket_links()
    tickets = links.customer_tickets(project) if links is not None else []
    return {
        **_out(project),
        "tickets": tickets,
        "milestones": [
            {"id": str(m.pk), "title": m.title, "done": m.done, "due_date": m.due_date.isoformat() if m.due_date else None}
            for m in project.milestones.filter(portal_visible=True)
        ],
        # Nur freigegebene Aufgaben, und von ihnen nur Titel, Stand und Frist - der Meilenstein nur, wenn
        # auch er freigegeben ist.
        "tasks": [
            {"id": str(task.pk), "title": task.title, "status": task.status, "done": task.done,
             "due_date": task.due_date.isoformat() if task.due_date else None,
             "milestone_id": str(task.milestone_id) if task.milestone_id and task.milestone.portal_visible
             and not task.milestone.in_trash else None,
             # Nur freigegebene Anhaenge (0.9) - Name, Groesse, Typ; nie, wer hochlud.
             "attachments": [{"id": str(a.pk), "name": a.name, "size": a.size, "content_type": a.content_type}
                             for a in task.attachments.all() if a.portal_visible]}
            for task in project.tasks.filter(portal_visible=True).select_related("milestone")
            .prefetch_related("attachments").order_by("position", "created_at")
        ],
    }


def customer_task_attachment(organization_id, project_id, attachment_id, company_id=None):
    """
    Ein Anhang fuers Portal (0.9): nur an einer freigegebenen Aufgabe eines freigegebenen Projekts der
    Organisation (und des Unternehmens), und nur, wenn der Anhang selbst freigegeben ist - sonst
    `ProjectNotFound`. Ausgeliefert wird er mit `serve_attachment`.
    """
    from modules.projekte.backend.models import TaskAttachment

    try:
        project = _of(organization_id, company_id).filter(pk=project_id).first() if organization_id else None
        found = (TaskAttachment.objects.filter(pk=attachment_id, portal_visible=True, task__project=project,
                                               task__portal_visible=True).first() if project else None)
    except (ValueError, ValidationError):
        found = None
    if found is None:
        raise ProjectNotFound(attachment_id)
    return found


def serve_attachment(attachment, *, download: bool = False):
    """Die Datei eines Anhangs - Bilder und PDF angezeigt, sonst Download; immer `nosniff` und `sandbox`."""
    from modules.projekte.backend.attachments import serve

    return serve(attachment, download=download)


def customer_project_choices(organization_id, company_id=None) -> list[dict]:
    """
    Die Projekte, die man einem Zugang des Kunden-Portals geben kann: die freigegebenen der Organisation
    und ihr Projekt „Support“ (auch ohne Freigabe - dorthin kommen Anliegen ohne Wahl), wenn es das schon
    gibt. `{"id", "number", "name", "support"}`, „Support“ zuerst. Mit `company_id` nur die dieses Unternehmens.
    """
    if not organization_id:
        return []
    try:
        query = Project.objects.filter(organization_id=organization_id)
        if company_id:
            query = query.filter(company_id=company_id)
        rows = list(query.filter(Q(portal_visible=True) | Q(support=True)).order_by("-support", "name"))
    except (ValueError, ValidationError):
        return []
    return [{"id": str(p.id), "number": p.display_id, "name": p.name, "support": p.support} for p in rows]


def ticket_project_ids(ticket_ids) -> dict[str, str]:
    """`{ticket_id: project_id}` - zu welchem Projekt ein Ticket gehört. Leer, wenn `projekte.tickets` aus ist."""
    links = _ticket_links()
    ids = [str(i) for i in ticket_ids if i]
    if links is None or not ids:
        return {}
    return links.project_ids(ids)


def link_customer_ticket(organization_id, project_id, ticket_id, company_id=None) -> None:
    """
    Ein neues Anliegen des Kunden einem seiner sichtbaren Projekte zuordnen. Ein Projekt, das er
    nicht sieht, ergibt `ProjectNotFound` - das Ticket bleibt dann ohne Projekt. Ist die
    Erweiterung `projekte.tickets` aus, wird nichts zugeordnet.
    """
    project = (_of(organization_id, company_id).filter(pk=project_id).first()
               if organization_id and project_id else None)
    if project is None:
        raise ProjectNotFound(project_id)
    links = _ticket_links()
    if links is not None:
        links.link(project, ticket_id)


def ticket_project(*, project_id=None, number: str = "", organization_id=None):
    """
    Das Projekt, an das ein neues Ticket kommt - fuer `projekte.tickets`: eines mit dieser id (jedes,
    das es gibt), oder eines mit dieser Kennung (`number`) an der Organisation des Tickets. `None`,
    wenn es keines gibt. Ob es zur Organisation des Tickets passt, prueft der Aufrufer.
    """
    try:
        if project_id:
            return Project.objects.filter(pk=project_id).first()
        if number and organization_id:
            return Project.objects.filter(display_id=number, organization_id=organization_id).first()
    except (ValueError, ValidationError):
        return None
    return None


def project_by_external_id(external_id) -> dict | None:
    """
    Das übernommene Projekt mit dieser Kennung drüben (NocoDB-Id): `{"id", "number", "name",
    "organization_id"}` - oder `None`.
    """
    if not external_id:
        return None
    # Auch eines im Papierkorb - ein Abgleich holt es nicht neu herein (Core 1.3.8).
    row = Project.all_objects.filter(external_id=str(external_id)).values(
        "id", "display_id", "name", "organization_id", "company_id").first()
    if row is None:
        return None
    return {"id": str(row["id"]), "number": row["display_id"], "name": row["name"],
            "organization_id": str(row["organization_id"]) if row["organization_id"] else None,
            "company_id": str(row["company_id"])}


def project_number_free(number) -> bool:
    """Ist `PR{number}` noch frei - hat kein Projekt diese Nummer?"""
    try:
        number = int(number)
    except (TypeError, ValueError):
        return False
    return number > 0 and not Project.all_objects.filter(number=number).exists()
