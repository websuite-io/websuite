"""
Bausteine im Kunden-Portal (`projekte.bausteine` 0.4) - der Anbieter, den das Portal ueber
`modules.projekte.public.asset_portal()` fragt (`kundenportal.bausteine`).

Was freigegeben ist, haelt das Portal fest (welche Fragen, wartet/gesendet); hier steht nur, was ein
Kunde von einem Baustein **sehen** und **aendern** darf - an einer Stelle, damit es nicht vergessen
werden kann:

- **Nur der eigene:** Organisation und Unternehmen muessen passen, Baustein und Art nicht im Papierkorb.
  Sonst `AssetNotFound` (das Portal antwortet 404).
- **Nur freigegebene Fragen:** `released` ist eine Liste von Frage-Kennungen oder `None` (alle). Der
  Kunde sieht nur diese Fragen, ihre Bereiche, ihre Antworten und Dateien - nie Antworten des Teams in
  anderen Feldern, nie „So erstellst du das“, Version, Verlauf oder wer etwas schrieb.
- **Nur Antworten:** gespeichert werden nur die freigegebenen Felder; alle anderen bleiben, wie sie
  sind. Den Status setzt der Kunde nie auf „fertig“ - aendert er einen fertigen Baustein, wird er wieder
  ein Entwurf, und das Team setzt ihn fertig (sonst zaehlte die Version hoch und Meilensteine wuerden
  erreicht, ohne dass jemand im Team es geprueft hat).
- **Dateien** nur an freigegebenen Fragen der Art „Datei“ - mit denselben Grenzen wie im Team
  (`files.store`); entfernen nur eigene.

Fuers Team: `team_asset` liest den Baustein ueber `base_queryset` - dieselbe Pruefung wie `/api/db`.
"""

from __future__ import annotations

import uuid

from django.core.exceptions import ValidationError
from django.db import transaction

from core.backend.database.db_api import base_queryset, check_access
from core.backend.registry import TABLES
from modules.projekte.public import AssetNotFound

from . import files, questions
from .models import DONE, DRAFT, Asset, AssetFile, state_of


def _released(question_list, released) -> list[dict]:
    """Die freigegebenen Fragen in ihrer Reihenfolge - `None`: alle."""
    if released is None:
        return list(question_list)
    wanted = {str(q) for q in released}
    return [q for q in question_list if q["id"] in wanted]


def _customer_asset(organization_id, company_id, asset_id, *, lock: bool = False) -> Asset:
    if not organization_id or not company_id or not asset_id:
        raise AssetNotFound(asset_id)
    query = Asset.objects.filter(pk=asset_id, organization_id=organization_id, company_id=company_id,
                                 asset_type__deleted_at__isnull=True).select_related("asset_type")
    if lock:
        query = query.select_for_update(of=("self",))
    try:
        found = query.first()
    except (ValueError, ValidationError):
        found = None
    if found is None:
        raise AssetNotFound(asset_id)
    return found


def _file_out(record, url: str) -> dict:
    """Eine Datei, wie der Kunde sie sieht - ohne, wer sie hochlud."""
    return {"id": str(record.pk), "question_id": record.question_id, "name": record.name, "size": record.size,
            "content_type": record.content_type, "created_at": record.created_at.isoformat(), "url": url}


