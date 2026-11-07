"""Die Anrufarten ueber `/api/db` - nur lesen; gepflegt ueber `/api/crm/anrufe/call-types`."""

from core.backend.database.tables import Table
from modules.crm.public import CallType

CALL_TYPE_COLUMNS = ("id", "created_at", "updated_at", "name", "position", "outcome_status")

TABLES = {
    "crm_call_types": Table(
        CallType,
        CALL_TYPE_COLUMNS,
        readonly=CALL_TYPE_COLUMNS,
        scope="shared",
        read_only=True,
    ),
}
