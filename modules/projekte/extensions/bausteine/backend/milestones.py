"""
Meilensteine und Bausteine: welcher Meilenstein welchen Baustein hat und was erreicht ist.

- `reach(asset)`: ein Baustein ist bereit - Meilensteine mit ihm in allen laufenden Projekten dieses
  Kunden (und Unternehmens) gelten als erreicht. Aufgerufen von `Asset.save`.
- `reach_one(link, milestone)`: ein Meilenstein bekommt einen Baustein (von Hand oder aus einer Vorlage) -
  ist er beim Kunden schon bereit, ist der Meilenstein erreicht („vorhanden“).
- Vorlagen: der Teil `projekte.bausteine` an einem Meilenstein (`{"type": art}`), angemeldet bei den
  Projekten (`register_template_part`). Vorlagen bis 0.2 trugen `{"delivers": [art], "needs": [art]}` -
  `clean_part` nimmt daraus die erste gelieferte Art, „braucht“ faellt weg.
- `project_overview`, `organization_overview`: was die Oberflaeche zeigt - Zeilen nur aus `base_queryset`.

Nur, solange die Erweiterung an ist (`is_enabled`) - aus heisst aus, auch beim Speichern aus anderen Wegen.
"""

import uuid

from django.utils import timezone

from core.backend.registry.state import is_enabled

from .models import Asset, AssetType, MilestoneAsset, state_of

MODULE = "projekte.bausteine"
PART = "projekte.bausteine"
#: Projekte in diesem Stand bleiben, wie sie sind.
CLOSED = ("done", "cancelled")


def _close(milestone) -> None:
    milestone.done = True
    milestone.save()


def reach(asset) -> int:
    """Meilensteine mit diesem Baustein beim Kunden erreichen - die Zahl der geaenderten."""
    if not is_enabled(MODULE):
        return 0
    from modules.projekte.public import Milestone

    ids = MilestoneAsset.objects.filter(
        asset_type_id=asset.asset_type_id, project__organization_id=asset.organization_id,
        project__company_id=asset.company_id, project__deleted_at__isnull=True,
    ).exclude(project__status__in=CLOSED).values_list("milestone_id", flat=True)
    count = 0
    for milestone in Milestone.objects.filter(pk__in=list(ids), done=False):
        _close(milestone)
        count += 1
    return count


def reach_one(link, milestone) -> bool:
    if not is_enabled(MODULE) or milestone.done or milestone.in_trash:
        return False
    project = milestone.project
    if not project.organization_id or project.status in CLOSED:
        return False
    asset = Asset.objects.filter(asset_type_id=link.asset_type_id, organization_id=project.organization_id).first()
    if state_of(asset) != "ready":
        return False
    _close(milestone)
    return True


# --- Teil an Meilensteinen in Vorlagen ----------------------------------------------------------


def _id(value) -> str | None:
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, AttributeError, TypeError):
        return None


def clean_part(value):
    """`{"type": art}` - oder aus einer Vorlage bis 0.2 die erste Art unter `delivers` (`needs` faellt weg)."""
    if not isinstance(value, dict):
        return None
    found = _id(value.get("type"))
    if found is None and isinstance(value.get("delivers"), list):
        found = next((i for i in map(_id, value["delivers"]) if i), None)
    return {"type": found} if found else None


def apply_part(milestone, value) -> None:
    """Den Baustein aus der Vorlage an den neuen Meilenstein - nur eine Art des Unternehmens des Projekts."""
    type_id = (clean_part(value) or {}).get("type")
    if not type_id or not AssetType.objects.filter(pk=type_id, company_id=milestone.project.company_id).exists():
        return
    if MilestoneAsset.objects.filter(milestone=milestone).exists():
        return
    MilestoneAsset.objects.create(milestone=milestone, asset_type_id=type_id, user=milestone.user)


def collect_part(milestone):
    link = MilestoneAsset.objects.filter(milestone=milestone, asset_type__deleted_at__isnull=True).first()
    return {"type": str(link.asset_type_id)} if link else None


# --- Was die Oberflaeche zeigt ----------------------------------------------------------------------


def asset_out(asset, today=None) -> dict | None:
    if asset is None:
        return None
    return {"id": str(asset.pk), "status": asset.status, "state": state_of(asset, today), "version": asset.version,
            "done_at": asset.done_at.isoformat() if asset.done_at else None,
            "valid_until": asset.valid_until.isoformat() if asset.valid_until else None,
            "updated_at": asset.updated_at.isoformat(),
            "source_project_id": str(asset.source_project_id) if asset.source_project_id else None}


def project_overview(user, project) -> dict:
    """Je Meilenstein des Projekts sein Baustein und wie er beim Kunden steht."""
    from core.backend.database.db_api import base_queryset
    from core.backend.registry import TABLES

    today = timezone.localdate()
    links = list(base_queryset(TABLES["projekte_milestone_assets"], user).filter(
        project=project, asset_type__deleted_at__isnull=True, milestone__deleted_at__isnull=True)
        .select_related("asset_type", "milestone"))
    assets = {}
    if project.organization_id:
        for asset in base_queryset(TABLES["projekte_assets"], user).filter(
                organization_id=project.organization_id, asset_type_id__in={link.asset_type_id for link in links}):
            assets[asset.asset_type_id] = asset
    return {
        "organization_id": str(project.organization_id) if project.organization_id else None,
        "company_id": str(project.company_id) if project.company_id else None,
        "links": [
            {"id": str(link.pk), "milestone_id": str(link.milestone_id), "milestone_title": link.milestone.title,
             "milestone_done": link.milestone.done,
             "asset_type": {"id": str(link.asset_type_id), "name": link.asset_type.name},
             "asset": asset_out(assets.get(link.asset_type_id), today),
             "state": state_of(assets.get(link.asset_type_id), today)}
            for link in links
        ],
    }


def organization_overview(user, organization_id) -> list[dict]:
    """Je Bausteinart: der Baustein dieses Kunden (oder keiner) und die Projekte mit Meilensteinen dazu."""
    from core.backend.database.db_api import base_queryset
    from core.backend.registry import TABLES

    today = timezone.localdate()
    from modules.crm.public import organization_fits_company

    # Nur Arten der Unternehmen, an denen dieser Kunde haengen darf (getrennte Kartei: nur seines).
    all_kinds = list(base_queryset(TABLES["projekte_asset_types"], user).order_by("position", "name"))
    fits = {c: organization_fits_company(organization_id, c) for c in {kind.company_id for kind in all_kinds}}
    kinds = [kind for kind in all_kinds if fits[kind.company_id]]
    assets = {a.asset_type_id: a for a in base_queryset(TABLES["projekte_assets"], user)
              .filter(organization_id=organization_id)}
    used: dict = {}
    links = base_queryset(TABLES["projekte_milestone_assets"], user).filter(
        project__organization_id=organization_id, project__deleted_at__isnull=True,
        milestone__deleted_at__isnull=True).select_related("project", "milestone")
    for link in links:
        used.setdefault(link.asset_type_id, []).append(
            {"project_id": str(link.project_id), "project_name": link.project.name,
             "project_display_id": link.project.display_id, "milestone_title": link.milestone.title,
             "milestone_done": link.milestone.done})
    return [
        {"asset_type": {"id": str(kind.pk), "name": kind.name, "company_id": str(kind.company_id),
                        "valid_months": kind.valid_months},
         "asset": asset_out(assets.get(kind.pk), today), "state": state_of(assets.get(kind.pk), today),
         "projects": used.get(kind.pk, [])}
        for kind in kinds
    ]
