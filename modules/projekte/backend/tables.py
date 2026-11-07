"""
Die Tabellen der Projekte - gemeinsam (`scope="shared"`) wie im CRM, alle schreibbar.

Die Liste zeigt den Fortschritt; gezaehlt wird im Browser aus `projekte_tasks` fuer die Projekte
der Seite (eine Abfrage), nicht am Server je Zeile.

Je Unternehmen (Core 1.3.5, Stufe 3): die Projekte tragen ihr Unternehmen (`company_scoped`),
Meilensteine und Aufgaben folgen dem Projekt (`company_filter`).

Projekt 0.8: Verlauf je Feld und Papierkorb (Core 1.3.8) fuer Projekte, Meilensteine und Aufgaben;
Kommentare an Aufgaben nur lesbar (geschrieben wird ueber `/api/projekte/...`, damit nur der
Schreibende loescht); Vorlagen je Unternehmen.
"""

from core.backend.database.tables import Table

from .models import Milestone, Project, ProjectTemplate, Task, TaskAttachment, TaskComment


def follows_project(queryset, ids):
    """Meilensteine und Aufgaben gehoeren dem Unternehmen ihres Projekts."""
    return queryset.filter(project__company_id__in=ids)


def follows_task(queryset, ids):
    """Kommentare gehoeren dem Unternehmen des Projekts ihrer Aufgabe."""
    return queryset.filter(task__project__company_id__in=ids)

PROJECT_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "number", "display_id", "closed_at",
    "name", "description", "status", "start_date", "due_date", "owner_id", "organization_id", "portal_visible",
    # Nummern Stufe 2: das Produkt aus den Leistungen (nur die Kennung) und das Projekt „Support“.
    "product_id", "support",
    # Woher es übernommen wurde (Nummern Stufe 4) - nur lesbar, die Übernahme setzt es.
    "external_id",
    # Abgeleitet - fuer die Liste, ohne zweite Abfrage.
    "organization_name", "organization_display_id",
)

MILESTONE_COLUMNS = ("id", "user_id", "created_at", "project_id", "title", "due_date", "done", "position",
                     "portal_visible")

TASK_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "project_id", "milestone_id", "title", "description",
    "done", "done_at", "assigned_to_id", "due_date", "position",
    # Projekt 0.8: Board, Beginn, im Portal - und fuer „Meine Aufgaben“ das Projekt ohne zweite Abfrage.
    "status", "start_date", "portal_visible", "project_name", "project_display_id", "project_status",
)

COMMENT_COLUMNS = ("id", "user_id", "created_at", "task_id", "body")

#: Anhaenge (0.9) - `file` ist der Pfad fuer die Sicherung; ausgeliefert wird nur ueber `/api/projekte/attachments/{id}`.
ATTACHMENT_COLUMNS = ("id", "user_id", "created_at", "task_id", "file", "name", "size", "content_type", "portal_visible")

TEMPLATE_COLUMNS = ("id", "user_id", "created_at", "updated_at", "name", "description", "product_id", "items")

TABLES = {
    "projekte_projects": Table(
        Project,
        PROJECT_COLUMNS,
        readonly=("id", "user_id", "created_at", "updated_at", "number", "display_id", "closed_at", "support",
                  "external_id"),
        # Nummer, Kennung und Support prueft `backup_io.py`.
        restore_checked=("number", "display_id", "closed_at", "support"),
        scope="shared",
        column_source={"organization_name": "organization.name", "organization_display_id": "organization.display_id"},
        search=("name", "description", "display_id", "organization__name"),
        # Zusatzfelder des Core (Einstellungen → Zusatzfelder, Core 1.3.4).
        customizable=True,
        label="projekte.title",
        label_columns=("display_id", "name"),
        row_href="/projekte/projekt/{id}",
        company_scoped=True,
        # Verlauf je Feld und Papierkorb (Core 1.3.8): mit dem Projekt gehen Meilensteine und Aufgaben.
        history=True,
        trash=True,
        # Regeln ohne Code (Core 1.3.4).
        rule_columns={"status": {"label": "projekte.field.status", "choices": {
            "planned": "projekte.status.planned", "active": "projekte.status.active",
            "paused": "projekte.status.paused", "done": "projekte.status.done",
            "cancelled": "projekte.status.cancelled"}}},
    ),
    "projekte_milestones": Table(Milestone, MILESTONE_COLUMNS, scope="shared", company_scoped=True,
                                 company_filter=follows_project, history=True, trash=True,
                                 label="projekte.backup.milestones", label_columns=("title",)),
    "projekte_tasks": Table(
        Task,
        TASK_COLUMNS,
        readonly=("id", "user_id", "created_at", "updated_at", "done_at"),
        restore_checked=("done_at",),
        scope="shared",
        search=("title", "description"),
        column_source={"project_name": "project.name", "project_display_id": "project.display_id",
                       "project_status": "project.status"},
        company_scoped=True,
        company_filter=follows_project,
        history=True,
        trash=True,
        label="projekte.backup.tasks",
        label_columns=("title",),
    ),
    # Nur lesbar: geschrieben und geloescht wird ueber `/api/projekte/tasks/{id}/comments` (`api.py`).
    "projekte_task_comments": Table(
        TaskComment,
        COMMENT_COLUMNS,
        readonly=COMMENT_COLUMNS,
        scope="shared",
        read_only=True,
        company_scoped=True,
        company_filter=follows_task,
    ),
    # Nur lesbar: hochgeladen, umgeschaltet und entfernt wird ueber `/api/projekte/...` (`api.py`).
    "projekte_task_attachments": Table(
        TaskAttachment,
        ATTACHMENT_COLUMNS,
        readonly=ATTACHMENT_COLUMNS,
        scope="shared",
        read_only=True,
        company_scoped=True,
        company_filter=follows_task,
    ),
    "projekte_templates": Table(
        ProjectTemplate,
        TEMPLATE_COLUMNS,
        readonly=("id", "user_id", "created_at", "updated_at"),
        scope="shared",
        search=("name", "description"),
        company_scoped=True,
        label="projekte.templates.title",
        label_columns=("name",),
    ),
}
