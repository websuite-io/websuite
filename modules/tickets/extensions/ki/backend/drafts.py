"""
Antwortvorschlaege mit Freigabe (KI 0.3): wann ein Entwurf entsteht, wie er geschrieben wird.

- **Anstoss:** ein neues Anliegen eines Kunden (Eintrag `created` mit `from_customer`) - nur, wenn
  „Antwortvorschläge automatisch“ an ist. In der Anfrage entsteht nur die Zeile `pending`, nichts geht
  an den KI-Dienst.
- **Schreiben:** die Aufgabe `tickets.ki.drafts` (jede Minute, `manage.py run_schedules`) nimmt die
  wartenden Zeilen, baut denselben Kontext wie der Knopf „Vorschlag“ (`context.py`, ohne interne
  Notizen) und fragt den Anbieter des Servers (`complete` aus `modules/ki/public`, die Verbindung
  der Art `ki`). Hoechstens `PER_RUN` je Lauf und `PER_HOUR` je Stunde - die Bremse der Aufgabe.
- **Freigabe:** der Entwurf liegt am Ticket, bis das Team ihn uebernimmt (in das Antwortfeld) oder
  verwirft. Von selbst geht nie etwas an den Kunden.
"""

import logging
import time

from django.core.cache import cache
from django.utils import timezone

from core.backend.i18n import tr
from modules.ki.public import GatewayError, complete, suggest_messages
from modules.tickets.public import team_ticket

from .context import build_for_team
from .models import SuggestedReply, TicketsKiSettings

log = logging.getLogger(__name__)

PER_RUN = 5
PER_HOUR = 30
MAX_TEXT = 6_000


def on_ticket_event(sender, ticket, event, **kwargs):
    """Ein Kunde hat ein Anliegen angelegt: einen Vorschlag vormerken - wenn das Team es so will."""
    if event.kind != "created" or not event.from_customer:
        return
    if not TicketsKiSettings.effective(ticket.company_id).auto_suggest:
        return
    if not SuggestedReply.objects.filter(ticket=ticket, status__in=SuggestedReply.OPEN).exists():
        SuggestedReply.objects.create(ticket=ticket, status=SuggestedReply.PENDING)


def _count(key: str, ttl: int) -> int:
    cache.add(key, 0, ttl)
    try:
        return cache.incr(key)
    except ValueError:
        cache.set(key, 1, ttl)
        return 1


def write_draft(reply: SuggestedReply) -> None:
    """Einen wartenden Entwurf schreiben - ohne Nutzer, mit dem Anbieter des Servers."""
    ticket = team_ticket(str(reply.ticket_id))
    if ticket is None or ticket["status"] == "done":
        reply.status = SuggestedReply.DISCARDED
        reply.save(update_fields=["status", "updated_at"])
        return
    context = build_for_team(ticket, internal=False)
    try:
        text = complete(None, suggest_messages(context), max_chars=MAX_TEXT).strip()
    except GatewayError as error:
        reply.status, reply.error = SuggestedReply.FAILED, str(error)[:300]
        reply.save(update_fields=["status", "error", "updated_at"])
        return
    reply.status, reply.text = (SuggestedReply.DRAFT, text) if text else (SuggestedReply.FAILED, "")
    reply.error = "" if text else tr("Die KI hat nichts vorgeschlagen.")
    reply.save(update_fields=["status", "text", "error", "updated_at"])


def generate_pending() -> str:
    """Die Aufgabe: wartende Entwuerfe schreiben, hoechstens `PER_RUN`, `PER_HOUR` je Stunde."""
    pending = list(SuggestedReply.objects.filter(status=SuggestedReply.PENDING).order_by("created_at")[:PER_RUN])
    written = 0
    for reply in pending:
        if _count(f"tickets.ki:drafts:h:{int(time.time()) // 3600}", 7200) > PER_HOUR:
            log.info("tickets.ki: Stundenlimit fuer Entwuerfe erreicht - der Rest wartet.")
            break
        write_draft(reply)
        written += 1
    return tr("{count} Vorschläge geschrieben", count=written) if written else tr("Nichts zu tun")


def current(ticket_id) -> SuggestedReply | None:
    """Der Entwurf, der am Ticket noch zaehlt - wartend oder fertig; `None` ohne."""
    return SuggestedReply.objects.filter(ticket_id=ticket_id, status__in=SuggestedReply.OPEN).order_by("-created_at").first()


def out(reply: SuggestedReply | None) -> dict:
    if reply is None:
        return {"draft": None}
    return {"draft": {"id": reply.pk, "status": reply.status, "text": reply.text,
                      "created_at": reply.created_at.isoformat(), "updated_at": reply.updated_at.isoformat()}}


def settle(reply: SuggestedReply, status: str) -> SuggestedReply:
    reply.status = status
    reply.updated_at = timezone.now()
    reply.save(update_fields=["status", "updated_at"])
    return reply
