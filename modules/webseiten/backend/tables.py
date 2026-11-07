"""
Die Tabellen der Webseiten - gemeinsam (`scope="shared"`) wie im CRM.

Schreiben darf man nur, was ein Mensch eintraegt: Name, Adresse, Verbindung, Notizen. Der
Stand kommt aus den Pruefungen (`checks.py`); der Verlauf ist nur lesbar.
"""

from core.backend.database.tables import Table

from .models import Website, WebsiteCheck, WebsiteDay

SITE_STATE = (
    "status", "http_status", "response_ms", "status_detail", "checked_at", "problem_since",
    "cert_expires_at", "cert_issuer",
    "wp_version", "php_version", "updates", "updates_count", "health", "wordpress_checked_at", "wordpress_error",
    "visitors_today", "visitors_7d", "visitors_prev_7d", "pageviews_7d", "umami_checked_at", "umami_error",
)

SITE_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "name", "url", "connection_id", "notes",
    "umami_connection_id", "umami_website_id", *SITE_STATE,
)

CHECK_COLUMNS = ("id", "created_at", "website_id", "status", "http_status", "response_ms")

#: Ohne das Recht „Besucherzahlen sehen“ kommen diese Spalten leer - Einstellungen → Gruppen.
ANALYTICS = ("visitors_today", "visitors_7d", "visitors_prev_7d", "pageviews_7d", "umami_checked_at", "umami_error")
#: Ohne das Recht „Verbinden“ lassen sie sich nicht setzen.
CONNECT = ("connection_id", "umami_connection_id", "umami_website_id")

DAY_COLUMNS = ("id", "website_id", "day", "visitors", "pageviews")

TABLES = {
    "webseiten_sites": Table(
        Website,
        SITE_COLUMNS,
        readonly=("id", "user_id", "created_at", "updated_at", *SITE_STATE),
        scope="shared",
        search=("name", "url", "notes"),
        read_rights={column: "webseiten.analytics" for column in ANALYTICS},
        write_rights={column: "webseiten.connect" for column in CONNECT},
    ),
    "webseiten_checks": Table(
        WebsiteCheck,
        CHECK_COLUMNS,
        readonly=CHECK_COLUMNS,
        scope="shared",
        read_only=True,
    ),
    "webseiten_days": Table(
        WebsiteDay,
        DAY_COLUMNS,
        readonly=DAY_COLUMNS,
        scope="shared",
        read_only=True,
        read_right="webseiten.analytics",
    ),
}
