"""
Projekt, Meilenstein, Aufgabe.

**Gemeinsame Daten.** Wie im CRM sieht jedes Konto alle Projekte; `user` heisst „angelegt von"
und wird beim Entfernen eines Kontos nur geleert.

**Kennung.** Nach dem ID-Schema (Nummern Stufe 2, CRM 0.7): `O{org}P{produkt}PR{n}` - die
Kennung der Organisation, das Produkt aus den Leistungen (wenn eines gewaehlt ist), dann `PR{n}`.
`n` zaehlt **ueber alle** Projekte wie in NocoDB (`O10012P1001PR4`), ohne Produkt `O10012PR4`, ohne
Organisation `PR4`. Vergeben beim ersten Speichern, nie geaendert - ein spaeter gewaehltes Produkt
und eine andere Organisation lassen die Kennung stehen. Einmal umgestellt wird sie mit
`projekte_nummern_umstellen` (`numbers.py`). Eine Nummer, die schon dabei ist (Sicherung, spaeter
der Import aus NocoDB), bleibt, wenn sie frei ist. Der Zaehler (`ProjectCounter`) gibt eine Nummer
nie zweimal heraus, auch nicht die des zuletzt geloeschten Projekts.

**Produkt.** Nur die Kennung (`product_id`), ohne Fremdschluessel: die Projekte kennen das Modul
Leistungen nicht. Die Nummer dazu sagt die Erweiterung `projekte.leistungen` (`products.py`).

**Support.** Je Organisation und Unternehmen hoechstens ein Projekt „Support“ (`support`) - dort
landen Tickets, die ohne Projekt entstehen (Formulare, Mails, Portal, API), solange `projekte.tickets`
an ist. Angelegt beim ersten Bedarf (`support_project`).

**Unternehmen** (Core 1.3.5, Stufe 3). Ein Projekt gehoert dem Unternehmen, in dem es angelegt wird
(`CompanyOwned`); ohne Angabe dem seiner Organisation. Bei getrennter Kundenkartei muss die
Organisation demselben Unternehmen gehoeren (`organization_fits_company`). Meilensteine und Aufgaben
folgen dem Projekt. Die Nummer `PR{n}` zaehlt ueber alle Unternehmen - ausser bei einem, das sein
Kurzzeichen vor die Nummer setzt (Stufe 6, `Company.number_prefix`): dessen neue Projekte heissen
`OM-O10012PR4` und zaehlen in einem eigenen Kreis (`ProjectCounter` des Unternehmens), so verraet die
Nummer nicht, wie viele Projekte ein anderes Unternehmen anlegt. Bestehende Nummern bleiben.

**Organisation.** Fremdschluessel als Text (`"crm.Organization"`) - importiert wird aus dem CRM
nichts. Eine geloeschte Organisation laesst ihre Projekte stehen.

**Papierkorb und Verlauf** (Core 1.3.8, Projekt 0.8): Projekt, Meilenstein und Aufgabe erben
`Trashable` - Loeschen legt beiseite, ein Projekt nimmt Meilensteine und Aufgaben mit (`TRASH_WITH`).
Nummern, Kennungen von aussen und das Projekt „Support“ fragen `all_objects`: eine Nummer im
Papierkorb ist vergeben, und ein „Support“ im Papierkorb kommt zurueck, statt doppelt zu entstehen.

**Aufgaben** (Projekt 0.8): Status fuer das Board (`open`, `in_progress`, `waiting`, `done`; `done`
folgt ihm), Beginn und Frist, zustaendig nur jemand aus dem Team des Unternehmens des Projekts
(`companies.is_team_member`, nie ein Portal-Konto - auf jedem Weg, weil hier geprueft), Kommentare
(`TaskComment`, nur fuer das Team). Im Portal erscheint eine Aufgabe nur mit `portal_visible`.
"""

import uuid

from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.db.models import F, Max
from django.utils import timezone

