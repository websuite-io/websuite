"""
Zwei Organisationen des CRM gehen in einer auf (CRM 0.8, `modules.crm.public.organization_merged`) -
was das Kunden-Portal dafuer tut.

Das Portal haelt die Organisation als **Kennung in Text** (`PortalAccount.subject`, `Invitation`,
`OrganizationContact`), nicht als Fremdschluessel - die schreibt das CRM nicht selbst um. Darum:

- `check` (vor dem Zusammenfuehren, Vorschau und Lauf): wie viele Zugaenge die Beteiligten haben -
  deren Kunden sehen danach alles der zusammengefuehrten Organisation, also eigene Bestaetigung
  (`portal`); und welcher eigene Ansprechpartner verloren ginge (`dropped`), weil das Ziel im selben
  Unternehmen schon einen hat.
- `merged` (in der Transaktion): Zugaenge, Einladungen und Ansprechpartner zeigen aufs Ziel; der Stand
  in der Liste der Organisationen wird neu geschrieben.

Verbunden ueber `connect_receiver(..., module="kundenportal")` - ist das Modul aus, laeuft nichts.
"""

from __future__ import annotations

from core.backend.i18n import tr
from core.backend.platform.models import PortalAccount

from .models import Invitation, OrganizationContact
from .state import MODULE, sync


def _contacts_lost(source_ids: list[str], target_id: str) -> int:
    taken = set(OrganizationContact.objects.filter(organization_id=target_id).values_list("company_id", flat=True))
    return OrganizationContact.objects.filter(organization_id__in=source_ids, company_id__in=taken).count()


def check(sender, source_ids, target_id, user, **kwargs) -> list[dict]:
    source_ids = [str(i) for i in source_ids]
    out = []
    accounts = PortalAccount.objects.filter(module=MODULE, subject__in=[str(target_id), *source_ids]).count()
    if accounts:
        out.append({"kind": "kundenportal.portalaccount", "label": tr("Zugänge im Kunden-Portal"), "count": accounts,
                    "portal": True})
    invitations = Invitation.objects.filter(organization_id__in=source_ids, used_at__isnull=True,
                                            revoked_at__isnull=True).count()
    if invitations:
        out.append({"kind": "kundenportal.invitation", "label": tr("Einladungen ins Kunden-Portal"),
                    "count": invitations})
    lost = _contacts_lost(source_ids, str(target_id))
    if lost:
        out.append({"kind": "kundenportal.organizationcontact", "label": tr("Eigene Ansprechpartner im Portal"),
                    "count": lost, "dropped": True})
    return out


def merged(sender, source_id, target_id, user, **kwargs) -> None:
    source_id, target_id = str(source_id), str(target_id)
    PortalAccount.objects.filter(module=MODULE, subject=source_id).update(subject=target_id)
    Invitation.objects.filter(organization_id=source_id).update(organization_id=target_id)
    taken = set(OrganizationContact.objects.filter(organization_id=target_id).values_list("company_id", flat=True))
    # Der Ansprechpartner des Ziels bleibt; den der Quelle im selben Unternehmen hat die Vorschau genannt.
    OrganizationContact.objects.filter(organization_id=source_id, company_id__in=taken).delete()
    OrganizationContact.objects.filter(organization_id=source_id).update(organization_id=target_id)
    sync(target_id)
