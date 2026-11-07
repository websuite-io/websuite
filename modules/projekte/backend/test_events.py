"""Ereignisse der Projekte: angelegt, Status gewechselt, Aufgabe erledigt - auch im Ereignisspeicher."""

import pytest
from django.contrib.auth import get_user_model

from core.backend.database.actor import acting_as
from core.backend.platform.models import EventRecord

from .models import Project, Task


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


def test_projekt_status_und_aufgabe(db, django_capture_on_commit_callbacks):
    anna = get_user_model().objects.create_user("anna")
    with django_capture_on_commit_callbacks(execute=True), acting_as(anna):
        project = Project.objects.create(name="Webseite neu", user=anna)
        project.status = Project.ACTIVE
        project.save()
        project.save()  # ohne Wechsel kein zweites Ereignis
        task = Task.objects.create(project=project, title="Entwurf")
        task.done = True
        task.save()
        task.save()  # schon erledigt: kein zweites
    rows = list(EventRecord.objects.order_by("id").values_list("kind", "subject_type", "subject_id"))
    assert rows == [
        ("projekte.project.created", "projekte.project", str(project.pk)),
        ("projekte.project.status_changed", "projekte.project", str(project.pk)),
        ("projekte.task.done", "projekte.task", str(task.pk)),
    ]
    status = EventRecord.objects.get(kind="projekte.project.status_changed")
    assert (status.properties["status_from"], status.properties["status_to"]) == ("planned", "active")
    assert status.actor_id == anna.pk