from core.backend.database.companies import is_team_member, number_prefix
from core.backend.database.models import CompanyOwned, Owned
from core.backend.database.errors import DataRuleError
from core.backend.database.sequences import advance_sequence
from core.backend.database.trash import Trashable
from core.backend.i18n import tr
from modules.crm.public import organization_company, organization_fits_company

from . import products


def check_team_member(user_id, company_id, *, message: str) -> None:
    """Zustaendig oder verantwortlich ist nur ein Konto aus dem Team des Unternehmens - nie ein Kunde."""
    if user_id is not None and not is_team_member(user_id, [company_id] if company_id else []):
        raise DataRuleError(message)


def _changed(model, row, field: str):
    """Hat sich `field` gegenueber der Datenbank geaendert? Neue Zeilen: immer, wenn es gesetzt ist."""
    value = getattr(row, field)
    if row._state.adding or not row.pk:
        return value is not None
    before = model.all_objects.filter(pk=row.pk).values_list(field, flat=True).first()
    return before != value


class Project(Trashable, Owned, CompanyOwned):
    PLANNED, ACTIVE, PAUSED, DONE, CANCELLED = "planned", "active", "paused", "done", "cancelled"
    STATUSES = (
        (PLANNED, "Geplant"),
        (ACTIVE, "Läuft"),
        (PAUSED, "Pausiert"),
        (DONE, "Abgeschlossen"),
        (CANCELLED, "Abgebrochen"),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    organization = models.ForeignKey(
        "crm.Organization", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    #: `n` aus `PR{n}` - ueber alle Projekte.
    number = models.PositiveIntegerField(null=True, blank=True, db_index=True)
    display_id = models.CharField(max_length=40, blank=True, default="", editable=False, db_index=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUSES, default=PLANNED, db_index=True)
    start_date = models.DateField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    #: Wer verantwortlich ist.
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    #: Wann es abgeschlossen oder abgebrochen wurde - leer, solange es laeuft.
    closed_at = models.DateTimeField(null=True, blank=True)
    #: Sieht der Kunde es im Kunden-Portal (`public/`)? Vorgabe aus - intern bleibt intern.
    portal_visible = models.BooleanField(default=False)
    #: Das Produkt aus den Leistungen - nur die Kennung (siehe oben).
    product_id = models.UUIDField(null=True, blank=True, db_index=True)
    #: Das Projekt „Support“ der Organisation - hoechstens eines je Organisation.
    support = models.BooleanField(default=False, editable=False)
    #: Die Kennung in einem anderen System, aus dem das Projekt übernommen wurde (NocoDB: die Id) -
    #: damit eine zweite Übernahme nichts doppelt anlegt. Leer: hier angelegt.
    external_id = models.CharField(max_length=100, blank=True, default="", db_index=True)

    class Meta:
        ordering = ("-updated_at",)
        constraints = [
            models.UniqueConstraint(fields=("organization", "company"), condition=models.Q(support=True),
                                    name="projekte_support_unique"),
            # Eine Kennung drüben ist ein Projekt hier - leer heisst „hier angelegt“.
            models.UniqueConstraint(fields=("external_id",), condition=~models.Q(external_id=""),
                                    name="projekte_external_id_unique"),
        ]

    #: Mit dem Projekt in den Papierkorb (und zurueck): seine Meilensteine und Aufgaben.
    TRASH_WITH = ("milestones", "tasks")

    def __str__(self):
        return f"{self.display_id} {self.name}"

    def save(self, *args, **kwargs):
        closed = self.status in (self.DONE, self.CANCELLED)
        if closed and self.closed_at is None:
            self.closed_at = timezone.now()
        elif not closed:
            self.closed_at = None
        self._check_product()
        self._check_company()
        if self.owner_id is not None and _changed(Project, self, "owner_id"):
            check_team_member(self.owner_id, self.company_id,
                              message=tr("Verantwortlich ist nur jemand aus dem Team des Unternehmens."))
        if self.display_id:
            return super().save(*args, **kwargs)
        with transaction.atomic():
            prefix = number_prefix(self.company_id)
            self.number = reserve_number(self.number, exclude=self.pk, company_id=self.company_id if prefix else None)
            self.display_id = prefix + compose(self._organization_prefix(), self._product_prefix(), self.number)
            return super().save(*args, **kwargs)

    def _check_company(self) -> None:
        """Ohne Unternehmen das der Organisation, sonst das des Schreibenden; bei getrennter Kartei muessen beide passen."""
        if self.company_id is None and self.organization_id:
            self.company_id = organization_company(self.organization_id)
        self.ensure_company()
        if not self._state.adding and self.pk:
            before = type(self).all_objects.filter(pk=self.pk).values_list("company_id", flat=True).first()
            if before is not None and str(before) != str(self.company_id):
                # Das Unternehmen wechselt nicht (wie bei der Organisation im CRM) - Nummer, Projekt
                # „Support“ und Abgleiche haengen daran.
                raise DataRuleError(tr("Das Unternehmen lässt sich nicht ändern."))
        if not organization_fits_company(self.organization_id, self.company_id):
            raise DataRuleError(tr("Diese Organisation gehört zu einem anderen Unternehmen."))

    def _organization_prefix(self) -> str:
        if not self.organization_id:
            return ""
        Organization = Project._meta.get_field("organization").related_model
        return Organization.objects.filter(pk=self.organization_id).values_list("display_id", flat=True).first() or ""

    def _product_prefix(self) -> str:
        if not self.product_id:
            return ""
        found = products.provider()
        return (found.product_number(self.product_id) or "") if found is not None else ""

    def _check_product(self) -> None:
        """Ein Produkt, das neu dazukommt, muss es geben - auf jedem Weg (API, MCP, Import)."""
        if not self.product_id:
            self.product_id = None
            return
        try:
            self.product_id = uuid.UUID(str(self.product_id))
        except (ValueError, AttributeError):
            raise DataRuleError(tr("Dieses Produkt gibt es nicht.")) from None
        if not self._state.adding:
            before = Project.all_objects.filter(pk=self.pk).values_list("product_id", flat=True).first()
            if before == self.product_id:
                return
        found = products.provider()
        if found is None or not found.product_number(self.product_id):
            raise DataRuleError(tr("Dieses Produkt gibt es nicht."))


def compose(organization: str, product: str, number: int) -> str:
    """`O10012` + `P1001` + 4 -> `O10012P1001PR4`."""
    return f"{organization or ''}{product or ''}PR{number}"


class ProjectCounter(models.Model):
    """
    Der Zaehler hinter `PR{n}`. Wer eine Nummer will, aendert zuerst ihn: so wartet ein zweites
    Anlegen, bis das erste fertig ist (auch unter SQLite, wo `select_for_update` nichts tut).

    Die Zeile `pk=1` ohne Unternehmen ist der gemeinsame Kreis; ein Unternehmen mit Kurzzeichen vor
    der Nummer (Stufe 6) bekommt eine eigene Zeile.
    """

    value = models.PositiveIntegerField(default=0)
    #: Der Kreis eines Unternehmens (Stufe 6) - leer: der gemeinsame.
    company = models.OneToOneField("core.Company", null=True, blank=True, on_delete=models.CASCADE, related_name="+")


def lock_counter(company_id=None) -> ProjectCounter:
    """Die Zeile des Zaehlers sperren (bis zum Ende der Transaktion) und zurueckgeben - ohne Unternehmen die gemeinsame."""
    rows = ProjectCounter.objects.filter(company_id=company_id) if company_id else ProjectCounter.objects.filter(pk=1)
    if not rows.update(value=F("value")):
        try:
            with transaction.atomic():
                if company_id:
                    # Zuerst den gemeinsamen Kreis: sonst bekaeme der des Unternehmens `pk=1`, und beide
                    # zaehlten auf einer Zeile.
                    if not ProjectCounter.objects.filter(pk=1).exists():
                        ProjectCounter.objects.create(pk=1, value=0)
                    # Der gemeinsame Kreis (`pk=1` von Hand) hat die Zaehlung unter PostgreSQL nicht bewegt.
                    advance_sequence(ProjectCounter)
                    ProjectCounter.objects.create(company_id=company_id, value=0)
                else:
                    ProjectCounter.objects.create(pk=1, value=0)
        except IntegrityError:
            pass
        rows.update(value=F("value"))
    return rows.get()


def reserve_number(wanted=None, *, exclude=None, company_id=None) -> int:
    """
    Die naechste Nummer `PR{n}` - oder `wanted`, wenn es sie gibt und sie im Kreis frei ist. In der
    Transaktion des Aufrufers: die Sperre haelt, bis das Projekt gespeichert ist. `company_id`: der
    eigene Kreis dieses Unternehmens (Stufe 6), sonst der gemeinsame.
    """
    counter = lock_counter(company_id)
    # `all_objects`: auch eine Nummer im Papierkorb ist vergeben - es kommt vielleicht zurueck.
    others = Project.all_objects.exclude(pk=exclude) if exclude else Project.all_objects.all()
    # Im eigenen Kreis zaehlen nur die Projekte des Unternehmens; im gemeinsamen nur die ohne
    # Kurzzeichen - Nummern eigener Kreise verraten sonst, wie viele ein anderes Unternehmen anlegt.
    if company_id:
        others = others.filter(company_id=company_id)
    else:
        others = others.exclude(display_id__regex=r"^[A-Z0-9]{2,6}-")
    if wanted and 0 < int(wanted) <= HIGHEST and not others.filter(number=wanted).exists():
        number = int(wanted)
    else:
        number = max(counter.value, others.aggregate(m=Max("number"))["m"] or 0) + 1
    if number > counter.value:
        ProjectCounter.objects.filter(pk=counter.pk).update(value=number)
    return number


#: Die groesste Nummer, die `PositiveIntegerField` ueberall fasst.
HIGHEST = 2_147_483_647


def support_project(organization_id, company_id=None) -> Project:
    """
    Das Projekt „Support“ der Organisation im Unternehmen `company_id` (ohne: dem ihres Eigentuemers)
    - angelegt beim ersten Bedarf, hoechstens eines je Organisation und Unternehmen
    (`projekte_support_unique`): legen zwei Anfragen es gleichzeitig an, gewinnt eine, die andere
    nimmt ihres.
    """
    company_id = str(company_id or organization_company(organization_id) or "") or None
    found = Project.all_objects.filter(organization_id=organization_id, company_id=company_id, support=True).first()
    if found is not None:
        if found.in_trash:
            # Ein „Support“ im Papierkorb kommt zurueck - einen zweiten verbietet `projekte_support_unique`.
            from core.backend.database.trash import restore

            restore(Project, [found.pk])
            found.refresh_from_db()
        return found
    try:
        with transaction.atomic():
            project = Project(organization_id=organization_id, company_id=company_id, name="Support", status=Project.ACTIVE)
            project.support = True
            project.save()
        return Project.objects.get(pk=project.pk)
    except IntegrityError:
        return Project.all_objects.get(organization_id=organization_id, company_id=project.company_id, support=True)


class Milestone(Trashable, Owned):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="milestones")
    title = models.CharField(max_length=200)
    due_date = models.DateField(null=True, blank=True)
    done = models.BooleanField(default=False)
    position = models.PositiveIntegerField(default=0)
    #: Sieht der Kunde den Meilenstein im Portal (wenn das Projekt freigegeben ist)? Vorgabe an - wie
    #: vor 0.8, als jeder Meilenstein eines freigegebenen Projekts dort stand.
    portal_visible = models.BooleanField(default=True)

    class Meta:
        ordering = ("position", "due_date", "created_at")


class Task(Trashable, Owned):
    OPEN, IN_PROGRESS, WAITING, DONE = "open", "in_progress", "waiting", "done"
    STATUSES = ((OPEN, "Offen"), (IN_PROGRESS, "In Arbeit"), (WAITING, "Wartet"), (DONE, "Erledigt"))

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="tasks")
    #: Zu welchem Meilenstein - ein geloeschter Meilenstein laesst seine Aufgaben stehen.
    milestone = models.ForeignKey(Milestone, null=True, blank=True, on_delete=models.SET_NULL, related_name="tasks")
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True, default="")
    done = models.BooleanField(default=False)
    done_at = models.DateTimeField(null=True, blank=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    due_date = models.DateField(null=True, blank=True)
    position = models.PositiveIntegerField(default=0)
    #: Die Spalte im Board - `done` folgt ihm (und umgekehrt, wer nur abhakt).
    status = models.CharField(max_length=20, choices=STATUSES, default=OPEN, db_index=True)
    #: Beginn - die Grundlage fuer einen Zeitplan (Gantt als Erweiterung, 0.6).
    start_date = models.DateField(null=True, blank=True)
    #: Sieht der Kunde die Aufgabe im Portal (Titel, Stand, Frist)? Vorgabe aus - intern bleibt intern.
    portal_visible = models.BooleanField(default=False)

    class Meta:
        ordering = ("done", "position", "created_at")

    def _sync_status(self) -> None:
        """`status` und `done` passen zusammen; geaendert hat, wer vom Stand in der Datenbank abweicht."""
        if self.status not in dict(self.STATUSES):
            raise DataRuleError(tr("Diesen Status gibt es nicht."))
        if (self.status == self.DONE) == bool(self.done):
            return
        before = None if self._state.adding else Task.all_objects.filter(pk=self.pk).values("status", "done").first()
        # Neu und nur abgehakt (Status wie vorgegeben) oder vorhanden mit unveraendertem Status: `done` zaehlt.
        if (before is None and self.status == self.OPEN) or (before is not None and before["status"] == self.status):
            # Nur abgehakt oder wieder geoeffnet: der Status folgt.
            self.status = self.DONE if self.done else self.OPEN
        else:
            self.done = self.status == self.DONE

    def save(self, *args, **kwargs):
        self._sync_status()
        assigned_new = self.assigned_to_id is not None and _changed(Task, self, "assigned_to_id")
        if assigned_new:
            company = Project.all_objects.filter(pk=self.project_id).values_list("company_id", flat=True).first()
            check_team_member(self.assigned_to_id, company,
                              message=tr("Zuständig ist nur jemand aus dem Team des Unternehmens."))
        if self.done and self.done_at is None:
            self.done_at = timezone.now()
        elif not self.done:
            self.done_at = None
        if self.milestone_id and str(self.milestone.project_id) != str(self.project_id):
            raise DataRuleError(tr("Der Meilenstein gehört zu einem anderen Projekt."))
        result = super().save(*args, **kwargs)
        # Eine erledigte Aufgabe ist Bewegung am Projekt - oben in der Liste. Ohne Verlauf (`_base_manager`):
        # `updated_at` ist keine Aenderung, die jemand nachlesen will.
        Project._base_manager.filter(pk=self.project_id).update(updated_at=timezone.now())
        if assigned_new:
            from . import notify

            notify.assigned(self)
        return result


class VisibleComments(models.Manager):
    """Kommentare und Anhaenge an Aufgaben, die nicht im Papierkorb liegen (auch nicht mit ihrem Projekt)."""

    def get_queryset(self):
        return super().get_queryset().filter(task__deleted_at__isnull=True, task__project__deleted_at__isnull=True)


class TaskComment(Owned):
    """
    Ein Kommentar an einer Aufgabe - nur fuer das Team, nie im Portal. `user` ist, wer schrieb; aendern
    geht nicht, loeschen nur der Schreibende oder ein Administrator (`api.py`).
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="comments")
    body = models.TextField()

    objects = VisibleComments()
    all_objects = models.Manager()

    class Meta:
        ordering = ("created_at",)


#: Endungen, die eine gespeicherte Datei behalten darf - alles andere wird `.bin`. Nur der Pfad auf der
#: Platte; der Name, den man sieht und herunterlaedt, bleibt der echte (`TaskAttachment.name`).
SAFE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".txt", ".csv", ".docx", ".xlsx", ".pptx",
                   ".odt", ".ods", ".odp", ".zip", ".mp3", ".mp4", ".m4a", ".mov", ".eml", ".msg"}


def attachment_path(instance, filename: str) -> str:
    """`projekte/<aufgabe>/<zufall>-<name>` - der Zufall, damit zwei gleich benannte Dateien sich nicht treffen."""
    import os
    import re

    base, ext = os.path.splitext(os.path.basename(filename or "datei"))
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-")[:80] or "datei"
    ext = ext.lower() if ext.lower() in SAFE_EXTENSIONS else ".bin"
    return f"projekte/{instance.task_id}/{uuid.uuid4().hex[:12]}-{safe}{ext}"


class TaskAttachment(Owned):
    """
    Eine Datei an einer Aufgabe (Projekt 0.9) - fuer das Team. Im Kunden-Portal erscheint sie nur, wenn
    die Aufgabe freigegeben ist **und** der Anhang selbst (`portal_visible`, Vorgabe aus): eine
    freigegebene Aufgabe gibt ihre Dateien nicht mit heraus. Hochladen, Typ, Ausliefern: `attachments.py`.
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    task = models.ForeignKey(Task, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to=attachment_path, max_length=300)
    #: Der Name, wie er hochgeladen wurde - zum Anzeigen und Herunterladen.
    name = models.CharField(max_length=255)
    size = models.PositiveBigIntegerField(default=0)
    #: Am Inhalt erkannt (Bilder, PDF), sonst `application/octet-stream`.
    content_type = models.CharField(max_length=100, default="application/octet-stream")
    #: Sieht der Kunde die Datei im Portal (an einer freigegebenen Aufgabe)? Vorgabe aus - intern bleibt intern.
    portal_visible = models.BooleanField(default=False)

    objects = VisibleComments()
    all_objects = models.Manager()

    class Meta:
        ordering = ("created_at",)


class NotifySettings(models.Model):
    """Welche Meldungen der Glocke ein Konto zu Aufgaben bekommt (Projekt 0.9, `notify.py`) - ohne Zeile: alle."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    assigned = models.BooleanField(default=True)
    commented = models.BooleanField(default=True)
    due = models.BooleanField(default=True)


class ProjectTemplate(Owned, CompanyOwned):
    """
    Eine Vorlage fuer Projekte (Projekt 0.8): Meilensteine mit Aufgaben, als JSON in `items`
    (`templates.py` prueft und wendet an). Je Unternehmen; optional passend zu einem Produkt aus den
    Leistungen (nur die Kennung, wie am Projekt).
    """

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    updated_at = models.DateTimeField(auto_now=True)
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True, default="")
    product_id = models.UUIDField(null=True, blank=True, db_index=True)
    #: `[{"title", "offset_days", "portal_visible", "tasks": [{"title", "description", "offset_days"}]}]` -
    #: ein Eintrag ohne Titel steht fuer Aufgaben ohne Meilenstein.
    items = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ("name",)

    def save(self, *args, **kwargs):
        from .templates import clean_items

        self.items = clean_items(self.items)
        self.ensure_company()
        self._check_product()
        return super().save(*args, **kwargs)

    def _check_product(self) -> None:
        """Ein Produkt, das neu dazukommt, muss es geben (wie am Projekt) - nur mit `projekte.leistungen`."""
        if not self.product_id:
            self.product_id = None
            return
        try:
            self.product_id = uuid.UUID(str(self.product_id))
        except (ValueError, AttributeError):
            raise DataRuleError(tr("Dieses Produkt gibt es nicht.")) from None
        if not self._state.adding:
            before = ProjectTemplate.objects.filter(pk=self.pk).values_list("product_id", flat=True).first()
            if before == self.product_id:
                return
        found = products.provider()
        if found is None or not found.product_number(self.product_id):
            raise DataRuleError(tr("Dieses Produkt gibt es nicht."))
