"""
Bausteine (Erweiterung `projekte.bausteine`, Projekt 1.0) - was zum Kunden gehoert und worauf Projekte
aufbauen: Marketing-Thesis, Zielgruppe, Logo & CI.

- **Bausteinart** (`AssetType`): die Vorlage je Unternehmen - Name, „So erstellst du das“ (Markdown),
  Bereiche mit Fragen (`questions.py`), optional gueltig fuer N Monate. Schreiben nur mit dem Recht
  `projekte.bausteine.arten` (`tables.py`, `Table.access` - auf jedem Weg, der dort beginnt).
- **Baustein** (`Asset`): eine Art fuer eine Organisation aus dem CRM - Antworten, Dateien
  (`AssetFile`), Status Entwurf/fertig, Version, entstanden in Projekt X. Hoechstens einer je Art und
  Organisation. Gehoert dem Unternehmen seiner Art; die Organisation muss dazu passen
  (`organization_fits_company`, wie am Projekt).
- **Baustein am Meilenstein** (`MilestoneAsset`): der Meilenstein ist erreicht, wenn der Baustein beim Kunden
  fertig ist - hoechstens einer je Meilenstein. (Bis 0.2 gab es „liefert“ und „braucht“; seit 0.3 nur noch
  den Baustein - Migration 0004.)

**Fertig** heisst: alle Pflichtfragen beantwortet. Wer einen Baustein fertig speichert - neu, nach dem
Entwurf, mit geaenderten Antworten oder nach Ablauf der Gueltigkeit -, zaehlt die Version hoch und
setzt `done_at` und `valid_until`. Ist er dann bereit (`ready`), gelten Meilensteine mit ihm in allen
Projekten des Kunden als erreicht (`milestones.reach`). Nach `valid_until` ist er „zu prüfen“ und
zaehlt nicht mehr als vorhanden, bis ihn jemand erneut fertig setzt.

Alles hier prueft das Modell - so gilt es fuer `/api/db`, MCP, Sicherung und Demo gleich.
"""

import uuid
from datetime import date

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.backend.database.errors import DataRuleError
from core.backend.database.models import CompanyOwned, Owned
from core.backend.database.trash import Trashable
from core.backend.i18n import tr
from modules.crm.public import organization_fits_company

from . import questions

DRAFT, DONE = "draft", "done"
STATUSES = ((DRAFT, "Entwurf"), (DONE, "Fertig"))

#: Hoechstens so viele Monate gueltig - zehn Jahre.
MAX_MONTHS = 120


def add_months(day: date, months: int) -> date:
    """`day` plus `months` Monate - am Monatsende der letzte Tag (31.1. + 1 = 28./29.2.)."""
    import calendar

    total = day.month - 1 + months
    year, month = day.year + total // 12, total % 12 + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def state_of(asset, today: date | None = None) -> str:
    """`missing`, `draft`, `stale` (zu prüfen) oder `ready`."""
    if asset is None:
        return "missing"
    if asset.status != DONE:
        return "draft"
    today = today or timezone.localdate()
    if asset.valid_until and asset.valid_until < today:
        return "stale"
    return "ready"


class AssetType(Trashable, Owned, CompanyOwned):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    updated_at = models.DateTimeField(auto_now=True)
    name = models.CharField(max_length=120)
    #: „So erstellst du das“ - Markdown, im Browser ohne rohes HTML gezeichnet.
    description = models.TextField(blank=True, default="")
    #: `[{"id", "label", "kind", "required", "choices", "help", "section"}]` - `questions.clean_type`.
    questions = models.JSONField(default=list, blank=True)
    #: Die Bereiche (Abschnitte) der Fragen: `[{"id", "label", "help"}]` - etwa Zielgruppe, Positionierung.
    sections = models.JSONField(default=list, blank=True)
    #: Nach so vielen Monaten ist ein fertiger Baustein „zu prüfen“ - leer: immer gueltig.
    valid_months = models.PositiveSmallIntegerField(null=True, blank=True)
    position = models.PositiveIntegerField(default=0)

    #: Mit der Art gehen ihre Bausteine in den Papierkorb (und zurueck).
    TRASH_WITH = ("assets",)

    class Meta:
        ordering = ("position", "name")

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.name = (self.name or "").strip()[:120]
        if not self.name:
            raise DataRuleError(tr("Die Bausteinart braucht einen Namen."))
        self.description = (self.description or "")[: questions.MAX_DESCRIPTION]
        self.questions, self.sections = questions.clean_type(self.questions, self.sections)
        if self.valid_months in ("", 0):
            self.valid_months = None
        if self.valid_months is not None:
            try:
                self.valid_months = int(self.valid_months)
            except (TypeError, ValueError):
                raise DataRuleError(tr("Gültig für eine ganze Zahl von Monaten.")) from None
            if not 0 < self.valid_months <= MAX_MONTHS:
                raise DataRuleError(tr("Gültig für 1 bis {max} Monate.", max=MAX_MONTHS))
        self.ensure_company()
        if not self._state.adding and self.pk:
            before = AssetType.all_objects.filter(pk=self.pk).values_list("company_id", flat=True).first()
            if before is not None and str(before) != str(self.company_id):
                raise DataRuleError(tr("Das Unternehmen lässt sich nicht ändern."))
        return super().save(*args, **kwargs)


