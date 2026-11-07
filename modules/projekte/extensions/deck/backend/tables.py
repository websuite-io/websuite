"""
Die Boards der Projekte und (0.2) die Zuordnungen Aufgabe ↔ Karte und Meilenstein ↔ Stack in `/api/db` - nur
lesen (geschrieben wird ueber `/api/projekte/deck`, wo Deck das Board bestaetigt, und vom Abgleich) und nur
fuer Projekte der eigenen Unternehmen. Gebraucht fuer die Sicherung.
"""

from core.backend.database.tables import Table

from .models import CardLink, ProjectBoard, StackLink

COLUMNS = ("id", "user_id", "created_at", "updated_at", "project_id", "connection_id", "board_id", "board_title")


def follows_project(queryset, ids):
    """Ein Board gehoert dem Unternehmen seines Projekts (Core 1.3.5)."""
    return queryset.filter(project__company_id__in=ids)


CARD_COLUMNS = ("id", "created_at", "task_id", "board_id", "stack_id", "card_id", "card_modified", "task_modified",
                "archived", "gone")
STACK_COLUMNS = ("id", "project_id", "milestone_id", "board_id", "stack_id", "title")


def follows_task(queryset, ids):
    return queryset.filter(task__project__company_id__in=ids)


TABLES = {
    "projekte_deck_boards": Table(
        ProjectBoard,
        COLUMNS,
        readonly=COLUMNS,
        scope="shared",
        read_only=True,
        company_scoped=True,
        company_filter=follows_project,
    ),
    "projekte_deck_cards": Table(
        CardLink,
        CARD_COLUMNS,
        readonly=CARD_COLUMNS,
        scope="shared",
        read_only=True,
        company_scoped=True,
        company_filter=follows_task,
    ),
    "projekte_deck_stacks": Table(
        StackLink,
        STACK_COLUMNS,
        readonly=STACK_COLUMNS,
        scope="shared",
        read_only=True,
        company_scoped=True,
        company_filter=follows_project,
    ),
}
