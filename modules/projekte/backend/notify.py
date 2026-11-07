"""
Meldungen der Glocke fuer Aufgaben (Projekt 0.8) - ueber `notify()` des Core.

- **Zugeteilt:** wer eine Aufgabe bekommt - nicht, wer sie sich selbst nimmt (`Task.save`).
- **Kommentiert:** der Zustaendige und der Verantwortliche des Projekts - nicht, wer schrieb.
- **Faellig:** der Zustaendige, je Aufgabe und Frist einmal (Zeitplan `projekte.due`, stuendlich) -
  die Wiedervorlage einer Aufgabe ist ihre Frist.

Jedes Konto schaltet jede Art fuer sich ab (`NotifySettings`, Projekt 0.9, wie bei den Tickets).

Gemeldet wird nur, wer zum Team des Unternehmens des Projekts gehoert (`team_members`, nie ein
Portal-Konto) und das Modul sieht (`notify` prueft das). Der Text ist ein Schluessel mit Titel und
Projektkennung, mehr nicht.
"""

from django.utils import timezone

from core.backend.database.companies import team_members


KINDS = ("assigned", "commented", "due")


def settings_of(user) -> dict:
    from .models import NotifySettings

    row = NotifySettings.objects.filter(user=user).first()
    return {kind: getattr(row, kind) if row else True for kind in KINDS}


def save_settings(user, body: dict) -> dict:
    from .models import NotifySettings

    values = {kind: body.get(kind) is True for kind in KINDS if kind in (body or {})}
    NotifySettings.objects.update_or_create(user=user, defaults=values)
    return settings_of(user)


def _muted(user_ids, kind: str) -> set:
    """Wer diese Art abgeschaltet hat."""
    from .models import NotifySettings

    return set(NotifySettings.objects.filter(user_id__in=user_ids, **{kind: False}).values_list("user_id", flat=True))


def _send(user_ids, task, key: str, dedupe: str = "") -> int:
    from core.backend.platform.notifications import notify

    ids = {pk for pk in user_ids if pk is not None}
    ids -= _muted(ids, key.rsplit(".", 1)[-1])
    if not ids:
        return 0
    project = task.project
    sent = 0
    for user in team_members([project.company_id]).filter(pk__in=ids):
        if notify(user, module="projekte", key=key, params={"title": task.title[:120], "project": project.display_id},
                  href=f"/projekte/projekt/{project.pk}?aufgabe={task.pk}", dedupe=dedupe):
            sent += 1
    return sent


def _author():
    from core.backend.database.history import _actor

    return _actor()


def assigned(task) -> int:
    author = _author()
    if task.assigned_to_id is None or (author is not None and author.pk == task.assigned_to_id):
        return 0
    return _send([task.assigned_to_id], task, "projekte.notify.assigned")


def commented(comment) -> int:
    task = comment.task
    people = {task.assigned_to_id, task.project.owner_id} - {comment.user_id}
    return _send(people, task, "projekte.notify.commented")


def due_tasks() -> str:
    """Zeitplan `projekte.due`: offene Aufgaben, deren Frist heute oder vorbei ist - je Frist eine Meldung."""
    from .models import Task

    today = timezone.localdate()
    from .models import NotifySettings

    muted = NotifySettings.objects.filter(due=False).values("user_id")
    rows = (Task.objects.filter(done=False, due_date__lte=today, assigned_to__isnull=False,
                                project__deleted_at__isnull=True).exclude(assigned_to_id__in=muted)
            .select_related("project").order_by("due_date")[:2000])
    sent = sum(_send([task.assigned_to_id], task, "projekte.notify.due", dedupe=f"due-{task.pk}-{task.due_date}")
               for task in rows)
    return f"{sent}"
