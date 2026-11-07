"""Die gespiegelten NocoDB-Tabellen - nur lesen (`read_only`), gepflegt vom Import, gemeinsam wie das CRM."""

from core.backend.database.tables import Table

from .models import ExternalLink, ExternalRecord, ExternalTable

#: Gespiegelte NocoDB-Datensaetze je Organisation, mit der Person, ueber die sie verknuepft sind - nur lesen,
#: gepflegt vom Import. Seit CRM 0.9 ohne Lead.
EXTERNAL_LINK_COLUMNS = (
    "id", "created_at", "updated_at", "organization_id", "contact_id", "record_id",
    "record_table", "record_title", "record_data", "record_external_id",
    "contact_first_name", "contact_last_name", "organization_name",
)
EXTERNAL_RECORD_COLUMNS = ("id", "created_at", "updated_at", "external_id", "table", "title", "data")
EXTERNAL_TABLE_COLUMNS = (
    "id", "created_at", "updated_at", "external_id", "name", "label", "in_sidebar", "columns", "rows", "position",
)

TABLES = {
    "crm_external_links": Table(
        ExternalLink,
        EXTERNAL_LINK_COLUMNS,
        readonly=EXTERNAL_LINK_COLUMNS,
        scope="shared",
        read_only=True,
        column_source={
            "record_table": "record.table",
            "record_title": "record.title",
            "record_data": "record.data",
            "record_external_id": "record.external_id",
            "contact_first_name": "contact.first_name",
            "contact_last_name": "contact.last_name",
            "organization_name": "organization.name",
        },
    ),
    "crm_external_records": Table(
        ExternalRecord,
        EXTERNAL_RECORD_COLUMNS,
        readonly=EXTERNAL_RECORD_COLUMNS,
        scope="shared",
        read_only=True,
        search=("title",),
        # Die Felder kommen aus NocoDB und stehen erst zur Laufzeit fest.
        json_filter=("data",),
    ),
    "crm_external_tables": Table(
        ExternalTable,
        EXTERNAL_TABLE_COLUMNS,
        readonly=EXTERNAL_TABLE_COLUMNS,
        scope="shared",
        read_only=True,
    ),
}
