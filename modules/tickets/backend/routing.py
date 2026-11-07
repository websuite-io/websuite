"""
Kategorien, Warteschlangen und Zuweisung nach Regel (Ticket 0.6).

- **Kategorie** (`Ticket.category`): ein Schluessel aus den Einstellungen des Unternehmens
  (`TicketRouting.categories`) - „Drucker“, „Rechnung“ …
- **Warteschlange** (`Ticket.queue`): der Name einer Gruppe, die Tickets bearbeitet
  (`TicketRouting.queues`). „Meine Gruppe“ in der Liste sind die Warteschlangen der eigenen Gruppen.
- **Regeln** (`TicketRouting.rules`): ein neues Ticket - oder eines, dessen Kategorie sich aendert -
  kommt in die Warteschlange der Regel und, wenn sie eine Person nennt und noch niemand zustaendig
  ist, an diese Person. Eine Regel aendert nie, was schon gesetzt ist.

**Automatisch zuteilen** (Ticket 0.7, `assign_automatically`): nennt keine Regel eine Person, bekommt
ein neues Ticket - wenn eingeschaltet - den Betreuer seiner Organisation im CRM (der Stand im
Unternehmen des Tickets), sonst reihum ein Mitglied seiner Warteschlange: wer in dieser Warteschlange
am laengsten kein neues Ticket bekam, nur aktive Konten des Teams und nicht, wer sich abwesend gemeldet
hat (`TicketNotifySettings.away`). Tickets, die ein anderes System spiegelt (Deck, Helpdesk), teilt das
nie zu - dort wird zugeteilt.

Je Unternehmen (Core 1.3.5, Stufe 6, `CompanySettings`): ein Ticket nimmt die Einstellungen seines
Unternehmens, ohne eigene die gemeinsamen. **Zustaendig** wird nur, wer zum Team des Unternehmens
gehoert (`companies.team_members`) - nie ein Portal-Konto, auf keinem Weg (Lehre aus dem
CRM-Review vom 28.10.2026). Kategorie und Warteschlange sieht das Portal nie.
"""

import re

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

KEY = re.compile(r"^[a-z0-9][a-z0-9_-]{0,59}$")
MAX_ITEMS = 100


def settings_for(company_id):
    from .models import TicketRouting

    return TicketRouting.effective(company_id)


def routing_before(ticket):
    """Kategorie und Zustaendiger vor dem Speichern - `None` beim Anlegen."""
    if ticket._state.adding or not ticket.pk:
        return None
    return type(ticket).objects.filter(pk=ticket.pk).values("category", "queue", "assigned_to_id").first()


def apply_rules(ticket) -> None:
    if not ticket.category:
        return
    routing = settings_for(ticket.company_id)
    for rule in routing.rules or []:
        if rule.get("category") != ticket.category:
            continue
        if not ticket.queue and rule.get("queue") in (routing.queues or []):
            ticket.queue = rule["queue"]
        assignee = rule.get("assign_to")
        if not ticket.assigned_to_id and assignee and _team_member(assignee, ticket.company_id):
            ticket.assigned_to_id = assignee
        return


def _mirrored(ticket) -> bool:
    from .merge import MERGEABLE_SOURCES

    return ticket.external_source not in MERGEABLE_SOURCES


def assign_automatically(ticket, *, new: bool) -> None:
    """Ohne Zustaendigen: Betreuer der Organisation (nur neu), sonst reihum in der Warteschlange."""
    if ticket.assigned_to_id or _mirrored(ticket):
        return
    routing = settings_for(ticket.company_id)
    assign = routing.assign or {}
    if new and assign.get("organization_owner") and ticket.organization_id:
        owner = organization_owner(ticket.organization_id, ticket.company_id)
        if owner and _team_member(owner, ticket.company_id):
            ticket.assigned_to_id = owner
            return
    if ticket.queue and ticket.queue in (assign.get("round_robin") or []) and ticket.queue in (routing.queues or []):
        ticket.assigned_to_id = next_in_queue(ticket.queue, ticket.company_id)


def organization_owner(organization_id, company_id):
    """Der Betreuer der Organisation im Unternehmen des Tickets (CRM) - oder `None`."""
    from modules.crm.public import organization_state

    state = organization_state(organization_id, company_id) if company_id else None
    return (state or {}).get("assigned_to_id")


def queue_members(queue: str, company_id):
    """Wer reihum Tickets dieser Warteschlange bekommt: aktiv, im Team des Unternehmens, in der Gruppe, nicht abwesend."""
    from core.backend.database.companies import team_members

    from .models import TicketNotifySettings

    away = TicketNotifySettings.objects.filter(away=True).values("user_id")
    return (team_members([company_id] if company_id else []).filter(groups__name=queue)
            .exclude(pk__in=away).order_by("pk"))


