"""
Die Tabelle des Dashboards in `/api/db` (Dashboard 0.4): Vorlagen für Seiten.

`sharable=True`: Teilen mit Gruppen geht über den Baustein des Core (`core.Share`,
`/api/shares/dashboard_templates/<id>`) - kein eigener Weg. `default_since` (Vorgabe für die Gruppen)
setzt nur, wer das Recht `dashboard.vorgabe` hat (`write_rights`) - in `/api/db` wie beim Einspielen
einer Sicherung.
"""

from core.backend.database.tables import Table

from .models import BoardTemplate

TEMPLATE_COLUMNS = ("id", "user_id", "created_at", "updated_at", "name", "description", "widgets", "default_since")

TABLES = {
    "dashboard_templates": Table(
        BoardTemplate, TEMPLATE_COLUMNS, readonly=("id", "user_id", "created_at", "updated_at"),
        sharable=True, search=("name", "description"), label="dashboard.templates.table",
        write_rights={"default_since": "dashboard.vorgabe"},
    ),
}
