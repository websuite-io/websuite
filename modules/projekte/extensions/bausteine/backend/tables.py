"""
Die Tabellen der Bausteine in `/api/db` - gemeinsam (`scope="shared"`) wie die Projekte, je Unternehmen.

- `projekte_asset_types`: lesen jeder im Modul, schreiben nur mit dem Recht `projekte.bausteine.arten`
  (`Table.access` - gilt fuer `/api/db`, Verweise, Sicherung und jeden Weg ueber `base_queryset`).
- `projekte_assets`: Verlauf je Feld und Papierkorb (Core 1.3.8); `done_at`, `valid_until`, `version`
  setzt das Modell.
- `projekte_asset_files`: nur lesbar - hochgeladen und entfernt wird ueber `/api/projekte/bausteine`.
- `projekte_milestone_assets`: der Baustein je Meilenstein (hoechstens einer); folgt dem Unternehmen des Projekts.
"""

from core.backend.database.tables import Table

from .models import Asset, AssetFile, AssetType, MilestoneAsset

RIGHT = "projekte.bausteine.arten"


def types_access(user):
    """Bausteinarten anlegen und aendern nur mit Recht (Administratoren haben alle) - lesen jeder."""
    from core.backend.registry.rights import has_right

    return "write" if has_right(user, RIGHT) else "read"


def follows_asset(queryset, ids):
    return queryset.filter(asset__company_id__in=ids)


def follows_project(queryset, ids):
    return queryset.filter(project__company_id__in=ids)


TYPE_COLUMNS = ("id", "user_id", "created_at", "updated_at", "name", "description", "questions", "sections",
                "valid_months", "position")
ASSET_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "asset_type_id", "organization_id", "answers", "status",
    "done_at", "valid_until", "version", "source_project_id",
    # Abgeleitet - fuer Listen ohne zweite Abfrage.
    "asset_type_name", "organization_name", "source_project_name",
)
FILE_COLUMNS = ("id", "user_id", "created_at", "asset_id", "question_id", "file", "name", "size", "content_type")
LINK_COLUMNS = ("id", "user_id", "created_at", "milestone_id", "project_id", "asset_type_id", "asset_type_name")

TABLES = {
    "projekte_asset_types": Table(
        AssetType, TYPE_COLUMNS, readonly=("id", "user_id", "created_at", "updated_at"), scope="shared",
        company_scoped=True, access=types_access, search=("name", "description"), history=True, trash=True,
        label="projekte.bausteine.types", label_columns=("name",), row_href="/projekte/bausteine/art/{id}",
    ),
    "projekte_assets": Table(
        Asset, ASSET_COLUMNS,
        readonly=("id", "user_id", "created_at", "updated_at", "done_at", "valid_until", "version",
                  "asset_type_name", "organization_name", "source_project_name"),
        restore_checked=("done_at", "valid_until", "version"),
        scope="shared", company_scoped=True, history=True, trash=True,
        search=("asset_type__name", "organization__name"),
        column_source={"asset_type_name": "asset_type.name", "organization_name": "organization.name",
                       "source_project_name": "source_project.name"},
        label="projekte.bausteine.assets", label_columns=("asset_type_name", "organization_name"),
        row_href="/projekte/bausteine/{id}",
    ),
    "projekte_asset_files": Table(
        AssetFile, FILE_COLUMNS, readonly=FILE_COLUMNS, scope="shared", read_only=True, company_scoped=True,
        company_filter=follows_asset,
    ),
    "projekte_milestone_assets": Table(
        MilestoneAsset, LINK_COLUMNS, readonly=("id", "user_id", "created_at", "project_id", "asset_type_name"),
        scope="shared", company_scoped=True, company_filter=follows_project,
        column_source={"asset_type_name": "asset_type.name"},
    ),
}
