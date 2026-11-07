"""Messpunkte der Bausteine fuer den Leistungstest (Core 1.3.8, `register_load_check`)."""


def _organization(context):
    from .models import Asset

    org = Asset.objects.order_by("-updated_at").values_list("organization_id", flat=True).first()
    return f"/api/projekte/bausteine/organizations/{org}" if org else None


def _project(context):
    from .models import MilestoneAsset

    project = MilestoneAsset.objects.order_by("-created_at").values_list("project_id", flat=True).first()
    return f"/api/projekte/bausteine/projects/{project}" if project else None


CHECKS = [
    {"name": "projekte.bausteine.list", "label": "Bausteine: Liste (alle, neueste zuerst)",
     "path": "/api/db/projekte_assets?order=updated_at.desc&limit=1000", "max_ms": 1000, "max_queries": 15},
    {"name": "projekte.bausteine.organization", "label": "Bausteine: Karte an der Organisation", "path": _organization,
     "max_ms": 500, "max_queries": 15},
    {"name": "projekte.bausteine.project", "label": "Bausteine: Stand am Projekt", "path": _project,
     "max_ms": 500, "max_queries": 15},
]
