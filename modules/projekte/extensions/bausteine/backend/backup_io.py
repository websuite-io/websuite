"""
Was die Bausteine zur Sicherung beitragen - nach den Projekten (Reihenfolge 44).

Exportiert werden die vier Tabellen (der Core, je Unternehmen und Leserecht) und die Dateien der
Bausteine. Eingelesen wird nur, was fehlt, und nur in Unternehmen des Kontos:

- Bausteinarten nur, wenn das Konto sie schreiben darf (`projekte.bausteine.arten`) - eine Sicherung
  ist kein Weg am Recht vorbei.
- Bausteine ueber `Asset.save` - dieselben Pruefungen wie `/api/db` (Art und Kunde im selben
  Unternehmen, Fragen, Pflicht); Version, `done_at` und `valid_until` kommen danach aus der Datei.
- Dateien nur mit ihrem Baustein und ihrer Frage; der Typ aus dem Inhalt, nie aus der Datei.
- Bausteine an Meilensteinen nur an Meilensteinen erreichbarer Projekte. Zeilen „braucht“ aus Sicherungen
  bis 0.2 fallen weg (seit 0.3 gibt es nur noch den Baustein am Meilenstein).
"""

from django.contrib.auth import get_user_model
from django.core.files.base import ContentFile
from django.db import IntegrityError, transaction

from core.backend.database.errors import DataRuleError
from core.backend.platform.backup import as_int, as_time, as_uuid

from .models import Asset, AssetFile, AssetType, MilestoneAsset


def _day(value):
    from datetime import date

    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


#: Die groesste Version, die die Spalte fasst.
MAX_VERSION = 2_147_483_647


def _kept_from_file(asset, row) -> dict:
    """
    Version, `done_at` und `valid_until` aus der Datei - nur, soweit sie zu dem passen, was `Asset.save`
    eben gesetzt hat (`restore_checked`): keine Version unter der jetzigen, kein Fertig in der Zukunft,
    gueltig hoechstens so lange, wie die Art es erlaubt (ohne Frist der Art: keine). So verlaengert eine
    Datei keinen Baustein am „zu prüfen“ vorbei.
    """
    from django.utils import timezone

    version = as_int(row.get("version"), asset.version)
    try:
        done_at = as_time(row.get("done_at"))
    except ValueError:
        done_at = None
    if done_at is not None and timezone.is_naive(done_at):
        done_at = timezone.make_aware(done_at)
    valid_until = _day(row.get("valid_until"))
    return {
        "version": min(max(version, asset.version or 0), MAX_VERSION),
        "done_at": done_at if done_at is not None and done_at <= timezone.now() else asset.done_at,
        "valid_until": (min(valid_until, asset.valid_until) if valid_until and asset.valid_until
                        else asset.valid_until),
    }


