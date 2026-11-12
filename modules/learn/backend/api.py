"""
`/api/learn` - die Gliederung von Learn: Akademien, Kurse, Module, Lektionen (`docs/module/learn/roadmap/v0-1/bauplan.md`).

Jede Antwort geht ueber `access.py`. Unsichtbar und unbekannt sind dasselbe 404; wer nur lesen darf, bekommt bei
einem Schreibzugriff ebenfalls 404. Fehlt `learn.author` beim Anlegen einer Akademie oder eines Kurses: 403.
Modul und Lektion gehoeren immer dem Besitzer ihres Kurses - auch wenn ein Mitschreiber sie anlegt.
"""

from __future__ import annotations

from django.db import transaction
from django.db.models import Count, Max, Q
from ninja import Router, Schema, Status
from ninja.errors import HttpError

from core.backend.i18n import tr
from core.backend.registry.rights import require_right

from . import access
from .models import PUBLISHED, STATUSES, LearnAcademy, LearnCourse, LearnLesson, LearnModule, LearnProgress

router = Router()

TITLE_MAX = 200
SUMMARY_MAX = 500


def _not_found():
    return HttpError(404, tr("Nicht gefunden"))


def _get(queryset, pk):
    try:
        found = queryset.filter(pk=pk).first()
    except Exception:  # noqa: BLE001 - eine kaputte Kennung ist dasselbe wie eine unbekannte
        found = None
    if found is None:
        raise _not_found()
    return found


def _title(value: str | None) -> str:
    title = (value or "").strip()
    if not title:
        raise HttpError(400, tr("Der Titel fehlt."))
    if len(title) > TITLE_MAX:
        raise HttpError(400, tr("Der Titel ist zu lang (höchstens {max} Zeichen).", max=TITLE_MAX))
    return title


def _summary(value: str | None) -> str:
    summary = (value or "").strip()
    if len(summary) > SUMMARY_MAX:
        raise HttpError(400, tr("Der Kurztext ist zu lang (höchstens {max} Zeichen).", max=SUMMARY_MAX))
    return summary


def _next_position(queryset) -> int:
    top = queryset.aggregate(top=Max("position"))["top"]
    return 0 if top is None else top + 1


def _renumber(siblings, moved, index: int) -> list:
    """`moved` an Stelle `index` (nach dem Entfernen, auf 0..n geklemmt), alle Positionen lueckenlos neu."""
    rest = [row for row in siblings if row.pk != moved.pk]
    index = max(0, min(int(index), len(rest)))
    rest.insert(index, moved)
    for position, row in enumerate(rest):
        if row.position != position or row is moved:
            row.position = position
            type(row).all_objects.filter(pk=row.pk).update(position=position)
    return rest


# --- Antworten ---------------------------------------------------------------------------------------------------

def _course_info(course: LearnCourse, user, *, published: int = 0, done: int = 0) -> dict:
    return {
        "id": str(course.pk), "academy": str(course.academy_id), "title": course.title, "summary": course.summary,
        "position": course.position, "owner": course.user_id == user.pk,
        "editable": access.course_editable(user, course), "lessons": published, "done": done,
    }


def _first_image(content) -> str | None:
    """Das erste Bild einer Lektion - Vorschaubild der Karte beim Lernen."""
    for block in (content.get("content") if isinstance(content, dict) else None) or []:
        if isinstance(block, dict) and block.get("type") == "image":
            media_id = (block.get("attrs") or {}).get("media")
            if isinstance(media_id, str) and media_id:
                return media_id
    return None


def _lesson_info(lesson: LearnLesson, user, done: set) -> dict:
    return {
        "id": str(lesson.pk), "module": str(lesson.module_id), "title": lesson.title, "summary": lesson.summary,
        "status": lesson.status, "position": lesson.position, "done": lesson.pk in done,
        "image": _first_image(lesson.content),
    }


# --- Akademien ---------------------------------------------------------------------------------------------------

class AcademyIn(Schema):
    title: str


@router.get("/academies")
def academies(request):
    """Sichtbare Akademien mit ihren sichtbaren Kursen, Zahl der veroeffentlichten Lektionen und eigenem Fortschritt."""
    user = request.user
    visible_lessons = access.lessons_visible(user)
    courses = access.courses_visible(user).annotate(
        published=Count("lessons", filter=Q(lessons__in=visible_lessons.filter(status=PUBLISHED)), distinct=True),
        done=Count("lessons__progress", filter=Q(lessons__progress__user=user,
                                                  lessons__in=visible_lessons.filter(status=PUBLISHED)), distinct=True),
    )
    by_academy: dict = {}
    for course in courses:
        by_academy.setdefault(course.academy_id, []).append(
            _course_info(course, user, published=course.published, done=course.done))
    return {
        "author": access.is_author(user),
        "academies": [
            {"id": str(a.pk), "title": a.title, "position": a.position, "courses": by_academy.get(a.pk, [])}
            for a in access.academies_visible(user)
        ],
    }


