"""
Die Tabellen der Gespraeche in `/api/db` - **nur lesen**: geschrieben wird ueber `/api/crm/gespraeche`,
wo Art, Link, Kontakte, Teilnehmer und Dateien geprueft werden. Angemeldet fuer Programme, MCP-Lesen
und die Sicherung; je Unternehmen wie die Chronik (`conversations.company_filter`).
"""

from core.backend.database.tables import Table

from . import conversations, vorlagen
from .models import Conversation, ConversationFile, ConversationTemplate

CONVERSATION_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "company_id", "organization_id", "kind", "kind_label",
    "occurred_at", "duration_minutes", "location", "link", "notes", "outcome", "next_step", "contact_ids",
    "participant_ids", "activity_id",
)
FILE_COLUMNS = (
    "id", "user_id", "created_at", "company_id", "conversation_id", "name", "size", "content_type", "kind",
    "storage", "file", "nextcloud_connection_id", "nextcloud_path", "nextcloud_url", "text",
)
TEMPLATE_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "company_id", "for_all", "kind", "name", "body", "position",
    "is_default",
)

TABLES = {
    "crm_gespraeche": Table(
        Conversation, CONVERSATION_COLUMNS, readonly=CONVERSATION_COLUMNS, scope="shared", read_only=True,
        company_scoped=True, company_filter=conversations.company_filter,
        search=("notes", "outcome", "next_step", "location", "kind_label"),
        label="crm.gespraeche.label", label_columns=("kind_label", "occurred_at"),
        row_href="/crm/gespraeche/{id}",
    ),
    "crm_gespraeche_files": Table(
        ConversationFile, FILE_COLUMNS, readonly=FILE_COLUMNS, scope="shared", read_only=True,
        company_scoped=True, company_filter=conversations.file_company_filter, search=("name", "text"),
    ),
    "crm_gespraeche_templates": Table(
        ConversationTemplate, TEMPLATE_COLUMNS, readonly=TEMPLATE_COLUMNS, scope="shared", read_only=True,
        company_scoped=True, company_filter=vorlagen.company_filter,
    ),
}
