"""
Aufgaben aus CSV oder Excel (Projekt 0.9) - ueber den Import des Core (`register_import`,
`core/backend/platform/imports.py`).

Eine Zeile ist eine Aufgabe in einem Projekt, das es schon gibt: die Spalte „Projekt“ nennt seine
Kennung (`O10012PR4`) oder seinen Namen. Ein Meilenstein, den das Projekt noch nicht hat, entsteht.

- **Projekt** nur aus dem, was das Konto beschreiben darf (`base_queryset(..., write=True)` - derselbe
  Weg wie `/api/db`: Unternehmen, Papierkorb, Rechte). Ein Name, den zwei Projekte tragen, ist ein Fehler
  der Zeile - dann die Kennung nehmen.
- **Zustaendig** nur, wer zum Team des Unternehmens **des Projekts** gehoert (Name oder E-Mail) - nie ein
  Portal-Konto; das Modell prueft es noch einmal (`Task.save`, `check_team_member`).
- **Status** als Schluessel oder Name (Deutsch, Englisch), **Termine** als `2026-10-30` oder `30.10.2026`,
  **im Portal** als ja/nein.
- **Dubletten:** gleicher Titel im selben Projekt. `update` fuellt an der gefundenen Aufgabe nur leere
  Felder.
"""

from __future__ import annotations

import re
from datetime import date

from django.db.models import Max, Q

from core.backend.database import companies
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.registry import ImportField, ImportTarget

from .models import Milestone, Task

FIELDS = (
    ImportField("project", "projekte.import.field.project", required=True,
                aliases=("projekt", "project", "projektname", "projektnummer", "projektid", "projectname", "projectid")),
    ImportField("title", "projekte.task.field.title", required=True,
                aliases=("aufgabe", "titel", "task", "title", "name", "betreff", "summary")),
    ImportField("description", "projekte.field.description",
                aliases=("beschreibung", "description", "notiz", "notes", "details", "text")),
    ImportField("status", "projekte.task.field.status", aliases=("status", "stand", "state")),
    ImportField("assigned_to", "projekte.task.field.assigned",
                aliases=("zustaendig", "zuständig", "zugewiesen", "assignee", "assignedto", "owner", "bearbeiter")),
    ImportField("milestone", "projekte.task.field.milestone", aliases=("meilenstein", "milestone", "phase")),
    ImportField("start_date", "projekte.field.start", aliases=("beginn", "start", "startdatum", "startdate", "von")),
    ImportField("due_date", "projekte.task.field.due",
                aliases=("frist", "faellig", "fällig", "faelligkeit", "fälligkeit", "due", "duedate", "deadline", "bis")),
    ImportField("portal_visible", "projekte.task.field.portal", aliases=("portal", "importal", "kunde", "sichtbar")),
)

#: Namen der Status, wie sie in Listen aus anderen Werkzeugen stehen.
STATUS_NAMES = {
    "open": Task.OPEN, "offen": Task.OPEN, "todo": Task.OPEN, "neu": Task.OPEN, "new": Task.OPEN,
    "inprogress": Task.IN_PROGRESS, "inarbeit": Task.IN_PROGRESS, "doing": Task.IN_PROGRESS, "laeuft": Task.IN_PROGRESS,
    "läuft": Task.IN_PROGRESS,
    "waiting": Task.WAITING, "wartet": Task.WAITING, "blocked": Task.WAITING, "blockiert": Task.WAITING,
    "done": Task.DONE, "erledigt": Task.DONE, "fertig": Task.DONE, "closed": Task.DONE, "abgeschlossen": Task.DONE,
}
YES = {"ja", "yes", "true", "1", "x", "wahr"}
NO = {"nein", "no", "false", "0", "", "falsch"}


def _status(raw: str) -> str:
    key = re.sub(r"[\s_-]+", "", raw.strip().lower())
    if key in STATUS_NAMES:
        return STATUS_NAMES[key]
    raise DataRuleError(tr("Unbekannter Status {status}.", status=repr(raw)))


def _date(raw: str, label: str):
    text = raw.strip()
    if not text:
        return None
    try:
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}([ T].*)?", text):
            return date.fromisoformat(text[:10])
        match = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{2}|\d{4})", text)
        if match:
            day, month, year = (int(x) for x in match.groups())
            return date(year + 2000 if year < 100 else year, month, day)
    except ValueError:
        pass
    raise DataRuleError(tr("{label}: Datum nicht lesbar - bitte 2026-10-30 oder 30.10.2026.", label=label))


def _flag(raw: str) -> bool:
    text = raw.strip().lower()
    if text in YES:
        return True
    if text in NO:
        return False
    raise DataRuleError(tr("Im Portal: bitte ja oder nein."))