@router.post("/academies", response={201: dict})
def create_academy(request, payload: AcademyIn):
    require_right(request.user, access.AUTHOR)
    academy = LearnAcademy.objects.create(title=_title(payload.title), user=request.user,
                                          position=_next_position(LearnAcademy.objects.all()))
    return Status(201, {"id": str(academy.pk), "title": academy.title, "position": academy.position, "courses": []})


@router.patch("/academies/{academy_id}")
def rename_academy(request, academy_id: str, payload: AcademyIn):
    require_right(request.user, access.AUTHOR)
    academy = _get(LearnAcademy.objects.all(), academy_id)
    academy.title = _title(payload.title)
    academy.save(update_fields=["title"])
    return {"id": str(academy.pk), "title": academy.title}


@router.delete("/academies/{academy_id}", response={204: None})
def delete_academy(request, academy_id: str):
    require_right(request.user, access.AUTHOR)
    academy = _get(LearnAcademy.objects.all(), academy_id)
    # „Leer“ heisst: kein Kurs, auch keiner im Papierkorb - sonst haengt dort etwas ohne Akademie.
    if LearnCourse.all_objects.filter(academy=academy).exists():
        raise HttpError(409, tr("In dieser Akademie gibt es noch Kurse (auch im Papierkorb)."))
    academy.delete()
    return Status(204, None)


# --- Kurse -------------------------------------------------------------------------------------------------------

class CourseIn(Schema):
    academy: str
    title: str
    summary: str = ""


class CoursePatch(Schema):
    title: str | None = None
    summary: str | None = None


class MoveIn(Schema):
    index: int
    module: str | None = None


@router.post("/courses", response={201: dict})
def create_course(request, payload: CourseIn):
    require_right(request.user, access.AUTHOR)
    academy = _get(LearnAcademy.objects.all(), payload.academy)
    course = LearnCourse.objects.create(
        academy=academy, user=request.user, title=_title(payload.title), summary=_summary(payload.summary),
        position=_next_position(LearnCourse.all_objects.filter(academy=academy)),
    )
    return Status(201, _course_info(course, request.user))


@router.patch("/courses/{course_id}")
def change_course(request, course_id: str, payload: CoursePatch):
    course = _get(access.courses_editable(request.user), course_id)
    if payload.title is not None:
        course.title = _title(payload.title)
    if payload.summary is not None:
        course.summary = _summary(payload.summary)
    course.save(update_fields=["title", "summary"])
    return _course_info(course, request.user)


@router.delete("/courses/{course_id}", response={204: None})
def delete_course(request, course_id: str):
    """In den Papierkorb, mit Modulen und Lektionen - nur der Besitzer (wie Teilen)."""
    course = _get(access.courses_visible(request.user), course_id)
    if course.user_id != request.user.pk:
        raise HttpError(403, tr("Einen Kurs löschen darf nur, wem er gehört."))
    course.delete()
    return Status(204, None)


@router.post("/courses/{course_id}/move")
def move_course(request, course_id: str, payload: MoveIn):
    require_right(request.user, access.AUTHOR)
    course = _get(access.courses_editable(request.user), course_id)
    with transaction.atomic():
        LearnAcademy.objects.select_for_update().filter(pk=course.academy_id).first()
        siblings = list(LearnCourse.objects.filter(academy_id=course.academy_id))
        order = _renumber(siblings, course, payload.index)
    return {"order": [str(row.pk) for row in order]}


@router.get("/courses/{course_id}/tree")
def tree(request, course_id: str):
    """Module und Lektionen (ohne Inhalt) - Lernende nur Sichtbares, mit eigenem Fortschritt."""
    user = request.user
    course = _get(access.courses_visible(user), course_id)
    lessons = list(access.lessons_visible(user).filter(course=course))
    done = set(LearnProgress.objects.filter(user=user, lesson__in=[lesson.pk for lesson in lessons])
               .values_list("lesson_id", flat=True))
    by_module: dict = {}
    for lesson in lessons:
        by_module.setdefault(lesson.module_id, []).append(_lesson_info(lesson, user, done))
    modules = access.modules_visible(user).filter(course=course)
    return {
        "course": _course_info(course, user),
        "modules": [
            {"id": str(m.pk), "title": m.title, "position": m.position, "lessons": by_module.get(m.pk, [])}
            for m in modules
        ],
    }


