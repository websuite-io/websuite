"""
Was Learn zur Sicherung beitraegt (`docs/module/learn/roadmap/v0-1/bauplan.md#sicherung`).

- **Hinaus:** die eigenen Kurse mit ihren Modulen und Lektionen (sie gehoeren immer dem Kursbesitzer), die Akademien
  dieser Kurse und der eigene Fortschritt. Medien sichert der Core (`register_media_access` meldet ihren Beitrag an,
  `order` 995 - nach diesen Zeilen).
- **Herein** nur, was fehlt; eine vorhandene Zeile bleibt. Kurse, Module und Lektionen nur mit `learn.author`; der
  Inhalt geht durch `blockdoc.validate` (ohne `media.sync` - die Medien kommen erst danach), `revision` beginnt bei 1,
  Positionen kommen ans Ende. Fortschritt nur zu Lektionen, die das Konto sieht.
- **„Alles ersetzen“** loescht in Learn nichts: Kurse gehen ueber den Papierkorb, nicht ueber eine Sicherung.
"""

from __future__ import annotations

from django.db.models import Max

from core.backend.database.errors import DataRuleError
from core.backend.database.tables import Table
from core.backend.platform import blockdoc
from core.backend.platform.backup import as_uuid

from . import access
from .models import STATUSES, LearnAcademy, LearnCourse, LearnLesson, LearnModule, LearnProgress, empty_doc
from .tables import TABLES

PROGRESS = Table(LearnProgress, ("id", "user_id", "lesson_id", "done_at"), readonly=("id", "user_id", "done_at"))


def _end(queryset) -> int:
    top = queryset.aggregate(top=Max("position"))["top"]
    return 0 if top is None else top + 1


def _text(value, limit: int) -> str:
    return str(value or "").strip()[:limit]


class LearnBackup:
    module = "learn"
    #: Nach den Modulen, auf die nichts zeigt; vor den Medien des Core (995).
    order = 60

    def tables(self):
        return ("learn_academy", "learn_course", "learn_module", "learn_lesson", "learn_progress")

    def export(self, user):
        courses = LearnCourse.objects.filter(user=user)
        yield "learn_academy", TABLES["learn_academy"], LearnAcademy.objects.filter(pk__in=courses.values("academy"))
        yield "learn_course", TABLES["learn_course"], courses
        yield "learn_module", TABLES["learn_module"], LearnModule.objects.filter(course__in=courses)
        yield "learn_lesson", TABLES["learn_lesson"], LearnLesson.objects.filter(course__in=courses)
        yield "learn_progress", PROGRESS, LearnProgress.objects.filter(user=user)

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths) -> dict[str, int]:
        written = {"learn_academy": 0, "learn_course": 0, "learn_module": 0, "learn_lesson": 0, "learn_progress": 0}
        if access.is_author(user):
            self._structure(user, data, written)
        visible = set(access.lessons_visible(user).values_list("pk", flat=True))
        done = set(LearnProgress.objects.filter(user=user).values_list("lesson_id", flat=True))
        for row in data.get("learn_progress") or []:
            lesson = as_uuid(row.get("lesson_id")) if isinstance(row, dict) else None
            if lesson in visible and lesson not in done:
                LearnProgress.objects.create(user=user, lesson_id=lesson)
                done.add(lesson)
                written["learn_progress"] += 1
        return {name: count for name, count in written.items() if count}

    def _structure(self, user, data, written) -> None:
        academies = set(LearnAcademy.objects.values_list("pk", flat=True))
        for row in data.get("learn_academy") or []:
            pk = as_uuid(row.get("id")) if isinstance(row, dict) else None
            title = _text(row.get("title"), 200) if isinstance(row, dict) else ""
            if pk is None or pk in academies or not title:
                continue
            LearnAcademy.objects.create(id=pk, title=title, user=user, position=_end(LearnAcademy.objects.all()))
            academies.add(pk)
            written["learn_academy"] += 1

        # Nur eigene Kurse nehmen Module und Lektionen auf - in einen fremden Kurs schreibt keine Sicherung.
        known_courses = set(LearnCourse.all_objects.values_list("pk", flat=True))
        own = set(LearnCourse.all_objects.filter(user=user).values_list("pk", flat=True))
        for row in data.get("learn_course") or []:
            pk = as_uuid(row.get("id")) if isinstance(row, dict) else None
            academy = as_uuid(row.get("academy_id")) if isinstance(row, dict) else None
            title = _text(row.get("title"), 200) if isinstance(row, dict) else ""
            if pk is None or pk in known_courses or academy not in academies or not title:
                continue
            LearnCourse.objects.create(id=pk, academy_id=academy, user=user, title=title,
                                       summary=_text(row.get("summary"), 500),
                                       position=_end(LearnCourse.all_objects.filter(academy_id=academy)))
            known_courses.add(pk)
            own.add(pk)
            written["learn_course"] += 1

        known_modules = dict(LearnModule.all_objects.values_list("pk", "course_id"))
        for row in data.get("learn_module") or []:
            pk = as_uuid(row.get("id")) if isinstance(row, dict) else None
            course = as_uuid(row.get("course_id")) if isinstance(row, dict) else None
            title = _text(row.get("title"), 200) if isinstance(row, dict) else ""
            if pk is None or pk in known_modules or course not in own or not title:
                continue
            LearnModule.objects.create(id=pk, course_id=course, user=user, title=title,
                                       position=_end(LearnModule.all_objects.filter(course_id=course)))
            known_modules[pk] = course
            written["learn_module"] += 1

        known_lessons = set(LearnLesson.all_objects.values_list("pk", flat=True))
        statuses = dict(STATUSES)
        for row in data.get("learn_lesson") or []:
            pk = as_uuid(row.get("id")) if isinstance(row, dict) else None
            module = as_uuid(row.get("module_id")) if isinstance(row, dict) else None
            title = _text(row.get("title"), 200) if isinstance(row, dict) else ""
            course = known_modules.get(module)
            if pk is None or pk in known_lessons or course not in own or not title:
                continue
            try:
                content = blockdoc.validate(row.get("content") or empty_doc())
            except DataRuleError:
                content = empty_doc()
            status = row.get("status") if row.get("status") in statuses else "draft"
            LearnLesson.objects.create(
                id=pk, course_id=course, module_id=module, user=user, title=title,
                summary=_text(row.get("summary"), 500), status=status, content=content, revision=1,
                position=_end(LearnLesson.all_objects.filter(module_id=module)),
            )
            known_lessons.add(pk)
            written["learn_lesson"] += 1
