"""
Die Ansprechpartner des Portals in `/api/db` - nur lesen: geschrieben wird über
`/api/kundenportal/contact`, wo Nummern und Adressen geprüft werden (`contact.py`). Angemeldet vor
allem für die Sicherung (`backup_io.py`).
"""

from core.backend.database.tables import Table

from .models import OrganizationContact, PortalContact

FIELDS = ("name", "role", "phone", "whatsapp", "whatsapp_text", "email", "photo_user_id")
DEFAULT_COLUMNS = ("id", "user_id", "created_at", "updated_at", "company_id", "active", *FIELDS)
ORGANIZATION_COLUMNS = ("id", "user_id", "created_at", "updated_at", "organization_id", "company_id", *FIELDS)

TABLES = {
    "kundenportal_contact": Table(
        PortalContact,
        DEFAULT_COLUMNS,
        readonly=DEFAULT_COLUMNS,
        scope="shared",
        read_only=True,
    ),
    "kundenportal_organization_contacts": Table(
        OrganizationContact,
        ORGANIZATION_COLUMNS,
        readonly=ORGANIZATION_COLUMNS,
        scope="shared",
        read_only=True,
    ),
}