# --- Module ------------------------------------------------------------------------------------------------------

class ModuleIn(Schema):
    course: str
    title: str


class TitleIn(Schema):
    title: str


@router.post("/modules", response={201: dict})
def create_module(request, payload: ModuleIn):
    course = _get(access.courses_editable(request.user), payload.course)
    module = LearnModule.objects.create(
        course=course, user_id=course.user_id, title=_title(payload.title),
        position=_next_position(LearnModule.all_objects.filter(course=course)),
    )
    return Status(201, {"id": str(module.pk), "title": module.title, "position": module.position, "lessons": []})


def _editable_module(user, module_id):
    return _get(LearnModule.objects.filter(course__in=access.courses_editable(user).values("pk")), module_id)


@router.patch("/modules/{module_id}")
def rename_module(request, module_id: str, payload: TitleIn):
    module = _editable_module(request.user, module_id)
    module.title = _title(payload.title)
    module.save(update_fields=["title"])
    return {"id": str(module.pk), "title": module.title}


@router.delete("/modules/{module_id}", response={204: None})
def delete_module(request, module_id: str):
    _editable_module(request.user, module_id).delete()
    return Status(204, None)


@router.post("/modules/{module_id}/move")
def move_module(request, module_id: str, payload: MoveIn):
    module = _editable_module(request.user, module_id)
    with transaction.atomic():
        LearnCourse.objects.select_for_update().filter(pk=module.course_id).first()
        order = _renumber(list(LearnModule.objects.filter(course_id=module.course_id)), module, payload.index)
    return {"order": [str(row.pk) for row in order]}


# --- Lektionen ---------------------------------------------------------------------------------------------------

class LessonIn(Schema):
    module: str
    title: str


class LessonPatch(Schema):
    title: str | None = None
    summary: str | None = None
    status: str | None = None


@router.post("/lessons", response={201: dict})
def create_lesson(request, payload: LessonIn):
    module = _editable_module(request.user, payload.module)
    lesson = LearnLesson.objects.create(
        course_id=module.course_id, module=module, user_id=module.user_id, title=_title(payload.title),
        position=_next_position(LearnLesson.all_objects.filter(module=module)),
    )
    return Status(201, _lesson_info(lesson, request.user, set()))


def _editable_lesson(user, lesson_id) -> LearnLesson:
    return _get(access.lessons_editable(user), lesson_id)


@router.patch("/lessons/{lesson_id}")
def change_lesson(request, lesson_id: str, payload: LessonPatch):
    """Titel, Kurztext, Status - `revision` aendert sich dabei nicht (die gehoert dem Inhalt)."""
    lesson = _editable_lesson(request.user, lesson_id)
    if payload.title is not None:
        lesson.title = _title(payload.title)
    if payload.summary is not None:
        lesson.summary = _summary(payload.summary)
    if payload.status is not None:
        if payload.status not in dict(STATUSES):
            raise HttpError(400, tr("Diesen Status gibt es nicht."))
        if payload.status == PUBLISHED:
            from .content import check_publishable

            check_publishable(lesson.content)
        lesson.status = payload.status
    lesson.save(update_fields=["title", "summary", "status"])
    return _lesson_info(lesson, request.user, set())


@router.delete("/lessons/{lesson_id}", response={204: None})
def delete_lesson(request, lesson_id: str):
    _editable_lesson(request.user, lesson_id).delete()
    return Status(204, None)


@router.post("/lessons/{lesson_id}/move")
def move_lesson(request, lesson_id: str, payload: MoveIn):
    """Innerhalb des Moduls oder in ein anderes Modul **desselben** Kurses."""
    lesson = _editable_lesson(request.user, lesson_id)
    target = lesson.module
    if payload.module and payload.module != str(lesson.module_id):
        target = _editable_module(request.user, payload.module)
        if target.course_id != lesson.course_id:
            raise HttpError(400, tr("Lektionen lassen sich nur innerhalb eines Kurses verschieben."))
    with transaction.atomic():
        LearnCourse.objects.select_for_update().filter(pk=lesson.course_id).first()
        old_module = lesson.module_id
        if target.pk != old_module:
            LearnLesson.all_objects.filter(pk=lesson.pk).update(module=target)
            lesson.module = target
            for position, row in enumerate(LearnLesson.objects.filter(module_id=old_module).exclude(pk=lesson.pk)):
                LearnLesson.all_objects.filter(pk=row.pk).update(position=position)
        order = _renumber(list(LearnLesson.objects.filter(module_id=target.pk)), lesson, payload.index)
    return {"module": str(target.pk), "order": [str(row.pk) for row in order]}


