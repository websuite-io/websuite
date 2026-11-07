"""
Was die Kampagnen anderen anbieten - vor allem ihren Erweiterungen (`kampagnen.umami`).
Wer hier importiert, braucht `kampagnen` in `depends_on` (oder ist eine Erweiterung der Kampagnen).
"""

from django.core.exceptions import ValidationError

from modules.kampagnen.backend.models import Attribution
from modules.kampagnen.backend.visitors import register_visitor_source

__all__ = ["organization_attributions", "register_visitor_source"]


def organization_attributions(organization_id) -> list[dict]:
    """
    Die Einsendungen einer Organisation (seit CRM 0.7 haengt die Herkunft an ihr), aelteste zuerst:
    mit Organisation, Person (`contact_id`, seit CRM 0.9 statt `lead_id`), Formular, Kampagne und
    Besucher-Kennung.
    """
    try:
        return [
            {"organization_id": str(a.organization_id), "contact_id": str(a.contact_id) if a.contact_id else None,
             "created_at": a.created_at, "form_name": a.form_name, "utm_campaign": a.utm_campaign,
             "visitor_id": a.visitor_id}
            for a in Attribution.objects.filter(organization_id=organization_id).order_by("created_at")
        ]
    except (ValueError, ValidationError):
        return []