class Asset(Trashable, Owned, CompanyOwned):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    updated_at = models.DateTimeField(auto_now=True)
    asset_type = models.ForeignKey(AssetType, on_delete=models.CASCADE, related_name="assets")
    organization = models.ForeignKey("crm.Organization", on_delete=models.CASCADE, related_name="+")
    #: Frage-Kennung -> Antwort (Text oder Link; Dateien stehen in `AssetFile`).
    answers = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=10, choices=STATUSES, default=DRAFT, db_index=True)
    done_at = models.DateTimeField(null=True, blank=True)
    valid_until = models.DateField(null=True, blank=True)
    #: Wie oft er fertig wurde - jede neue Fassung zaehlt.
    version = models.PositiveIntegerField(default=0)
    #: Die Antworten als Text - fuer die Suche (JSON speichert Umlaute maskiert).
    answers_text = models.TextField(blank=True, default="", editable=False)
    #: Das Projekt, in dem er entstand.
    source_project = models.ForeignKey("projekte.Project", null=True, blank=True, on_delete=models.SET_NULL,
                                       related_name="+")

    class Meta:
        ordering = ("asset_type__position", "asset_type__name")
        constraints = [
            models.UniqueConstraint(fields=("asset_type", "organization"), condition=models.Q(deleted_at__isnull=True),
                                    name="projekte_bausteine_one_per_customer"),
        ]

    def __str__(self):
        return f"{self.asset_type.name}"

    def save(self, *args, **kwargs):
        kind = AssetType.all_objects.filter(pk=self.asset_type_id).first()
        if kind is None:
            raise DataRuleError(tr("Diese Bausteinart gibt es nicht."))
        # Der Baustein gehoert dem Unternehmen seiner Art - eine andere Angabe ist ein Fehler, keine Wahl.
        if self.company_id is not None and str(self.company_id) != str(kind.company_id):
            raise DataRuleError(tr("Diese Bausteinart gehört zu einem anderen Unternehmen."))
        self.company_id = kind.company_id
        before = None if self._state.adding else Asset.all_objects.filter(pk=self.pk).values(
            "status", "answers", "valid_until", "organization_id", "asset_type_id").first()
        if before is not None and (str(before["organization_id"]) != str(self.organization_id)
                                   or str(before["asset_type_id"]) != str(self.asset_type_id)):
            raise DataRuleError(tr("Kunde und Art eines Bausteins lassen sich nicht ändern."))
        if not organization_fits_company(self.organization_id, self.company_id):
            raise DataRuleError(tr("Diese Organisation gehört zu einem anderen Unternehmen."))
        self._check_project()
        if self.status not in dict(STATUSES):
            raise DataRuleError(tr("Diesen Status gibt es nicht."))
        self.answers = questions.clean_answers(kind.questions, self.answers)
        self.answers_text = questions.answers_text(self.answers)
        if self.status == DONE:
            missing = questions.missing_required(kind.questions, self.answers, self._files_by_question())
            if missing:
                raise DataRuleError(tr("Noch offen: {questions}.", questions=", ".join(missing)))
            today = timezone.localdate()
            renewed = (before is None or before["status"] != DONE or before["answers"] != self.answers
                       or (before["valid_until"] is not None and before["valid_until"] < today))
            if renewed:
                self.version = (self.version or 0) + 1
                self.done_at = timezone.now()
                self.valid_until = add_months(today, kind.valid_months) if kind.valid_months else None
        result = super().save(*args, **kwargs)
        if self.status == DONE and state_of(self) == "ready":
            from . import milestones

            milestones.reach(self)
        return result

    def _files_by_question(self) -> set[str]:
        if self._state.adding or not self.pk:
            return set()
        return set(AssetFile.objects.filter(asset_id=self.pk).values_list("question_id", flat=True))

    def _check_project(self) -> None:
        if not self.source_project_id:
            return
        from modules.projekte.public import Project

        project = Project.all_objects.filter(pk=self.source_project_id).values("organization_id", "company_id").first()
        if project is None or str(project["organization_id"]) != str(self.organization_id) \
                or str(project["company_id"]) != str(self.company_id):
            raise DataRuleError(tr("Das Projekt gehört zu einem anderen Kunden."))


