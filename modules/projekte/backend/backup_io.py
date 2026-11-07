"""
Was die Projekte zur Sicherung beitragen - nach dem Muster der Tickets.

Exportiert wird alles (die Projekte gehoeren dem Team). Eingelesen wird nur, was fehlt;
„Alles ersetzen" loescht nichts. Kennungen kommen aus der Datei; eine Organisation, die es
nicht gibt, faellt weg.
"""

import re

from django.contrib.auth import get_user_model

from core.backend.database.companies import first_company, restore_company
from core.backend.platform.backup import as_int, as_time, as_uuid
from modules.crm.public import organization_fits_company

from . import products
from .models import Milestone, Project, ProjectTemplate, Task, TaskAttachment, TaskComment, compose
from .templates import clean_items


def _date(value):
    moment = as_time(value)
    if moment is not None:
        return moment.date()
    try:
        from datetime import date

        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


class ProjekteBackup:
    module = "projekte"
    order = 42

    def tables(self):
        return ("projekte_projects", "projekte_milestones", "projekte_tasks", "projekte_task_comments",
                "projekte_templates", "projekte_task_attachments")

    def _attachments(self, user):
        """
        Die Anhaenge, deren Zeilen die Sicherung dieses Kontos enthaelt - dieselbe Grenze wie
        `backup.export_tables` (Leserecht, Unternehmen des Kontos, Papierkorb); nie mehr Dateien als Zeilen.
        """
        from ninja.errors import HttpError

        from core.backend.database.companies import member_ids
        from core.backend.database.db_api import hidden_columns
        from core.backend.registry import TABLES

        table = TABLES["projekte_task_attachments"]
        try:
            hidden_columns(table, user)
        except HttpError:
            return TaskAttachment.objects.none()
        return table.limit_companies(TaskAttachment.objects.all(), member_ids(user))

    def files(self, user):
        """Die Dateien der Anhaenge (0.9) - unter dem Pfad, der in der Zeile steht (`file`)."""
        for attachment in self._attachments(user).exclude(file="").iterator():
            yield attachment.file.name, attachment.file

    def file_stats(self, user):
        from django.db.models import Count, Sum

        stats = self._attachments(user).aggregate(count=Count("id"), bytes=Sum("size"))
        return stats["count"] or 0, stats["bytes"] or 0

    def clear(self, user):
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths):
        known_companies: dict = {}

        def company_of(value):
            """Das Unternehmen der Zeile - meist schon vom Core gesetzt (`with_companies`), sonst wie dort."""
            key = str(value or "")
            if key not in known_companies:
                known_companies[key] = as_uuid(restore_company(user, value) or first_company().pk)
            return known_companies[key]

        users = set(get_user_model().objects.values_list("pk", flat=True))
        Organization = Project._meta.get_field("organization").related_model
        organizations = set(Organization.objects.values_list("pk", flat=True))
        # Die Kennung der Organisation - eine Kennung aus der Datei gilt nur, wenn sie dazu passt.
        prefixes = dict(Organization.objects.values_list("pk", "display_id"))
        provider = products.provider()
        product_numbers: dict = {}

        def product_number(product_id) -> str:
            """`P1001` zum Produkt - leer, wenn es das Produkt hier nicht gibt (oder `projekte.leistungen` aus ist)."""
            if product_id is None or provider is None:
                return ""
            if product_id not in product_numbers:
                product_numbers[product_id] = provider.product_number(product_id) or ""
            return product_numbers[product_id]

        # `all_objects`: eine Zeile im Papierkorb hat der Core schon zurueckgeholt (`backup.untrash`), oder
        # das Konto erreicht sie nicht - dann bleibt sie, wo sie ist (keine zweite mit derselben Kennung).
        projects = set(Project.all_objects.values_list("pk", flat=True))
        milestones = set(Milestone.all_objects.values_list("pk", flat=True))
        tasks = set(Task.all_objects.values_list("pk", flat=True))
        # Angehaengt wird nur an Zeilen der Unternehmen des Kontos (wie `with_companies`) - eine Kennung
        # aus der Datei, die das Konto nicht erreicht, legt dort nichts an. Meilenstein -> Projekt, damit
        # eine Aufgabe nur einen Meilenstein ihres Projekts bekommt (wie `Task.save`).
        from core.backend.database.companies import member_ids

        reachable_projects = set(Project.all_objects.filter(company_id__in=member_ids(user)).values_list("pk", flat=True))
        milestone_project = dict(Milestone.all_objects.filter(project_id__in=reachable_projects)
                                 .values_list("pk", "project_id"))
        reachable_tasks = set(Task.all_objects.filter(project_id__in=reachable_projects).values_list("pk", flat=True))
        statuses = dict(Project.STATUSES)
        task_statuses = dict(Task.STATUSES)
        skipped = 0

        def person(value):
            pk = as_int(value, None)
            return pk if pk in users else None

        # Nummern Stufe 2: `PR{n}` zaehlt ueber alle - eine Nummer aus der Datei bleibt nur, wenn
        # sie frei ist und zur Kennung passt; sonst vergibt `Project.save` eine neue.
        taken_numbers = set(Project.all_objects.exclude(number=None).values_list("number", flat=True))
        # Je Unternehmen (Core 1.3.5): „Support“ gibt es je Organisation und Unternehmen; `company_id` setzt der Core.
        with_support = set(Project.all_objects.filter(support=True).values_list("organization_id", "company_id"))
        # `external_id` ist eindeutig, wo nicht leer - eine vergebene Kennung faellt weg. Ohne Adminrecht
        # steht sie gar nicht erst in `data` (`backup.restorable`: in `/api/db` nur lesbar).
        externals = set(Project.all_objects.exclude(external_id="").values_list("external_id", flat=True))
        new_projects = []
        for row in data.get("projekte_projects") or []:
            pk = as_uuid(row.get("id"))
            if pk is None or pk in projects:
                skipped += pk is not None
                continue
            org = as_uuid(row.get("organization_id"))
            company = company_of(row.get("company_id"))
            org = org if org in organizations and organization_fits_company(org, company) else None
            # Ein Produkt nur, wenn es das hier gibt - sonst faellt es weg.
            product = as_uuid(row.get("product_id"))
            product_code = product_number(product)
            if not product_code:
                product = None
            number = as_int(row.get("number"), None)
            display_id = str(row.get("display_id") or "")[:40]
            # Nur eine Kennung nach der Regel `O{org}[P{produkt}]PR{n}` mit der Organisation und dem
            # Produkt der Zeile - eine praeparierte Datei belegt keine fremde Kennung (wie bei den Tickets).
            own = prefixes.get(org, "") if org is not None else ""
            fits = (bool(number) and bool(re.fullmatch(r"[A-Za-z0-9]{1,40}", display_id))
                    and display_id in {compose(own, "", number), compose(own, product_code, number)})
            if not number or number in taken_numbers or not fits:
                number, display_id = None, ""
            support = row.get("support") is True and org is not None and (org, company) not in with_support
            external = str(row.get("external_id") or "")[:100]
            if external in externals:
                external = ""
            project = Project(
                id=pk, user_id=person(row.get("user_id")) or user.pk, company_id=company,
                organization_id=org, number=number, display_id=display_id,
                product_id=product,
                name=str(row.get("name") or "")[:200] or "Ohne Namen", description=str(row.get("description") or ""),
                status=row.get("status") if row.get("status") in statuses else Project.PLANNED,
                start_date=_date(row.get("start_date")), due_date=_date(row.get("due_date")),
                owner_id=person(row.get("owner_id")), closed_at=as_time(row.get("closed_at")),
                portal_visible=row.get("portal_visible") is True,
                external_id=external,
            )
            project.support = support
            new_projects.append(project)
            projects.add(pk)
            reachable_projects.add(pk)
            if number:
                taken_numbers.add(number)
            if support:
                with_support.add((org, company))
            if external:
                externals.add(external)
        # Verantwortlich nur, wer zum Team des Unternehmens gehoert (Projekt 0.8) - sonst bleibt es leer.
        from core.backend.database.companies import team_members

        team_of: dict = {}
        for project in new_projects:
            if project.owner_id is None:
                continue
            if project.company_id not in team_of:
                team_of[project.company_id] = set(team_members([project.company_id]).values_list("pk", flat=True))
            if project.owner_id not in team_of[project.company_id]:
                project.owner_id = None
        Project.objects.bulk_create(new_projects)
        # Wer ohne gueltige Nummer kam, bekommt eine (`Project.save`) - das Produkt ist oben schon geprueft.
        for project in Project.objects.filter(display_id="").order_by("created_at"):
            project.save()

        new_milestones = []
        for row in data.get("projekte_milestones") or []:
            pk, project = as_uuid(row.get("id")), as_uuid(row.get("project_id"))
            if pk is None or pk in milestones or project not in reachable_projects:
                skipped += pk is not None
                continue
            milestone_project[pk] = project
            new_milestones.append(Milestone(
                id=pk, project_id=project, user_id=person(row.get("user_id")),
                title=str(row.get("title") or "")[:200] or "Meilenstein", due_date=_date(row.get("due_date")),
                done=row.get("done") is True, position=as_int(row.get("position"), 0) or 0,
                portal_visible=row.get("portal_visible") is not False,
            ))
            milestones.add(pk)
        Milestone.objects.bulk_create(new_milestones)

        new_tasks = []
        for row in data.get("projekte_tasks") or []:
            pk, project = as_uuid(row.get("id")), as_uuid(row.get("project_id"))
            if pk is None or pk in tasks or project not in reachable_projects:
                skipped += pk is not None
                continue
            milestone = as_uuid(row.get("milestone_id"))
            new_tasks.append(Task(
                id=pk, project_id=project, milestone_id=milestone if milestone_project.get(milestone) == project else None,
                user_id=person(row.get("user_id")), title=str(row.get("title") or "")[:300] or "Aufgabe",
                description=str(row.get("description") or ""), done=row.get("done") is True,
                done_at=as_time(row.get("done_at")), assigned_to_id=person(row.get("assigned_to_id")),
                due_date=_date(row.get("due_date")), position=as_int(row.get("position"), 0) or 0,
                # Projekt 0.8 - aeltere Sicherungen ohne Status: aus `done`.
                status=row.get("status") if row.get("status") in task_statuses else (
                    Task.DONE if row.get("done") is True else Task.OPEN),
                start_date=_date(row.get("start_date")), portal_visible=row.get("portal_visible") is True,
            ))
            tasks.add(pk)
            reachable_tasks.add(pk)
        # Status und `done` passen zusammen (wie `Task._sync_status`).
        for task in new_tasks:
            task.done = task.status == Task.DONE
            if not task.done:
                task.done_at = None
        # Zustaendig nur, wer zum Team des Unternehmens des Projekts gehoert - sonst bleibt es leer.
        company_of_project = dict(Project.all_objects.filter(pk__in={t.project_id for t in new_tasks})
                                  .values_list("pk", "company_id"))
        for task in new_tasks:
            if task.assigned_to_id is None:
                continue
            company = company_of_project.get(task.project_id)
            if company not in team_of:
                team_of[company] = set(team_members([company]).values_list("pk", flat=True))
            if task.assigned_to_id not in team_of[company]:
                task.assigned_to_id = None
        Task.objects.bulk_create(new_tasks)

        comments = set(TaskComment.all_objects.values_list("pk", flat=True))
        new_comments = []
        for row in data.get("projekte_task_comments") or []:
            pk, task = as_uuid(row.get("id")), as_uuid(row.get("task_id"))
            body = str(row.get("body") or "")[:10_000]
            if pk is None or pk in comments or task not in reachable_tasks or not body.strip():
                skipped += pk is not None
                continue
            new_comments.append(TaskComment(id=pk, task_id=task, user_id=person(row.get("user_id")), body=body))
            comments.add(pk)
        TaskComment.objects.bulk_create(new_comments)

        known_templates = set(ProjectTemplate.objects.values_list("pk", flat=True))
        new_templates = []
        for row in data.get("projekte_templates") or []:
            pk = as_uuid(row.get("id"))
            if pk is None or pk in known_templates:
                skipped += pk is not None
                continue
            try:
                items = clean_items(row.get("items"))
            except Exception:  # zu viele Eintraege - die Vorlage faellt weg
                skipped += 1
                continue
            new_templates.append(ProjectTemplate(
                id=pk, user_id=person(row.get("user_id")), company_id=company_of(row.get("company_id")),
                name=str(row.get("name") or "")[:200] or "Vorlage", description=str(row.get("description") or "")[:5000],
                product_id=as_uuid(row.get("product_id")) if product_number(as_uuid(row.get("product_id"))) else None,
                items=items))
            known_templates.add(pk)
        ProjectTemplate.objects.bulk_create(new_templates)

        # Anhaenge (0.9): nur mit ihrer Aufgabe und ihrer Datei; die Datei bekommt einen neuen Pfad, der
        # Typ kommt aus dem Inhalt (wie beim Hochladen), nie aus der Datei.
        from django.core.files.base import ContentFile

        from .attachments import MAX_BYTES, detect

        known_attachments = set(TaskAttachment.all_objects.values_list("pk", flat=True))
        restored_attachments = 0
        for row in data.get("projekte_task_attachments") or []:
            pk, task = as_uuid(row.get("id")), as_uuid(row.get("task_id"))
            if pk is None or pk in known_attachments or task not in reachable_tasks:
                skipped += pk is not None
                continue
            content = open_file(str(row.get("file") or ""))
            if not content or len(content) > MAX_BYTES:
                skipped += 1
                continue
            attachment = TaskAttachment(id=pk, task_id=task, user_id=person(row.get("user_id")),
                                        name=str(row.get("name") or "datei")[:255] or "datei", size=len(content),
                                        content_type=detect(content[:16]),
                                        portal_visible=row.get("portal_visible") is True)
            attachment.file.save(attachment.name, ContentFile(content), save=True)
            written_paths.append(attachment.file.name)
            known_attachments.add(pk)
            restored_attachments += 1

        written = {"Projekte": len(new_projects), "Meilensteine": len(new_milestones), "Aufgaben": len(new_tasks)}
        if new_comments:
            written["Kommentare"] = len(new_comments)
        if new_templates:
            written["Vorlagen"] = len(new_templates)
        if restored_attachments:
            written["Anhänge"] = restored_attachments
        if skipped:
            written["Projekte: schon vorhanden oder ohne Bezug"] = skipped
        return written