def _projects(user):
    from core.backend.database.db_api import base_queryset
    from core.backend.registry import TABLES

    return base_queryset(TABLES["projekte_projects"], user, write=True)


def _project(raw: str, user):
    text = raw.strip()
    rows = list(_projects(user).filter(Q(display_id__iexact=text) | Q(name__iexact=text)).only(
        "id", "name", "display_id", "company_id")[:5])
    exact = [p for p in rows if p.display_id.lower() == text.lower()]
    if exact:
        return exact[0]
    if not rows:
        raise DataRuleError(tr("Kein Projekt {project}.", project=repr(text)))
    if len(rows) > 1:
        raise DataRuleError(tr("Mehrere Projekte heissen {project} - bitte die Kennung nehmen.", project=repr(text)))
    return rows[0]


def _person(raw: str, company_id):
    """Ein Konto des Teams im Unternehmen des Projekts - nie ein Portal-Konto (Kunde)."""
    found = companies.team_members([company_id]).filter(Q(username__iexact=raw) | Q(email__iexact=raw)).first()
    if found is None:
        raise DataRuleError(tr("Kein Konto namens {username} im Team dieses Projekts.", username=raw))
    return found.pk


def prepare(values: dict, user) -> dict:
    title = values.get("title", "").strip()[:300]
    if not title:
        raise DataRuleError(tr("Der Titel der Aufgabe fehlt."))
    if not values.get("project", "").strip():
        raise DataRuleError(tr("Das Projekt fehlt."))
    project = _project(values["project"], user)
    assigned = values.get("assigned_to", "").strip()
    return {
        "project_id": project.pk, "project_label": f"{project.display_id} {project.name}",
        "title": title, "description": values.get("description", "").strip(),
        "status": _status(values["status"]) if values.get("status", "").strip() else "",
        "assigned_to_id": _person(assigned, project.company_id) if assigned else None,
        "milestone": values.get("milestone", "").strip()[:200],
        "start_date": _date(values.get("start_date", ""), tr("Beginn")),
        "due_date": _date(values.get("due_date", ""), tr("Frist")),
        "portal_visible": _flag(values.get("portal_visible", "")) if "portal_visible" in values else None,
    }


def _tasks(user):
    from core.backend.database.db_api import base_queryset
    from core.backend.registry import TABLES

    return base_queryset(TABLES["projekte_tasks"], user, write=True)


def find(prepared: dict, user):
    found = _tasks(user).filter(project_id=prepared["project_id"], title__iexact=prepared["title"]).first()
    if found is None:
        return None
    return {"id": str(found.pk), "label": f"{prepared['project_label']} · {found.title}"}


def _milestone(project_id: str, title: str, user):
    if not title:
        return None
    found = Milestone.objects.filter(project_id=project_id, title__iexact=title).first()
    if found is not None:
        return found
    position = (Milestone.objects.filter(project_id=project_id).aggregate(m=Max("position"))["m"] or -1) + 1
    return Milestone.objects.create(user=user, project_id=project_id, title=title, position=position)


def write(prepared: dict, user, existing):
    label = f"{prepared['project_label']} · {prepared['title']}"
    if existing is not None:
        task = _tasks(user).filter(pk=existing).first()
        if task is None:
            raise DataRuleError(tr("Diese Aufgabe gibt es nicht."))
        changed = False
        for name in ("description", "assigned_to_id", "start_date", "due_date"):
            if prepared[name] and not getattr(task, name):
                setattr(task, name, prepared[name])
                changed = True
        if prepared["milestone"] and not task.milestone_id:
            task.milestone = _milestone(prepared["project_id"], prepared["milestone"], user)
            changed = True
        if changed:
            task.save()
        return {"id": str(task.pk), "label": label, "action": "updated"}

    position = (Task.objects.filter(project_id=prepared["project_id"]).aggregate(m=Max("position"))["m"] or -1) + 1
    status = prepared["status"] or Task.OPEN
    task = Task.objects.create(
        user=user, project_id=prepared["project_id"], title=prepared["title"], description=prepared["description"],
        status=status, done=status == Task.DONE, assigned_to_id=prepared["assigned_to_id"],
        milestone=_milestone(prepared["project_id"], prepared["milestone"], user),
        start_date=prepared["start_date"], due_date=prepared["due_date"], position=position,
        portal_visible=bool(prepared["portal_visible"]),
    )
    return {"id": str(task.pk), "label": label, "action": "created"}


TARGET = ImportTarget(
    name="projekte.tasks", module="projekte", label="projekte.import.title", table="projekte_tasks",
    fields=FIELDS, prepare=prepare, find=find, write=write, duplicate_key="projekte.import.duplicateKey",
)
