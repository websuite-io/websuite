"""
Die Herkunft der Organisationen (je Einsendung) - gemeinsam (`scope="shared"`), nur lesbar: sie schreibt der Webhook.

Formulare stehen absichtlich nicht hier: ihr Schluessel waere sonst fuer jedes Konto lesbar.

Je Unternehmen (Core 1.3.5, Stufe 3): jede Herkunft traegt das Unternehmen ihres Formulars (`company_scoped`).
"""

from core.backend.database.tables import Table

from .models import Attribution

COLUMNS = (
    "id", "created_at", "organization_id", "contact_id", "form_id", "form_name",
    "utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "utm_id",
    "gclid", "fbclid", "li_fat_id", "msclkid", "click_ids", "visitor_id", "landing_page", "new_lead", "fields",
    # Abgeleitet - fuer die Liste, ohne zweite Abfrage. Seit CRM 0.9 ohne `lead_id`/`lead_status`.
    "organization_name", "organization_status", "contact_first_name", "contact_last_name",
)

TABLES = {
    "kampagnen_attributions": Table(
        Attribution,
        COLUMNS,
        readonly=COLUMNS,
        scope="shared",
        read_only=True,
        # Der Weg je Organisation (Quelle, Klick-Kennungen, Felder) - nur mit dem Recht, auch in der Sicherung.
        read_right="kampagnen.analytics",
        company_scoped=True,
        column_source={
            "organization_name": "organization.name",
            "organization_status": "organization.status",
            "contact_first_name": "contact.first_name",
            "contact_last_name": "contact.last_name",
        },
        search=("utm_source", "utm_campaign", "utm_medium", "form_name", "organization__name",
                "contact__last_name", "contact__email"),
    ),
}
