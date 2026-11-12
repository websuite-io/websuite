"""
Die Gliederung von Learn: Akademie → Kurs → Modul → Lektion, dazu der Fortschritt je Konto
(`docs/module/learn/roadmap/v0-1/bauplan.md`).

- **Kurs** ist teilbar (`core.Share`): Freigabe „lesen“ heisst lernen, „bearbeiten“ heisst mitschreiben.
- **Modul** und **Lektion** haengen direkt am Kurs (`shared_with="course"`) und gehoeren immer dem Besitzer des
  Kurses - `/api/learn` setzt ihn beim Anlegen.
- „Modul“ heisst im Code immer `LearnModule`, nie `Module` - es ist ein Kapitel eines Kurses, kein Modul der WebSuite.
- Reihenfolge ueber `position` ohne Unique-Constraint, sortiert nach (`position`, `created_at`); `api.move` schreibt
  die Positionen der Geschwister neu.
"""

import uuid

from django.conf import settings
from django.db import models

from core.backend.database.models import Owned
from core.backend.database.trash import Trashable

DRAFT, PUBLISHED = "draft", "published"
STATUSES = [(DRAFT, "Entwurf"), (PUBLISHED, "veröffentlicht")]


def empty_doc() -> dict:
    return {"schemaVersion": 1, "content": []}


class LearnAcademy(models.Model):
    """Oberster Behaelter. Ohne eigene Rechte: sichtbar, wenn ein Kurs darin sichtbar ist (oder fuer Autoren)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    #: Angelegt von - kein Besitz.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    title = models.CharField(max_length=200)
    position = models.IntegerField(default=0)

    class Meta:
        db_table = "learn_academy"
        ordering = ["position", "created_at"]

    def __str__(self):
        return self.title


class LearnCourse(Trashable, Owned):
    academy = models.ForeignKey(LearnAcademy, on_delete=models.PROTECT, related_name="courses")
    title = models.CharField(max_length=200)
    summary = models.CharField(max_length=500, blank=True, default="")
    position = models.IntegerField(default=0)

    #: Modul und Lektion haengen beide direkt am Kurs - eine Stufe genuegt dem Papierkorb.
    TRASH_WITH = ("modules", "lessons")

    class Meta:
        db_table = "learn_course"
        ordering = ["position", "created_at"]

    def __str__(self):
        return self.title


class LearnModule(Trashable, Owned):
    course = models.ForeignKey(LearnCourse, on_delete=models.CASCADE, related_name="modules")
    title = models.CharField(max_length=200)
    position = models.IntegerField(default=0)

    TRASH_WITH = ("lessons",)

    class Meta:
        db_table = "learn_module"
        ordering = ["position", "created_at"]

    def __str__(self):
        return self.title


class LearnLesson(Trashable, Owned):
    #: Vom Server gesetzt: der Kurs des Moduls - so haengt die Lektion fuers Teilen direkt am Kurs.
    course = models.ForeignKey(LearnCourse, on_delete=models.CASCADE, related_name="lessons")
    module = models.ForeignKey(LearnModule, on_delete=models.CASCADE, related_name="lessons")
    title = models.CharField(max_length=200)
    summary = models.CharField(max_length=500, blank=True, default="")
    status = models.CharField(max_length=10, choices=STATUSES, default=DRAFT)
    position = models.IntegerField(default=0)
    #: Das Dokument des Blockeditors - gespeichert nur ueber `PUT /api/learn/lessons/<id>/content`.
    content = models.JSONField(default=empty_doc)
    revision = models.IntegerField(default=1)
    updated_at = models.DateTimeField(null=True, blank=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")

    class Meta:
        db_table = "learn_lesson"
        ordering = ["position", "created_at"]

    def __str__(self):
        return self.title


class LearnProgress(models.Model):
    """Eine Lektion, die ein Konto abgehakt hat - je Konto, nie geteilt, nicht in `/api/db`."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    lesson = models.ForeignKey(LearnLesson, on_delete=models.CASCADE, related_name="progress")
    done_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "learn_progress"
        constraints = [models.UniqueConstraint(fields=["user", "lesson"], name="learn_progress_once")]
