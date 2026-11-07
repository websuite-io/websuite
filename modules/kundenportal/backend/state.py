"""
Ob eine Organisation im Portal ist (Kunden-Portal 0.5, Stufe 2) - für die Spalte „Portal“ in der
Liste der Organisationen im CRM.

Die Liste filtert und sortiert am Server über die Tabelle `crm_organizations`; Spalten anderer
Module stehen dort als Merkmal in `attributes` (`listFields` in `frontend/module.ts`). Darum schreibt
das Portal seinen Stand als `kundenportal.portal` an die Organisation (`set_organization_attributes`
aus `modules/crm/public/`), statt dass das CRM das Portal fragt:

- `registered` - mindestens ein aktiver Zugang,
- `invited` - kein aktiver Zugang, aber eine offene Einladung,
- leer - weder noch.

Neu geschrieben nach jeder Änderung an Zugängen und Einladungen (`sync`) und stündlich für alle
(`sync_all`, Zeitplan `kundenportal.portal_state`) - eine Einladung läuft ab, ohne dass jemand etwas tut.
"""

from django.db import transaction
from django.utils import timezone

from core.backend.platform.models import PortalAccount
from modules.crm.public import set_organization_attributes

from .models import Invitation

MODULE = "kundenportal"
REGISTERED, INVITED = "registered", "invited"


def open_invitations(organization_id=None):
    """Einladungen, die noch gelten: nicht eingelöst, nicht widerrufen, nicht abgelaufen."""
    query = Invitation.objects.filter(used_at__isnull=True, revoked_at__isnull=True, expires_at__gt=timezone.now())
    return query.filter(organization_id=str(organization_id)) if organization_id is not None else query


def state_of(organization_id) -> str:
    organization_id = str(organization_id)
    if PortalAccount.objects.filter(module=MODULE, subject=organization_id, user__is_active=True).exists():
        return REGISTERED
    if open_invitations(organization_id).exists():
        return INVITED
    return ""


def sync(organization_id) -> None:
    """Den Stand einer Organisation neu an sie schreiben - nach dem Speichern, damit er stimmt."""
    if not organization_id:
        return
    organization_id = str(organization_id)
    transaction.on_commit(lambda: set_organization_attributes(organization_id, MODULE, {"portal": state_of(organization_id)}))


def sync_all() -> str:
    """Alle Organisationen mit Zugang oder Einladung - auch, damit abgelaufene Einladungen verschwinden."""
    ids = set(PortalAccount.objects.filter(module=MODULE).values_list("subject", flat=True))
    ids |= set(Invitation.objects.values_list("organization_id", flat=True))
    for organization_id in ids:
        if organization_id:
            set_organization_attributes(organization_id, MODULE, {"portal": state_of(organization_id)})
    return f"{len(ids)}"
