"""
Die Tabellen von Learn in `/api/db` - fuer Papierkorb, Sicherung und Lesen durch Autoren.

Alle mit `read_right="learn.author"`: ohne das Recht sieht ein Konto auf **keinem** Weg ab `base_queryset` etwas
(`/api/db`, Suche, MCP, Export, Verlauf) - Lernende lesen nur ueber `/api/learn/` (`access.py`), das Entwuerfe
ausblendet. Aendern laesst sich hier nur `title`/`summary`; Gliederung, Status, Reihenfolge und Inhalt gehen ueber
`/api/learn/` (Reihenfolge, Besitzer der Kinder, `blockdoc.validate`, `media.sync`). `learn_progress` steht nicht
hier.
"""

from core.backend.database.tables import Table

from .access import AUTHOR
from .models import LearnAcademy, LearnCourse, LearnLesson, LearnModule

COURSE_COLUMNS = ("id", "user_id", "created_at", "academy_id", "title", "summary", "position")
MODULE_COLUMNS = ("id", "user_id", "created_at", "course_id", "title", "position")
LESSON_COLUMNS = ("id", "user_id", "created_at", "course_id", "module_id", "title", "summary", "status", "position",
                  "content", "revision", "updated_at", "updated_by_id")

TABLES = {
    "learn_academy": Table(
        LearnAcademy, ("id", "user_id", "created_at", "title", "position"), scope="shared", read_right=AUTHOR,
        readonly=("id", "user_id", "created_at", "position"), label="learn.backup.academies",
    ),
    "learn_course": Table(
        LearnCourse, COURSE_COLUMNS, sharable=True, trash=True, read_right=AUTHOR,
        readonly=("id", "user_id", "created_at", "academy_id", "position"),
        restore_checked=("academy_id", "position"), search=("title", "summary"), label="learn.backup.courses",
    ),
    "learn_module": Table(
        LearnModule, MODULE_COLUMNS, shared_with="course", trash=True, read_right=AUTHOR,
        readonly=("id", "user_id", "created_at", "course_id", "position"),
        restore_checked=("course_id", "position"), label="learn.backup.modules",
    ),
    "learn_lesson": Table(
        LearnLesson, LESSON_COLUMNS, shared_with="course", trash=True, read_right=AUTHOR,
        readonly=("id", "user_id", "created_at", "course_id", "module_id", "status", "position", "content", "revision",
                  "updated_at", "updated_by_id"),
        restore_checked=("course_id", "module_id", "status", "position", "content", "revision"),
        search=("title", "summary"), label="learn.backup.lessons",
    ),
}
