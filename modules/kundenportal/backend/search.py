"""
Was das Kunden-Portal zur Suche in der Kopfzeile beiträgt (Kunden-Portal 1.0, Core 1.3.8 `register_search`).

Portal-Zugänge nach Name, E-Mail und Benutzername - für die, die sie verwalten: Administratoren
(`api.require_admin`), nur Zugänge der Unternehmen, die das Konto gerade sieht (`visible_ids`, wie
`/api/kundenportal/accounts`), und nur an Organisationen, die es im CRM sieht (`visible_organizations`).
Der Treffer öffnet die Organisation; dort steht die Karte mit ihren Zugängen. Angemeldet mit `session_only`
wie der Router `/api/kundenportal`: mit einem API-Schlüssel findet die Suche hier nichts.
"""

from django.db.models import Q

from core.backend.database.companies import visible_ids
from core.backend.platform.models import PortalAccount
from modules.crm.public import visible_organizations

MODULE = "kundenportal"
#: So viele Zugänge sieht die Suche höchstens an, bevor sie die unsichtbaren Organisationen aussortiert.
SCAN = 50


def search(user, text: str, limit: int) -> list[dict]:
    text = (text or "").strip()[:100]
    if not text or not user.is_staff:
        return []
    condition = (Q(user__first_name__icontains=text) | Q(user__last_name__icontains=text)
                 | Q(user__email__icontains=text) | Q(user__username__icontains=text))
    words = text.split(None, 1)
    if len(words) == 2:
        condition |= Q(user__first_name__icontains=words[0], user__last_name__icontains=words[1])
    found = list(PortalAccount.objects.select_related("user")
                 .filter(condition, module=MODULE, company_id__in=visible_ids(user))
                 .order_by("user__last_name", "user__first_name", "user__username")[:SCAN])
    if not found:
        return []
    organizations = dict(visible_organizations(user).filter(pk__in={a.subject for a in found})
                         .values_list("pk", "name"))
    names = {str(pk): name for pk, name in organizations.items()}
    hits = []
    for account in found:
        organization = names.get(account.subject)
        if organization is None:
            continue
        person = account.user
        title = " ".join(p for p in (person.first_name, person.last_name) if p) or person.email or person.username
        hits.append({"title": title, "kind": "kundenportal.search.account",
                     "href": f"/crm/organisation/{account.subject}",
                     "detail": " · ".join(p for p in (person.email if person.email != title else "", organization) if p)})
        if len(hits) >= limit:
            break
    return hits
