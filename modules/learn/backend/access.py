"""
Wer in Learn was sieht und bearbeitet - **eine** Funktion je Frage, fuer API, Medien und spaeter MCP
(`docs/module/learn/roadmap/v0-1/bauplan.md#rechte-im-einzelnen`).

- **Kurs sichtbar:** eigener Kurs oder Freigabe fuer eine Gruppe des Kontos (`core.Share`, `sharing.condition`).
- **Kurs bearbeitbar:** eigener Kurs oder Freigabe „bearbeiten“.
- **Lektion sichtbar:** Kurs sichtbar und (veroeffentlicht oder Kurs bearbeitbar); Modul und Kurs nicht im Papierkorb.
- **Modul sichtbar:** Kurs bearbeitbar, oder Kurs sichtbar und mindestens eine veroeffentlichte Lektion darin.
- **Akademie sichtbar:** mit `learn.author`, sonst mit mindestens einem sichtbaren Kurs.

Administratoren behandelt Learn wie der ganze Core: eigene und geteilte Kurse (sie haben `learn.author`).
"""

from __future__ import annotations

import uuid

from django.db.models import Exists, OuterRef, Q

from core.backend.database import sharing
from core.backend.registry.rights import has_right

from .models import PUBLISHED, LearnAcademy, LearnCourse, LearnLesson, LearnModule

AUTHOR = "learn.author"
COURSE_TABLE = "learn_course"


def is_author(user) -> bool:
    return bool(user and user.is_authenticated) and has_right(user, AUTHOR)


def _course_condition(user, *, write: bool) -> Q:
    ids = sharing.shared_ids(COURSE_TABLE, user, write=write)
    return Q(user=user) | Q(pk__in=ids)


def courses_visible(user):
    if not (user and user.is_authenticated):
        return LearnCourse.objects.none()
    return LearnCourse.objects.filter(_course_condition(user, write=False))


def courses_editable(user):
    if not (user and user.is_authenticated):
        return LearnCourse.objects.none()
    return LearnCourse.objects.filter(_course_condition(user, write=True))


def lessons_visible(user):
    """Lektionen, die das Konto sieht - Entwuerfe nur in bearbeitbaren Kursen; nichts aus dem Papierkorb."""
    editable = courses_editable(user).values("pk")
    return LearnLesson.objects.filter(
        course__in=courses_visible(user).values("pk"),
        module__deleted_at__isnull=True,
        course__deleted_at__isnull=True,
    ).filter(Q(status=PUBLISHED) | Q(course__in=editable))


def lessons_editable(user):
    return LearnLesson.objects.filter(
        course__in=courses_editable(user).values("pk"),
        module__deleted_at__isnull=True,
        course__deleted_at__isnull=True,
    )


def modules_visible(user):
    editable = courses_editable(user).values("pk")
    published = LearnLesson.objects.filter(module=OuterRef("pk"), status=PUBLISHED)
    return LearnModule.objects.filter(course__in=courses_visible(user).values("pk"), course__deleted_at__isnull=True).filter(
        Q(course__in=editable) | Exists(published)
    )


def academies_visible(user):
    if is_author(user):
        return LearnAcademy.objects.all()
    return LearnAcademy.objects.filter(pk__in=courses_visible(user).values("academy"))


def course_editable(user, course: LearnCourse) -> bool:
    return courses_editable(user).filter(pk=course.pk).exists()


# --- Medien (Ablage des Core, Ort `learn.lesson:<id>`) ---------------------------------------------------------

PLACE_PREFIX = "learn.lesson:"


def lesson_place(lesson_id) -> str:
    return f"{PLACE_PREFIX}{lesson_id}"


def _lesson_id(place: str):
    """Die Kennung der Lektion aus dem Ort - `None`, wenn er keiner von Learn ist oder keine UUID nennt."""
    if not (isinstance(place, str) and place.startswith(PLACE_PREFIX)):
        return None
    try:
        return uuid.UUID(place[len(PLACE_PREFIX):])
    except ValueError:
        return None


def media_read(user, place: str) -> bool:
    lesson_id = _lesson_id(place)
    return bool(lesson_id) and lessons_visible(user).filter(pk=lesson_id).exists()


def media_write(user, place: str) -> bool:
    lesson_id = _lesson_id(place)
    return bool(lesson_id) and lessons_editable(user).filter(pk=lesson_id).exists()
