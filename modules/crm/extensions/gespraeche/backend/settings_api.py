"""
`/api/crm/gespraeche/einstellungen` - Arten, Ablage und Groessengrenze (CRM → Einstellungen →
Gespräche). Lesen ohne Adminrecht geht ueber `/api/crm/gespraeche/options`.

Nur Administratoren, nur mit Sitzung (`session_only`): die Grenze entscheidet, wie viel auf die Platte
des Servers darf - kein Schluessel und auf einer Demo kein Demo-Konto stellt sie hoeher (die Tuer der
Demo zaehlt den Router, dem die Adresse gehoert, `demo_gate._module_router`).
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

from . import options

router = Router(auth=django_auth)


def _admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das darf nur ein Administrator."))


@router.get("")
def get_settings(request):
    _admin(request)
    return {**options.current(), "hard_max_mb": options.HARD_MAX_MB}


@router.put("")
def put_settings(request, body: dict = Body(...)):
    _admin(request)
    try:
        return {**options.save(body), "hard_max_mb": options.HARD_MAX_MB}
    except DataRuleError as error:
        raise HttpError(400, str(error)) from error