class AssetsBackup:
    module = "projekte.bausteine"
    order = 44

    def tables(self):
        return ("projekte_asset_types", "projekte_assets", "projekte_asset_files", "projekte_milestone_assets")

    def _files(self, user):
        from ninja.errors import HttpError

        from core.backend.database.companies import member_ids
        from core.backend.database.db_api import hidden_columns
        from core.backend.registry import TABLES

        table = TABLES["projekte_asset_files"]
        try:
            hidden_columns(table, user)
        except HttpError:
            return AssetFile.objects.none()
        return table.limit_companies(AssetFile.objects.all(), member_ids(user))

    def files(self, user):
        for record in self._files(user).exclude(file="").iterator():
            yield record.file.name, record.file

    def file_stats(self, user):
        from django.db.models import Count, Sum

        stats = self._files(user).aggregate(count=Count("id"), bytes=Sum("size"))
        return stats["count"] or 0, stats["bytes"] or 0

    def clear(self, user):
        """Absichtlich leer - wie bei den Projekten."""

    def restore(self, user, data, open_file, written_paths):
        from core.backend.database.companies import member_ids
        from core.backend.database.db_api import access_level
        from core.backend.registry import TABLES
        from modules.projekte.public import Milestone

        from .files import MAX_BYTES

        mine = {str(c) for c in member_ids(user)}
        users = set(get_user_model().objects.values_list("pk", flat=True))
        skipped = 0

        def person(value):
            pk = as_int(value, None)
            return pk if pk in users else None

        known_types = set(AssetType.all_objects.values_list("pk", flat=True))
        new_types = 0
        if access_level(TABLES["projekte_asset_types"], user) == "write":
            for row in data.get("projekte_asset_types") or []:
                pk = as_uuid(row.get("id"))
                company = str(row.get("company_id") or "")
                if pk is None or pk in known_types or company not in mine:
                    skipped += pk is not None
                    continue
                try:
                    with transaction.atomic():
                        AssetType.objects.create(
                            id=pk, user_id=person(row.get("user_id")), company_id=company, name=str(row.get("name") or ""),
                            description=str(row.get("description") or ""), questions=row.get("questions") or [],
                            sections=row.get("sections") or [],
                            valid_months=as_int(row.get("valid_months"), None), position=as_int(row.get("position"), 0) or 0)
                except (DataRuleError, IntegrityError):
                    skipped += 1
                    continue
                known_types.add(pk)
                new_types += 1
        else:
            skipped += len(data.get("projekte_asset_types") or [])

        reachable_types = set(AssetType.all_objects.filter(company_id__in=mine).values_list("pk", flat=True))
        known_assets = set(Asset.all_objects.values_list("pk", flat=True))
        new_assets = 0
        #: Fertige Bausteine werden es erst nach ihren Dateien - eine Pflichtfrage „Datei“ braucht sie.
        finish = []
        for row in data.get("projekte_assets") or []:
            pk, kind = as_uuid(row.get("id")), as_uuid(row.get("asset_type_id"))
            if pk is None or pk in known_assets or kind not in reachable_types:
                skipped += pk is not None
                continue
            try:
                asset = Asset(id=pk, user_id=person(row.get("user_id")), asset_type_id=kind,
                              organization_id=as_uuid(row.get("organization_id")), answers=row.get("answers") or {},
                              status="draft", source_project_id=as_uuid(row.get("source_project_id")))
                with transaction.atomic():
                    asset.save()
            except (DataRuleError, IntegrityError, ValueError):
                skipped += 1
                continue
            if row.get("status") == "done":
                finish.append((asset, row))
            known_assets.add(pk)
            new_assets += 1

        from modules.projekte.public import detect_file_type

        reachable_assets = dict(Asset.all_objects.filter(company_id__in=mine).values_list("pk", "asset_type_id"))
        questions = {pk: {q["id"] for q in qs if q.get("kind") == "file"}
                     for pk, qs in AssetType.all_objects.filter(pk__in=set(reachable_assets.values()))
                     .values_list("pk", "questions")}
        known_files = set(AssetFile.all_objects.values_list("pk", flat=True))
        new_files = 0
        for row in data.get("projekte_asset_files") or []:
            pk, asset = as_uuid(row.get("id")), as_uuid(row.get("asset_id"))
            question = str(row.get("question_id") or "")
            if pk is None or pk in known_files or asset not in reachable_assets \
                    or question not in questions.get(reachable_assets[asset], set()):
                skipped += pk is not None
                continue
            content = open_file(str(row.get("file") or ""))
            if not content or len(content) > MAX_BYTES:
                skipped += 1
                continue
            record = AssetFile(id=pk, asset_id=asset, question_id=question, user_id=person(row.get("user_id")),
                               name=str(row.get("name") or "datei")[:255] or "datei", size=len(content),
                               content_type=detect_file_type(content[:16]))
            record.file.save(record.name, ContentFile(content), save=True)
            written_paths.append(record.file.name)
            known_files.add(pk)
            new_files += 1

        for asset, row in finish:
            asset.status = "done"
            try:
                with transaction.atomic():
                    asset.save()
            except DataRuleError:
                continue  # bleibt Entwurf - es fehlt eine Pflichtantwort
            Asset.all_objects.filter(pk=asset.pk).update(**_kept_from_file(asset, row))

        reachable_milestones = set(Milestone.all_objects.filter(project__company_id__in=mine).values_list("pk", flat=True))
        known_links = set(MilestoneAsset.objects.values_list("pk", flat=True))
        new_links = 0
        for row in data.get("projekte_milestone_assets") or []:
            if row.get("role") == "needs":
                continue  # „braucht“ gibt es seit 0.3 nicht mehr
            pk, milestone, kind = as_uuid(row.get("id")), as_uuid(row.get("milestone_id")), as_uuid(row.get("asset_type_id"))
            if pk is None or pk in known_links or milestone not in reachable_milestones or kind not in reachable_types:
                skipped += pk is not None
                continue
            try:
                with transaction.atomic():
                    MilestoneAsset.objects.create(id=pk, milestone_id=milestone, asset_type_id=kind,
                                                  user_id=person(row.get("user_id")))
            except (DataRuleError, IntegrityError):  # der Meilenstein hat schon einen Baustein
                skipped += 1
                continue
            known_links.add(pk)
            new_links += 1

        written = {"Bausteinarten": new_types, "Bausteine": new_assets}
        if new_files:
            written["Dateien der Bausteine"] = new_files
        if new_links:
            written["Bausteine an Meilensteinen"] = new_links
        if skipped:
            written["Bausteine: schon vorhanden oder ohne Bezug"] = skipped
        return written
