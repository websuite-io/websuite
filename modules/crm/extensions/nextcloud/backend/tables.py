"""Die Ordner der Organisationen in `/api/db` - nur lesen: geschrieben wird ueber `/api/crm/nextcloud`, wo der Pfad gesaeubert wird."""

from core.backend.database.tables import Table

from .models import OrganizationFolder

FOLDER_COLUMNS = ("id", "user_id", "created_at", "updated_at", "organization_id", "path", "connection_id")

TABLES = {
    "crm_nextcloud_folders": Table(
        OrganizationFolder,
        FOLDER_COLUMNS,
        readonly=FOLDER_COLUMNS,
        scope="shared",
        read_only=True,
    ),
}