def next_in_queue(queue: str, company_id):
    """Wer in dieser Warteschlange am laengsten kein neues Ticket bekam - wer noch keines hatte, zuerst."""
    from django.db.models import Max

    from .models import Ticket

    members = list(queue_members(queue, company_id).values_list("pk", flat=True))
    if not members:
        return None
    last = dict(Ticket.all_objects.filter(company_id=company_id, queue=queue, assigned_to_id__in=members)
                .values("assigned_to_id").annotate(last=Max("created_at")).values_list("assigned_to_id", "last"))
    never = [pk for pk in members if pk not in last]
    if never:
        return never[0]
    return min(members, key=lambda pk: (last[pk], pk))


def _team_member(user_id, company_id) -> bool:
    from core.backend.database.companies import is_team_member

    return is_team_member(user_id, [company_id] if company_id else [])


def check_routing(ticket, before) -> None:
    """Nur bekannte Kategorien und Warteschlangen; zustaendig nur jemand aus dem Team des Unternehmens."""
    ticket.category = (ticket.category or "").strip()
    ticket.queue = (ticket.queue or "").strip()
    routing = None
    if ticket.category and (before is None or before["category"] != ticket.category):
        routing = settings_for(ticket.company_id)
        if ticket.category not in {c.get("key") for c in routing.categories or []}:
            raise DataRuleError(tr("Diese Kategorie gibt es nicht."))
    if ticket.queue and (before is None or before["queue"] != ticket.queue):
        routing = routing or settings_for(ticket.company_id)
        if ticket.queue not in (routing.queues or []):
            raise DataRuleError(tr("Diese Warteschlange gibt es nicht."))
    if ticket.assigned_to_id and (before is None or before["assigned_to_id"] != ticket.assigned_to_id):
        if not _team_member(ticket.assigned_to_id, ticket.company_id):
            raise DataRuleError(tr("Zuständig kann nur jemand aus dem Team des Unternehmens sein."))


def clean(body: dict) -> dict:
    """Die Einstellungen aus der Anfrage - Schluessel, Gruppen und Regeln geprueft."""
    from django.contrib.auth.models import Group

    categories, seen = [], set()
    for item in (body.get("categories") or [])[:MAX_ITEMS + 1]:
        if not isinstance(item, dict):
            raise ValueError(tr("Die Kategorien sind falsch angegeben."))
        key, label = str(item.get("key") or "").strip().lower(), " ".join(str(item.get("label") or "").split())[:80]
        if not KEY.match(key) or not label or key in seen:
            raise ValueError(tr("Jede Kategorie braucht einen eigenen Schlüssel (a-z, 0-9) und einen Namen."))
        seen.add(key)
        categories.append({"key": key, "label": label})
    queues = []
    for name in body.get("queues") or []:
        name = str(name or "").strip()
        if name and name not in queues:
            queues.append(name[:150])
    known = set(Group.objects.filter(name__in=queues).values_list("name", flat=True))
    if set(queues) - known:
        raise ValueError(tr("Eine Warteschlange ist eine Gruppe - diese gibt es nicht: {names}.",
                            names=", ".join(sorted(set(queues) - known))))
    rules = []
    for rule in body.get("rules") or []:
        if not isinstance(rule, dict):
            raise ValueError(tr("Die Regeln sind falsch angegeben."))
        category, queue = str(rule.get("category") or ""), str(rule.get("queue") or "")
        assign = rule.get("assign_to")
        if category not in seen or (queue and queue not in queues):
            raise ValueError(tr("Eine Regel nennt eine Kategorie und eine Warteschlange aus der Liste."))
        if assign not in (None, ""):
            if isinstance(assign, bool) or not isinstance(assign, int):
                raise ValueError(tr("Die Regeln sind falsch angegeben."))
        rules.append({"category": category, "queue": queue, "assign_to": assign or None})
    if len(categories) > MAX_ITEMS or len(queues) > MAX_ITEMS or len(rules) > MAX_ITEMS:
        raise ValueError(tr("Höchstens {n} Einträge je Liste.", n=MAX_ITEMS))
    raw = body.get("assign") if isinstance(body.get("assign"), dict) else {}
    round_robin = [q for q in dict.fromkeys(str(q or "") for q in raw.get("round_robin") or []) if q]
    if set(round_robin) - set(queues):
        raise ValueError(tr("Reihum geht nur in einer Warteschlange aus der Liste."))
    assign = {"organization_owner": raw.get("organization_owner") is True, "round_robin": round_robin}
    return {"categories": categories, "queues": queues, "rules": rules, "assign": assign}


def check_assignees(rules, company_id) -> None:
    """Eine Regel teilt nur jemandem aus dem Team des Unternehmens zu (bei „für alle“: allen Unternehmen)."""
    from core.backend.database.companies import team_members
    from core.backend.platform.models import Company

    companies = [company_id] if company_id else list(Company.objects.filter(active=True).values_list("pk", flat=True))
    for rule in rules:
        if rule["assign_to"] and not team_members(companies).filter(pk=rule["assign_to"]).exists():
            raise ValueError(tr("Zuständig kann nur jemand aus dem Team des Unternehmens sein."))


def out(routing) -> dict:
    assign = routing.assign or {}
    return {"categories": routing.categories or [], "queues": routing.queues or [], "rules": routing.rules or [],
            "assign": {"organization_owner": assign.get("organization_owner") is True,
                       "round_robin": list(assign.get("round_robin") or [])}}
