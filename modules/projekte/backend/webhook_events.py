"""
Die Ereignisse der Projekte - als Webhook ueber den Core (`platform/events.py`) und damit auch
im Ereignisspeicher (Grundlage fuer KPI und die Tagesspur der Zeiterfassung).

Gesendet wird, was Menschen tun: Projekt angelegt, Status gewechselt, Aufgabe erledigt. Nicht beim
Einlesen einer Sicherung (`bulk_create` sendet keine Signale) und nicht bei `raw`.
"""

from django.db.models.signals import post_init, post_save
from django.dispatch import receiver

from core.backend.platform.events import emit
from core.backend.registry import register_event

from .models import Project, Task

PROJECT = {"id": "9", "display_id": "O12PR1", "name": "Webseite neu", "status": "active", "organization_id": "12",
           "due_date": "2026-12-01", "owner": "chef", "company_id": "7"}
TASK = {"id": "77", "title": "Entwurf abstimmen", "project_id": "9", "project_name": "Webseite neu",
        "milestone_id": "", "assigned_to": "anna", "company_id": "7"}


def register() -> None:
    register_event("projekte.project.created", label="projekte.events.created", module="projekte", example=PROJECT)
    register_event("projekte.project.status_changed", label="projekte.events.statusChanged", module="projekte",
                   example={**PROJECT, "status_from": "planned", "status_to": "active"})
    register_event("projekte.task.done", label="projekte.events.taskDone", module="projekte", example=TASK)


def _str(value) -> str:
    return "" if value is None else str(value)


def project_data(project: Project) -> dict:
    return {"id": _str(project.pk), "display_id": project.display_id, "name": project.name, "status": project.status,
            "organization_id": _str(project.organization_id),
            "due_date": project.due_date.isoformat() if project.due_date else "",
            "owner": project.owner.get_username() if project.owner_id else "",
            # Je Unternehmen (Core 1.3.5): wem das Projekt gehoert - fuer Filter in Automationen und KPI.
            "company_id": _str(project.company_id)}


@receiver(post_init, sender=Project, dispatch_uid="projekte_events_project_loaded")
def remember_status(sender, instance, **kwargs):
    """Der Status beim Laden - damit `post_save` einen Wechsel erkennt."""
    instance._status_before = instance.status if instance.pk else None


@receiver(post_init, sender=Task, dispatch_uid="projekte_events_task_loaded")
def remember_done(sender, instance, **kwargs):
    instance._done_before = instance.done if instance.pk else False


@receiver(post_save, sender=Project, dispatch_uid="projekte_events_project")
def project_saved(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    if created:
        emit("projekte.project.created", project_data(instance))
    elif instance._status_before is not None and instance._status_before != instance.status:
        emit("projekte.project.status_changed",
             {**project_data(instance), "status_from": instance._status_before, "status_to": instance.status})
    instance._status_before = instance.status


@receiver(post_save, sender=Task, dispatch_uid="projekte_events_task")
def task_saved(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    if instance.done and not instance._done_before:
        emit("projekte.task.done", {
            "id": _str(instance.pk), "title": instance.title, "project_id": _str(instance.project_id),
            "project_name": instance.project.name, "milestone_id": _str(instance.milestone_id),
            "assigned_to": instance.assigned_to.get_username() if instance.assigned_to_id else "",
            # Die Aufgabe gehoert dem Unternehmen ihres Projekts (Stufe 6: Ereignisspeicher, KPI).
            "company_id": _str(instance.project.company_id),
        })
    instance._done_before = instance.done