class VisibleFiles(models.Manager):
    """Dateien von Bausteinen, die nicht im Papierkorb liegen (auch nicht mit ihrer Art)."""

    def get_queryset(self):
        return super().get_queryset().filter(asset__deleted_at__isnull=True, asset__asset_type__deleted_at__isnull=True)


def file_path(instance, filename: str) -> str:
    """`projekte/bausteine/<baustein>/<zufall>-<name>` - Endung nur aus der Liste der Anhaenge."""
    import os
    import re

    from .files import SAFE_EXTENSIONS

    base, ext = os.path.splitext(os.path.basename(filename or "datei"))
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-")[:80] or "datei"
    ext = ext.lower() if ext.lower() in SAFE_EXTENSIONS else ".bin"
    return f"projekte/bausteine/{instance.asset_id}/{uuid.uuid4().hex[:12]}-{safe}{ext}"


class AssetFile(Owned):
    """Eine Datei als Antwort auf eine Frage der Art „Datei“ - hochgeladen ueber `/api/projekte/bausteine`."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    asset = models.ForeignKey(Asset, on_delete=models.CASCADE, related_name="files")
    question_id = models.CharField(max_length=40)
    file = models.FileField(upload_to=file_path, max_length=300)
    name = models.CharField(max_length=255)
    size = models.PositiveBigIntegerField(default=0)
    content_type = models.CharField(max_length=100, default="application/octet-stream")

    objects = VisibleFiles()
    all_objects = models.Manager()

    class Meta:
        ordering = ("created_at",)


class MilestoneAsset(Owned):
    """Der Baustein eines Meilensteins - hoechstens einer je Meilenstein, Art und Projekt im selben Unternehmen."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    milestone = models.ForeignKey("projekte.Milestone", on_delete=models.CASCADE, related_name="+")
    #: Vom Meilenstein uebernommen - zum Filtern je Projekt.
    project = models.ForeignKey("projekte.Project", on_delete=models.CASCADE, related_name="+", editable=False)
    asset_type = models.ForeignKey(AssetType, on_delete=models.CASCADE, related_name="milestone_links")

    class Meta:
        ordering = ("created_at",)
        constraints = [
            models.UniqueConstraint(fields=("milestone",), name="projekte_bausteine_one_per_milestone"),
        ]

    def save(self, *args, **kwargs):
        from modules.projekte.public import Milestone

        milestone = Milestone.all_objects.filter(pk=self.milestone_id).select_related("project").first()
        if milestone is None:
            raise DataRuleError(tr("Diesen Meilenstein gibt es nicht."))
        kind = AssetType.all_objects.filter(pk=self.asset_type_id).values("company_id").first()
        if kind is None or str(kind["company_id"]) != str(milestone.project.company_id):
            raise DataRuleError(tr("Diese Bausteinart gehört zu einem anderen Unternehmen."))
        if not self._state.adding and self.pk:
            before = MilestoneAsset.objects.filter(pk=self.pk).values("milestone_id").first()
            if before is not None and str(before["milestone_id"]) != str(self.milestone_id):
                raise DataRuleError(tr("Der Meilenstein lässt sich nicht ändern."))
        if MilestoneAsset.objects.filter(milestone_id=self.milestone_id).exclude(pk=self.pk).exists():
            raise DataRuleError(tr("Dieser Meilenstein hat schon einen Baustein."))
        self.project_id = milestone.project_id
        result = super().save(*args, **kwargs)
        from . import milestones

        milestones.reach_one(self, milestone)
        return result