class AssetPortal:
    """Fuer `register_asset_portal` - jede Methode bekommt Organisation, Unternehmen und Freigabe vom Portal."""

    # --- Team -------------------------------------------------------------------------------------

    def team_asset(self, user, asset_id, *, write: bool = False) -> dict:
        """Ein Baustein, den das Konto im Team sieht (bzw. aendern darf) - sonst `AssetNotFound`."""
        from ninja.errors import HttpError

        spec = TABLES["projekte_assets"]
        try:
            check_access(spec, user, write=write)
            found = base_queryset(spec, user, write=write).filter(pk=asset_id).select_related("asset_type",
                                                                                            "organization").first()
        except (ValueError, ValidationError, HttpError):
            found = None
        if found is None or found.asset_type.in_trash:
            raise AssetNotFound(asset_id)
        question_list, section_list = questions.with_sections(found.asset_type.questions, found.asset_type.sections)
        return {"id": str(found.pk), "name": found.asset_type.name, "organization_id": str(found.organization_id),
                "organization_name": found.organization.name, "company_id": str(found.company_id),
                "questions": question_list, "sections": section_list}

    def team_visible(self, user, asset_ids) -> set[str]:
        """
        Welche dieser Bausteine das Konto im Team sieht - dieselbe Pruefung wie `/api/db` (`base_queryset`). Fuer
        den Stand der Freigaben in der Liste der Bausteine und an der Organisation; ungueltige Kennungen fallen weg.
        """
        from ninja.errors import HttpError

        spec = TABLES["projekte_assets"]
        ids = []
        for value in asset_ids:
            try:
                ids.append(str(uuid.UUID(str(value))))
            except ValueError:
                continue
        if not ids:
            return set()
        try:
            check_access(spec, user, write=False)
            rows = base_queryset(spec, user, write=False).filter(pk__in=ids, asset_type__deleted_at__isnull=True)
            return {str(pk) for pk in rows.values_list("pk", flat=True)}
        except (ValueError, ValidationError, HttpError):
            return set()

    # --- Kunde ------------------------------------------------------------------------------------

    def customer_assets(self, organization_id, company_id) -> dict[str, str | None]:
        """Die Bausteine der Organisation in diesem Unternehmen: Kennung -> Projekt, in dem er entstand."""
        if not organization_id or not company_id:
            return {}
        try:
            rows = Asset.objects.filter(organization_id=organization_id, company_id=company_id,
                                        asset_type__deleted_at__isnull=True).values_list("pk", "source_project_id")
            return {str(pk): (str(project) if project else None) for pk, project in rows}
        except (ValueError, ValidationError):
            return {}

    def customer_project(self, organization_id, company_id, asset_id) -> str | None:
        """Das Projekt, in dem der Baustein entstand - fuer die Rechte des Zugangs (Projekte)."""
        asset = _customer_asset(organization_id, company_id, asset_id)
        return str(asset.source_project_id) if asset.source_project_id else None

    def customer_view(self, organization_id, company_id, asset_id, released, *, file_url, user=None) -> dict:
        """
        Was der Kunde sieht: Name der Art, die Bereiche mit freigegebenen Fragen, deren Antworten und Dateien,
        Fortschritt. `file_url(file_id)`: die Adresse einer Datei im Portal; `own` an einer Datei: `user` lud sie hoch.
        """
        asset = _customer_asset(organization_id, company_id, asset_id)
        question_list, section_list = questions.with_sections(asset.asset_type.questions, asset.asset_type.sections)
        shown = _released(question_list, released)
        ids = {q["id"] for q in shown}
        used = {q.get("section") for q in shown}
        answers = {key: value for key, value in (asset.answers or {}).items() if key in ids}
        file_list = [f for f in AssetFile.objects.filter(asset=asset) if f.question_id in ids]
        with_files = {f.question_id for f in file_list}
        required = [q for q in shown if q.get("required")]
        answered = [q for q in required if (q["id"] in with_files if q["kind"] == "file" else bool(answers.get(q["id"])))]
        return {
            "id": str(asset.pk), "name": asset.asset_type.name,
            "project_id": str(asset.source_project_id) if asset.source_project_id else None,
            "done": state_of(asset) == "ready",
            "sections": [s for s in section_list if s["id"] in used],
            "questions": [{k: q[k] for k in ("id", "label", "kind", "required", "help", "section", "choices") if k in q}
                          for q in shown],
            "answers": answers,
            "files": [{**_file_out(f, file_url(f.pk)), "own": user is not None and f.user_id == user.pk}
                      for f in file_list],
            "progress": {"done": len(answered), "total": len(required)},
            "updated_at": asset.updated_at.isoformat(),
        }

    def customer_missing(self, organization_id, company_id, asset_id, released) -> list[str]:
        """Die freigegebenen Pflichtfragen ohne Antwort - vor „An das Team senden“."""
        asset = _customer_asset(organization_id, company_id, asset_id)
        shown = _released(asset.asset_type.questions, released)
        with_files = set(AssetFile.objects.filter(asset=asset).values_list("question_id", flat=True))
        return questions.missing_required(shown, asset.answers or {}, with_files)

    def customer_save(self, organization_id, company_id, asset_id, released, answers, user) -> bool:
        """
        Die Antworten des Kunden - nur in freigegebenen Feldern; die anderen bleiben, wie sie sind. Ein fertiger
        Baustein, dessen Antworten sich aendern, wird wieder ein Entwurf. `True`, wenn sich etwas aenderte.
        """
        if not isinstance(answers, dict):
            from core.backend.database.errors import DataRuleError
            from core.backend.i18n import tr

            raise DataRuleError(tr("Die Antworten sind Paare aus Frage und Antwort."))
        with transaction.atomic():
            asset = _customer_asset(organization_id, company_id, asset_id, lock=True)
            shown = [q for q in _released(asset.asset_type.questions, released) if q["kind"] != "file"]
            ids = {q["id"] for q in shown}
            mine = questions.clean_answers(shown, {key: value for key, value in answers.items() if key in ids})
            merged = {key: value for key, value in (asset.answers or {}).items() if key not in ids}
            merged.update(mine)
            if merged == (asset.answers or {}):
                return False
            asset.answers = merged
            if asset.status == DONE:
                asset.status = DRAFT
            asset.save()
            return True

    def customer_upload(self, organization_id, company_id, asset_id, released, question_id, uploads, user,
                        *, file_url) -> list[dict]:
        """Dateien zu einer freigegebenen Frage der Art „Datei“ - sonst `files.FileError`."""
        from core.backend.i18n import tr

        with transaction.atomic():
            asset = _customer_asset(organization_id, company_id, asset_id, lock=True)
            if not any(q["id"] == question_id for q in _released(asset.asset_type.questions, released)):
                raise files.FileError(tr("Zu dieser Frage gehören keine Dateien."))
            stored = [files.store(asset, question_id, upload, user) for upload in uploads]
            if asset.status == DONE:
                # Neue Dateien aendern einen fertigen Baustein - das Team prueft und setzt ihn wieder fertig.
                asset.status = DRAFT
                asset.save()
        return [{**_file_out(f, file_url(f.pk)), "own": True} for f in stored]

    def customer_file(self, organization_id, company_id, asset_id, released, file_id) -> AssetFile:
        """Eine Datei an einer freigegebenen Frage - sonst `AssetNotFound`. Ausgeliefert mit `serve_attachment`."""
        asset = _customer_asset(organization_id, company_id, asset_id)
        ids = {q["id"] for q in _released(asset.asset_type.questions, released)}
        try:
            found = AssetFile.objects.filter(pk=file_id, asset=asset).first()
        except (ValueError, ValidationError):
            found = None
        if found is None or found.question_id not in ids:
            raise AssetNotFound(file_id)
        return found

    def customer_delete_file(self, organization_id, company_id, asset_id, released, file_id, user) -> None:
        """
        Eine eigene Datei entfernen - fremde (auch die des Teams) sind `AssetNotFound`. Wie Antworten und neue
        Dateien aendert das einen fertigen Baustein: er wird wieder ein Entwurf.
        """
        with transaction.atomic():
            asset = _customer_asset(organization_id, company_id, asset_id, lock=True)
            found = self.customer_file(organization_id, company_id, asset_id, released, file_id)
            if found.user_id != getattr(user, "pk", None):
                raise AssetNotFound(file_id)
            found.delete()
            if asset.status == DONE:
                asset.status = DRAFT
                asset.save()
