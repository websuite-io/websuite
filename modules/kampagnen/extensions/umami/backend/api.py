"""
`GET /api/kampagnen/journey/organisation/{organisation}[?refresh=true]` - der Weg einer Organisation
aus Umami (die Organisationsseite zeigt ihn). Die alte Adresse je Lead gibt es seit CRM 0.9 nicht mehr.

Nur mit dem Recht `kampagnen.analytics` (Vorgabe: Administratoren) - jeder Besuch einer Person ist
personenbezogen (Sicherheits-Review 21.10.2026, entschieden 22.10.2026).
"""

from django.core.exceptions import ValidationError
from ninja import Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr
from modules.crm.public import visible_organizations

from core.backend.registry.rights import require_right

from . import journey

router = Router(auth=django_auth)


@router.get("/organisation/{organization_id}")
def organization_journey(request, organization_id: str, refresh: bool = False):
    """Erster Kontakt, Besuche, Quellen - eine Stunde zwischengespeichert, `refresh` holt neu."""
    require_right(request.user, "kampagnen.analytics")
    # Nur eine Organisation, die das Konto sieht - dieselbe Grenze wie `/api/db` (getrennte Kundenkartei).
    try:
        visible = visible_organizations(request.user).filter(pk=organization_id).exists()
    except (ValueError, ValidationError):
        visible = False
    if not visible:
        raise HttpError(404, tr("Diese Organisation gibt es nicht."))
    return journey.for_organization(organization_id, refresh=refresh)
