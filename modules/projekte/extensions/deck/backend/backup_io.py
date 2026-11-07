"""
Was Deck zur Sicherung beitraegt: je Projekt sein Board und (0.2) die Zuordnungen des Abgleichs - Aufgabe ↔ Karte
(`projekte_deck_cards`) und Meilenstein ↔ Stack (`projekte_deck_stacks`). Ohne sie legte der erste Abgleich
nach dem Einlesen jede Karte noch einmal an.

Exportiert wird, was das Konto sieht (Unternehmen des Projekts, `tables.follows_project`). Eingelesen wird nur,
was fehlt, und nur an Projekten, die das Konto schreiben darf: ein Projekt, das schon ein Board hat, behaelt
es; eines, das es nicht gibt, faellt weg. Eine Zuordnung nur, wenn ihr Board das des Projekts ist und die
Aufgabe (der Meilenstein) zu ihm gehoert; eine Aufgabe, die schon eine Karte hat, behaelt sie. „Alles ersetzen“ loescht nichts. Die Tabelle ist nur lesbar - ohne
Adminrecht spielt der Core sie gar nicht erst ein (`platform/backup.restorable`).
"""

from django.contrib.auth import get_user_model

from core.backend.database.db_api import base_queryset
from core.backend.platform.backup import as_int, as_time, as_uuid
from core.backend.registry import TABLES
from modules.projekte.public import Milestone, Task

from .deck import MODULE
from .models import CardLink, ProjectBoard, StackLink


class DeckBackup:
    module = MODULE
    #: Nach den Projekten.
    order = 46

    def tables(self):
        return ("projekte_deck_boards", "projekte_deck_cards", "projekte_deck_stacks")

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths):
        projects = set(base_queryset(TABLES["projekte_projects"], user, write=True).values_list("pk", flat=True))
        taken = set(ProjectBoard.objects.values_list("project_id", flat=True))
        users = set(get_user_model().objects.values_list("pk", flat=True))
        written = 0
        for row in data.get("projekte_deck_boards") or []:
            if not isinstance(row, dict):
                continue
            project = as_uuid(row.get("project_id"))
            board = as_int(row.get("board_id"), 0)
            if project not in projects or project in taken or board <= 0:
                continue
            author = as_int(row.get("user_id"), None)
            ProjectBoard.objects.create(
                project_id=project, board_id=board, board_title=str(row.get("board_title") or "")[:200],
                connection_id=str(row.get("connection_id") or "")[:36], user_id=author if author in users else None,
            )
            taken.add(project)
            written += 1
        boards = dict(ProjectBoard.objects.filter(project_id__in=projects).values_list("project_id", "board_id"))
        return {"projekte_deck_boards": written, "projekte_deck_cards": self._cards(data, boards),
                "projekte_deck_stacks": self._stacks(data, boards)}

    def _cards(self, data, boards) -> int:
        rows = [r for r in data.get("projekte_deck_cards") or [] if isinstance(r, dict)]
        tasks = dict(Task.all_objects.filter(pk__in=[as_uuid(r.get("task_id")) for r in rows if as_uuid(r.get("task_id"))],
                                             project_id__in=boards).values_list("pk", "project_id"))
        taken = set(CardLink.objects.values_list("task_id", flat=True))
        cards = set(CardLink.objects.values_list("board_id", "card_id"))
        written = 0
        for row in rows:
            task = as_uuid(row.get("task_id"))
            board, card, stack = as_int(row.get("board_id"), 0), as_int(row.get("card_id"), 0), as_int(row.get("stack_id"), 0)
            if task not in tasks or task in taken or board <= 0 or card <= 0 or stack <= 0:
                continue
            if boards.get(tasks[task]) != board or (board, card) in cards:
                continue
            CardLink.objects.create(task_id=task, board_id=board, stack_id=stack, card_id=card,
                                    card_modified=as_int(row.get("card_modified"), 0), task_modified=as_time(row.get("task_modified")),
                                    archived=row.get("archived") is True, gone=row.get("gone") is True)
            taken.add(task)
            cards.add((board, card))
            written += 1
        return written

    def _stacks(self, data, boards) -> int:
        rows = [r for r in data.get("projekte_deck_stacks") or [] if isinstance(r, dict)]
        milestones = dict(Milestone.all_objects.filter(project_id__in=boards).values_list("pk", "project_id"))
        taken = {(p, m) for p, m in StackLink.objects.values_list("project_id", "milestone_id")}
        written = 0
        for row in rows:
            project, milestone = as_uuid(row.get("project_id")), as_uuid(row.get("milestone_id"))
            board, stack = as_int(row.get("board_id"), 0), as_int(row.get("stack_id"), 0)
            if project not in boards or boards[project] != board or stack <= 0 or (project, milestone) in taken:
                continue
            if milestone is not None and milestones.get(milestone) != project:
                continue
            StackLink.objects.create(project_id=project, milestone_id=milestone, board_id=board, stack_id=stack,
                                     title=str(row.get("title") or "")[:200])
            taken.add((project, milestone))
            written += 1
        return written
