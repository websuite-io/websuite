"""`/api/crm/mail` - die Mails einer Organisation fuer ihre Seite im CRM. Aus: 404 (Tuer des Core)."""

import uuid

from ninja import Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.i18n import tr
from modules.crm.public import visible_organizations
from modules.mail.public import may_read, messages_for_target

from .assign import TARGET

router = Router(auth=django_auth)


@router.get("/organizations/{organization_id}/mails")
def organization_mails(request, organization_id: uuid.UUID):
    """Die Mails der Organisation - nur mit dem Recht „Mails lesen“, nur aus Postfaechern des Kontos."""
    if not may_read(request.user):
        raise HttpError(403, tr("Mails lesen braucht das Recht „Mails lesen“."))
    if not visible_organizations(request.user).filter(pk=organization_id).exists():
        raise HttpError(404, tr("Diese Organisation gibt es nicht."))
    return {"mails": messages_for_target(request.user, TARGET, organization_id, limit=30)}