# --- Inhalt und Fortschritt (Schritt 2) --------------------------------------------------------------------------

class ContentIn(Schema):
    content: dict
    revision: int


def _ordered_lessons(user, course_id):
    """Die sichtbaren Lektionen eines Kurses in Lesereihenfolge: Modul, dann Lektion."""
    return list(access.lessons_visible(user).filter(course_id=course_id).select_related("module").order_by(
        "module__position", "module__created_at", "position", "created_at"))


def _brief(lesson) -> dict | None:
    return {"id": str(lesson.pk), "title": lesson.title} if lesson else None


def _module_brief(module, ordered) -> dict:
    """Ein Modul mit seiner ersten sichtbaren Lektion - dorthin fuehrt „naechstes Modul“."""
    first = next((row for row in ordered if row.module_id == module.pk), None)
    return {"id": str(module.pk), "title": module.title, "lesson": str(first.pk) if first else None}


@router.get("/lessons/{lesson_id}")
def lesson(request, lesson_id: str):
    """Eine Lektion mit Inhalt und `revision`, dazu vorige/naechste Lektion und voriges/naechstes Modul."""
    user = request.user
    found = _get(access.lessons_visible(user).select_related("module", "course"), lesson_id)
    ordered = _ordered_lessons(user, found.course_id)
    index = next(i for i, row in enumerate(ordered) if row.pk == found.pk)
    modules = list(access.modules_visible(user).filter(course_id=found.course_id))
    module_index = next((i for i, m in enumerate(modules) if m.pk == found.module_id), None)
    editable = access.course_editable(user, found.course)
    return {
        "id": str(found.pk), "title": found.title, "summary": found.summary, "status": found.status,
        "content": found.content, "revision": found.revision, "editable": editable,
        "updated_at": found.updated_at.isoformat() if found.updated_at else None,
        "course": {"id": str(found.course_id), "title": found.course.title},
        "module": {"id": str(found.module_id), "title": found.module.title},
        "done": LearnProgress.objects.filter(user=user, lesson=found).exists(),
        "previous": _brief(ordered[index - 1] if index > 0 else None),
        "next": _brief(ordered[index + 1] if index + 1 < len(ordered) else None),
        "previous_module": _module_brief(modules[module_index - 1], ordered) if module_index else None,
        "next_module": _module_brief(modules[module_index + 1], ordered)
        if module_index is not None and module_index + 1 < len(modules) else None,
    }


@router.put("/lessons/{lesson_id}/content", response={200: dict, 409: dict})
def save_content(request, lesson_id: str, payload: ContentIn):
    """
    Den Inhalt speichern - nur, wenn `revision` die des Servers ist (sonst 409 mit dessen Fassung). In einer
    Transaktion: pruefen (`blockdoc.validate`), schreiben, Medien zuordnen (`media.sync`). Ein `DataRuleError`
    (zu gross, fremde Datei) wird 400 mit dem Satz, nichts ist gespeichert.
    """
    from django.db.models import F
    from django.utils import timezone

    from core.backend.database.errors import DataRuleError
    from core.backend.platform import blockdoc, media

    user = request.user
    found = _editable_lesson(user, lesson_id)
    try:
        doc = blockdoc.validate(payload.content)
        with transaction.atomic():
            now = timezone.now()
            changed = LearnLesson.all_objects.filter(pk=found.pk, revision=payload.revision).update(
                content=doc, revision=F("revision") + 1, updated_at=now, updated_by=user)
            if not changed:
                fresh = LearnLesson.all_objects.select_related("updated_by").get(pk=found.pk)
                return Status(409, {
                    "detail": tr("Diese Lektion hat inzwischen jemand anderes gespeichert."),
                    "content": fresh.content, "revision": fresh.revision,
                    "updated_at": fresh.updated_at.isoformat() if fresh.updated_at else None,
                    "updated_by_name": fresh.updated_by.get_username() if fresh.updated_by else "",
                })
            media.sync(user, access.lesson_place(found.pk), doc)
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error
    return {"revision": payload.revision + 1, "content": doc, "updated_at": now.isoformat()}


@router.put("/lessons/{lesson_id}/progress", response={204: None})
def mark_done(request, lesson_id: str):
    found = _get(access.lessons_visible(request.user), lesson_id)
    LearnProgress.objects.get_or_create(user=request.user, lesson=found)
    return Status(204, None)


@router.delete("/lessons/{lesson_id}/progress", response={204: None})
def mark_open(request, lesson_id: str):
    found = _get(access.lessons_visible(request.user), lesson_id)
    LearnProgress.objects.filter(user=request.user, lesson=found).delete()
    return Status(204, None)
