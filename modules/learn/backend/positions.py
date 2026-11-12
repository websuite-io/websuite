"""Reihenfolge in Learn: was aus dem Papierkorb zurueckkommt, steht am Ende seiner Geschwister."""

from __future__ import annotations

from django.db.models import Max

from .models import LearnCourse, LearnLesson, LearnModule

#: Modell -> Feld des Elternteils.
PARENTS = {LearnCourse: "academy_id", LearnModule: "course_id", LearnLesson: "module_id"}


def to_end(sender, ids, **kwargs) -> None:
    parent = PARENTS.get(sender)
    if parent is None:
        return
    for row in sender.objects.filter(pk__in=ids).order_by("position", "created_at"):
        siblings = sender.objects.filter(**{parent: getattr(row, parent)}).exclude(pk=row.pk)
        top = siblings.aggregate(top=Max("position"))["top"]
        sender.all_objects.filter(pk=row.pk).update(position=0 if top is None else top + 1)
