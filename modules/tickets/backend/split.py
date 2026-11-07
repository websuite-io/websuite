"""
Ein Ticket aufteilen (Ticket 0.7): ausgewaehlte Kommentare gehen in ein neues Ticket.

Wofuer: ein Kunde schreibt in eine laufende Unterhaltung ein zweites Anliegen. Das neue Ticket gehoert
derselben Organisation, demselben Kontakt und demselben Unternehmen wie das alte, nimmt Prioritaet,
Kategorie, Warteschlange und Zustaendigen mit und bekommt seine Nummer unter demselben `parent` (also im
selben Projekt, solange `projekte.tickets` es dort einordnet). Die Kommentare ziehen mit ihren Anhaengen
um - sie stehen danach nur noch im neuen Ticket. In beiden steht ein Eintrag „aufgeteilt“ mit dem
Verweis auf das andere (nur fuer das Team).

Geprueft wird wie beim Zusammenfuehren (`merge.py`):

- **Das Ticket** sieht das Konto und darf es aendern, seine Organisation sieht es im CRM (`api.py`).
- **Nur Kommentare** dieses Tickets (keine Statuswechsel, kein „angelegt“), hoechstens `MAX_EVENTS`.
- **Tickets aus einem anderen System** (Deck, Helpdesk, NocoDB …) halten an - dort aufteilen.
- **Portal:** die Organisation bleibt dieselbe, also lesen dieselben Kunden die Antworten weiter; was
  intern war, bleibt intern. Das neue Ticket antwortet nicht per Mail (`tickets.mail` kennt es nicht).
- Der Lauf: nur mit Sitzung (nie Schluessel oder MCP, `session_only` am Router), gebremst, das Ticket
  gesperrt (`select_for_update`); ein Kommentar, der inzwischen woanders ist, ergibt 409.
"""

from datetime import timedelta

from django.db import transaction
from django.db.models import Min
from django.dispatch import Signal
from django.utils import timezone

from core.backend.database.actor import acting_as
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

from .merge import MERGEABLE_SOURCES
from .models import Ticket, TicketAttachment, TicketEvent

#: Nach dem Umzug, in derselben Transaktion: `source_id`, `target_id`, `event_ids`, `user` - Erweiterungen
#: ziehen mit, was an den Eintraegen haengt (etwa das Projekt in `projekte.tickets`).
ticket_split = Signal()

MAX_EVENTS = 500
MAX_TITLE = 300


class SplitConflict(Exception):
    """Ticket oder Kommentare gibt es so nicht mehr."""


def _clean_ids(event_ids) -> list[str]:
    if not isinstance(event_ids, list) or not event_ids:
        raise DataRuleError(tr("Bitte mindestens einen Kommentar wählen."))
    if len(event_ids) > MAX_EVENTS:
        raise DataRuleError(tr("Höchstens {n} Einträge auf einmal.", n=MAX_EVENTS))
    import uuid

    cleaned = []
    for value in event_ids:
        try:
            cleaned.append(str(uuid.UUID(str(value))))
        except (ValueError, TypeError):
            raise DataRuleError(tr("Diesen Eintrag gibt es an diesem Ticket nicht.")) from None
    return sorted(set(cleaned))


def plan(source: Ticket, event_ids) -> dict:
    """Was umzieht und was anhaelt - schreibt nichts."""
    ids = _clean_ids(event_ids)
    blocked = []
    if source.external_source not in MERGEABLE_SOURCES:
        blocked.append(tr("{number} kommt aus einem anderen System ({source}) - dort aufteilen.",
                          number=source.display_id, source=source.external_source))
    events = TicketEvent.objects.filter(ticket=source, pk__in=ids)
    found = list(events.values_list("pk", "kind"))
    if len(found) != len(ids):
        raise DataRuleError(tr("Diesen Eintrag gibt es an diesem Ticket nicht."))
    if any(kind != TicketEvent.COMMENT for _pk, kind in found):
        blocked.append(tr("Nur Kommentare lassen sich in ein neues Ticket nehmen."))
    return {
        "source": {"id": str(source.pk), "number": source.display_id, "title": source.title},
        "moves": {"events": len(found), "attachments": TicketAttachment.objects.filter(event_id__in=ids).count(),
                  "public": events.filter(public=True).count()},
        "blocked": blocked,
        # Dieselbe Organisation: dieselben Kunden lesen die oeffentlichen Antworten im neuen Ticket.
        "portal": bool(source.organization_id) and events.filter(public=True).exists(),
    }


def _assignee(source: Ticket):
    from core.backend.database.companies import is_team_member

    if source.assigned_to_id and is_team_member(source.assigned_to_id, [source.company_id]):
        return source.assigned_to_id
    return None


def split(source_id, event_ids, user, *, title: str, description: str = "") -> dict:
    title = " ".join(str(title or "").split())[:MAX_TITLE]
    if not title:
        raise DataRuleError(tr("Bitte einen Betreff angeben."))
    ids = _clean_ids(event_ids)
    if TicketEvent.objects.filter(ticket_id=source_id, pk__in=ids).count() != len(ids):
        raise DataRuleError(tr("Diesen Eintrag gibt es an diesem Ticket nicht."))
    with transaction.atomic():
        source = Ticket.objects.select_for_update().filter(pk=source_id).first()
        if source is None:
            raise SplitConflict(tr("Dieses Ticket gibt es nicht mehr."))
        if TicketEvent.objects.filter(ticket=source, pk__in=ids).count() != len(ids):
            raise SplitConflict(tr("Ein Kommentar ist inzwischen nicht mehr an diesem Ticket - bitte neu laden."))
        found = plan(source, ids)
        if found["blocked"]:
            raise DataRuleError(found["blocked"][0])
        with acting_as(user):
            target = Ticket(user=user, title=title, description=str(description or "").strip()[:20_000],
                            priority=source.priority, organization_id=source.organization_id,
                            contact_id=source.contact_id, category=source.category, queue=source.queue,
                            assigned_to_id=_assignee(source))
            target.company_id = source.company_id
            if source.organization_id and source.parent:
                # Unter derselben Nummer davor - im selben Projekt, wenn `projekte.tickets` einordnet.
                target.parent_hint = source.parent
            target.save()
        moved = TicketEvent.objects.filter(ticket=source, pk__in=ids)
        earliest = moved.aggregate(m=Min("created_at"))["m"] or timezone.now()
        moved_count = moved.update(ticket=target)
        files = TicketAttachment.objects.filter(event_id__in=ids).update(ticket=target)
        # „Angelegt“ und „aufgeteilt aus“ stehen vor den umgezogenen Kommentaren.
        TicketEvent.objects.filter(ticket=target, kind=TicketEvent.CREATED).update(
            created_at=earliest - timedelta(milliseconds=2))
        link_back = TicketEvent.objects.create(ticket=target, user=user, kind=TicketEvent.SPLIT, public=False,
                                               changes={"split_from": [str(source.pk), source.display_id]})
        TicketEvent.objects.filter(pk=link_back.pk).update(created_at=earliest - timedelta(milliseconds=1))
        TicketEvent.objects.create(ticket=source, user=user, kind=TicketEvent.SPLIT, public=False,
                                   changes={"split_to": [str(target.pk), target.display_id]})
        ticket_split.send(sender=Ticket, source_id=str(source.pk), target_id=str(target.pk), event_ids=ids, user=user)
        now = timezone.now()
        Ticket.objects.filter(pk__in=[source.pk, target.pk]).update(updated_at=now)
    return {"target": str(target.pk), "number": target.display_id,
            "moved": {"events": moved_count, "attachments": files}}
