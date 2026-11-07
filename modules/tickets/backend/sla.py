"""
Fristen der Tickets (Ticket 0.5): erste Antwort und Loesung je Prioritaet.

- **Erste Antwort** ist die erste Antwort des Teams an den Kunden (oeffentlicher Kommentar, nicht
  vom Kunden) oder der erste Wechsel weg von „Offen“ - gesetzt in `mark_response`.
- **Loesung** ist „Erledigt“ (`closed_at`).
- Gerechnet ab dem Anlegen - durchgehend (Kalenderzeit) oder, mit **Geschaeftszeiten** (Ticket 0.6),
  nur an Arbeitstagen zwischen Beginn und Ende, ohne Feiertage, in der Zeitzone des Unternehmens
  (Vorgabe Europe/Berlin). „Wartet“ haelt die Uhr nicht an.
- Faellig steht am Ticket (`response_due_at`, `resolve_due_at`): beim Anlegen und bei neuer
  Prioritaet gerechnet, nach dem Aendern der Fristen fuer alle offenen Tickets neu (`refresh_due`) -
  bei vielen offenen Tickets nicht in der Anfrage, sondern im Zeitplan `tickets.sla.refresh`
  (`request_refresh`, Ticket 1.0).
  So rechnen Liste, Ampel und Zeitplan mit demselben Zeitpunkt.
- **Bald faellig** (das letzte Viertel der Frist): eine Meldung an den Zustaendigen (`notify.py`).

`check()` laeuft als Zeitplan: verstreicht eine Frist, steht der Zeitpunkt am Ticket und das
Ereignis `tickets.ticket.sla_breached` geht hinaus - je Frist und Ticket genau einmal. Die Liste
rechnet den Stand selbst (`frontend/lib/sla.ts`), aus `GET /api/tickets/sla`.
"""

import re
from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.utils import timezone

from .models import Ticket, TicketEvent, TicketSla
from core.backend.i18n import tr

PRIORITIES = [value for value, _ in Ticket.PRIORITIES]
KINDS = ("response", "resolve")
#: Ab wann „bald faellig“: das letzte Viertel der Frist (wie `frontend/lib/sla.ts`).
SOON = 0.25
#: Laenger als ein Jahr ist keine Frist mehr.
MAX_MINUTES = 366 * 24 * 60


def clean_targets(raw) -> dict:
    """Nur bekannte Prioritaeten und Arten, ganze Minuten zwischen 1 und einem Jahr."""
    if not isinstance(raw, dict):
        raise ValueError(tr("Die Fristen fehlen."))
    targets = {}
    for priority in PRIORITIES:
        entry = raw.get(priority) or {}
        if not isinstance(entry, dict):
            raise ValueError(tr("Die Fristen sind falsch angegeben."))
        cleaned = {}
        for kind in KINDS:
            value = entry.get(kind)
            if value in (None, ""):
                continue
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 1 <= value <= MAX_MINUTES:
                raise ValueError(tr("Eine Frist ist eine Zahl von Minuten, höchstens ein Jahr."))
            cleaned[kind] = int(value)
        if cleaned:
            targets[priority] = cleaned
    return targets


DEFAULT_TIMEZONE = "Europe/Berlin"
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
#: So weit sucht die Rechnung nach Arbeitszeit - danach gilt die Frist als nicht erreichbar.
SEARCH_DAYS = 3 * 366
MAX_HOLIDAYS = 400


def clean_hours(raw) -> dict:
    """Wochentage (0 = Montag), Beginn vor Ende, gueltige Zeitzone, Feiertage als Tage."""
    if raw in (None, ""):
        return {}
    if not isinstance(raw, dict):
        raise ValueError(tr("Die Geschäftszeiten sind falsch angegeben."))
    days = raw.get("days") or []
    if not isinstance(days, list) or any(isinstance(d, bool) or d not in range(7) for d in days):
        raise ValueError(tr("Die Arbeitstage sind falsch angegeben."))
    start, end = str(raw.get("start") or "08:00"), str(raw.get("end") or "17:00")
    if not _TIME.match(start) or not _TIME.match(end) or start >= end:
        raise ValueError(tr("Beginn und Ende als Uhrzeit (08:00), der Beginn vor dem Ende."))
    zone = str(raw.get("timezone") or DEFAULT_TIMEZONE)
    try:
        ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError(tr("Diese Zeitzone gibt es nicht."))
    holidays = raw.get("holidays") or []
    if not isinstance(holidays, list) or len(holidays) > MAX_HOLIDAYS:
        raise ValueError(tr("Feiertage als Liste von Tagen, höchstens {n}.", n=MAX_HOLIDAYS))
    clean_days = []
    for value in holidays:
        value = str(value or "").strip()
        try:
            if not _DAY.match(value):
                raise ValueError
            date.fromisoformat(value)
        except ValueError:
            raise ValueError(tr("Ein Feiertag ist ein Tag wie 2026-12-25 - nicht {value}.", value=value[:20]))
        clean_days.append(value)
    return {"enabled": raw.get("enabled") is True, "days": sorted(set(days)), "start": start, "end": end,
            "timezone": zone, "holidays": sorted(set(clean_days))}


def add_business_minutes(start: datetime, minutes: int, hours: dict) -> datetime | None:
    """
    `start` plus `minutes` Arbeitszeit. Ohne eingeschaltete Geschaeftszeiten durchgehend; ohne
    Arbeitstage oder ohne Arbeitszeit in drei Jahren `None` (keine erreichbare Frist).
    """
    if not hours or not hours.get("enabled"):
        return start + timedelta(minutes=minutes)
    days = set(hours.get("days") or [])
    if not days:
        return None
    zone = ZoneInfo(hours.get("timezone") or DEFAULT_TIMEZONE)
    opens = time.fromisoformat(hours.get("start") or "08:00")
    closes = time.fromisoformat(hours.get("end") or "17:00")
    holidays = set(hours.get("holidays") or [])
    left = timedelta(minutes=minutes)
    current = start.astimezone(zone)
    day = current.date()
    for _ in range(SEARCH_DAYS):
        if day.weekday() in days and day.isoformat() not in holidays:
            window_start = datetime.combine(day, opens, tzinfo=zone)
            window_end = datetime.combine(day, closes, tzinfo=zone)
            begin = max(current, window_start)
            if begin < window_end:
                available = window_end - begin
                if left <= available:
                    return (begin + left).astimezone(start.tzinfo or dt_timezone.utc)
                left -= available
        day += timedelta(days=1)
        current = datetime.combine(day, time(0, 0), tzinfo=zone)
    return None


def settings_out(sla: TicketSla) -> dict:
    return {"enabled": sla.enabled, "targets": sla.targets, "hours": sla.hours or {}}


def for_companies(company_ids) -> dict:
    """
    Was die Liste braucht (Stufe 6): die gemeinsamen Fristen und, je Unternehmen mit eigenen, deren -
    nur fuer die Unternehmen, die das Konto sieht.
    """
    shared = TicketSla.shared()
    own = TicketSla.objects.filter(company_id__in=list(company_ids)).exclude(pk=1)
    return {**settings_out(shared), "companies": {str(row.company_id): settings_out(row) for row in own}}


def due(ticket: Ticket, kind: str, targets: dict, hours: dict | None = None):
    minutes = (targets.get(ticket.priority) or {}).get(kind)
    if not minutes:
        return None
    return add_business_minutes(ticket.created_at or timezone.now(), minutes, hours or {})


def due_dates(ticket: Ticket, sla: TicketSla | None = None) -> tuple:
    """Faellig fuer erste Antwort und Loesung - mit den Fristen und Geschaeftszeiten des Unternehmens."""
    sla = sla or TicketSla.effective(ticket.company_id)
    if not sla.enabled or not sla.targets:
        return None, None
    return tuple(due(ticket, kind, sla.targets, sla.hours) for kind in KINDS)


def store_due(ticket: Ticket) -> None:
    """Am Ticket festhalten, wann es faellig ist - nach dem Anlegen und bei neuer Prioritaet."""
    response, resolve = due_dates(ticket)
    if (response, resolve) != (ticket.response_due_at, ticket.resolve_due_at):
        Ticket.objects.filter(pk=ticket.pk).update(response_due_at=response, resolve_due_at=resolve)
        ticket.response_due_at, ticket.resolve_due_at = response, resolve


#: So viele Tickets schreibt `refresh_due` in einer Abfrage.
BATCH = 500


def _affected(company_id=None):
    """Die offenen Tickets, deren Faelligkeit an diesen Fristen haengt."""
    tickets = Ticket.objects.exclude(status=Ticket.DONE)
    if company_id:
        return tickets.filter(company_id=company_id)
    own = set(TicketSla.objects.exclude(pk=1).exclude(company=None).values_list("company_id", flat=True))
    return tickets.exclude(company_id__in=own)


def refresh_due(company_id=None) -> int:
    """
    Nach dem Aendern der Fristen: die offenen Tickets neu rechnen - die des Unternehmens, bei den
    gemeinsamen alle ohne eigene Fristen ihres Unternehmens.
    """
    count = 0
    cache: dict = {}
    changed: list = []
    fields = ("pk", "priority", "created_at", "company_id", "response_due_at", "resolve_due_at")
    for ticket in _affected(company_id).only(*fields).iterator(chunk_size=BATCH):
        key = str(ticket.company_id)
        if key not in cache:
            cache[key] = TicketSla.effective(ticket.company_id)
        response, resolve = due_dates(ticket, cache[key])
        if (response, resolve) != (ticket.response_due_at, ticket.resolve_due_at):
            ticket.response_due_at, ticket.resolve_due_at = response, resolve
            changed.append(ticket)
        if len(changed) >= BATCH:
            count += Ticket.objects.bulk_update(changed, ["response_due_at", "resolve_due_at"])
            changed = []
    if changed:
        count += Ticket.objects.bulk_update(changed, ["response_due_at", "resolve_due_at"])
    return count


#: Bis zu so vielen offenen Tickets rechnet das Speichern der Fristen gleich - darueber der Zeitplan.
REFRESH_NOW = 500


def request_refresh(company_id=None) -> bool:
    """
    Nach dem Aendern der Fristen (`PUT`/`DELETE /api/tickets/sla`): wenige offene Tickets gleich neu
    rechnen, viele dem Zeitplan `tickets.sla.refresh` geben - die Anfrage bleibt kurz. `True`, wenn es
    im Zeitplan liegt. Die Meldung verstrichener Fristen (`check`) rechnet ohnehin frisch.
    """
    from .models import TicketSlaRefresh

    key = str(company_id or "")
    if _affected(company_id).count() <= REFRESH_NOW:
        refresh_due(company_id)
        # Ein aelterer Auftrag fuer dieselben Fristen ist damit erledigt.
        TicketSlaRefresh.objects.filter(key=key).delete()
        return False
    TicketSlaRefresh.objects.update_or_create(key=key, defaults={"requested_at": timezone.now()})
    return True


def refresh_pending() -> str:
    """
    Zeitplan `tickets.sla.refresh`: die offenen Auftraege abarbeiten. Ein Auftrag, der waehrend des
    Rechnens neu kam (`requested_at` spaeter), bleibt fuer den naechsten Lauf liegen.
    """
    from .models import TicketSlaRefresh

    jobs = list(TicketSlaRefresh.objects.values_list("key", "requested_at"))
    if not jobs:
        return "nichts neu zu rechnen"
    changed = 0
    for key, requested_at in jobs:
        changed += refresh_due(key or None)
        TicketSlaRefresh.objects.filter(key=key, requested_at=requested_at).delete()
    return f"{changed} Tickets neu gerechnet"


def mark_response(event: TicketEvent) -> None:
    """Die erste Reaktion des Teams festhalten - aus dem Verlauf (`signals`)."""
    ticket = event.ticket
    if ticket.first_response_at is not None:
        return
    reply = event.kind == TicketEvent.COMMENT and event.public and not event.from_customer
    moved = event.kind == TicketEvent.STATUS_CHANGE and event.status_from == Ticket.OPEN
    if reply or moved:
        Ticket.objects.filter(pk=ticket.pk, first_response_at__isnull=True).update(first_response_at=event.created_at)
        ticket.first_response_at = event.created_at


def _in_batches(queryset, size: int = 2000):
    """
    Die Tickets der Abfrage in Schueben nach Kennung - nie alle offenen auf einmal im Speicher, und jeder
    Schub eine eigene Abfrage, sodass Schreiben dazwischen sicher ist (Ticket 1.0).
    """
    last = None
    while True:
        batch = queryset.order_by("pk")
        if last is not None:
            batch = batch.filter(pk__gt=last)
        rows = list(batch[:size])
        if not rows:
            return
        yield from rows
        last = rows[-1].pk


def check() -> str:
    """Verstrichene Fristen melden - einmal je Frist und Ticket."""
    from core.backend.platform.events import emit

    # Je Unternehmen seine Fristen (Stufe 6) - ohne eigene die gemeinsamen.
    shared = TicketSla.shared()
    own = {str(row.company_id): row for row in TicketSla.objects.exclude(pk=1).exclude(company=None)}
    rules = [shared, *own.values()]
    if not any(rule.enabled and rule.targets for rule in rules):
        return "Fristen aus"
    from django.db.models import Q

    now = timezone.now()
    reported = 0
    priorities = {p for rule in rules if rule.enabled for p in (rule.targets or {})}
    # Ein Ticket, dessen beide Fristen erledigt oder schon gemeldet sind, braucht keine Rechnung mehr.
    finished = Q(resolve_breached_at__isnull=False) & (Q(first_response_at__isnull=False)
                                                       | Q(response_breached_at__isnull=False))
    pending = (Ticket.objects.exclude(status=Ticket.DONE).filter(priority__in=list(priorities)).exclude(finished)
               # Nur, was Rechnung, Meldung und Ereignis brauchen - 100 000 ganze Tickets kosten Sekunden.
               .only("pk", "title", "status", "priority", "display_id", "company_id", "assigned_to_id", "created_at",
                     "first_response_at", "response_breached_at", "resolve_breached_at", "organization_id"))
    for ticket in _in_batches(pending):
        sla = own.get(str(ticket.company_id), shared)
        if not sla.enabled or not sla.targets:
            continue
        for kind, met, field in (("response", ticket.first_response_at, "response_breached_at"),
                                 ("resolve", None, "resolve_breached_at")):
            # Frisch gerechnet - dieselbe Rechnung wie `store_due`, aus denselben Einstellungen.
            deadline = due(ticket, kind, sla.targets, sla.hours)
            if deadline is None or met is not None or getattr(ticket, field) is not None:
                continue
            if deadline > now:
                if now >= deadline - (deadline - ticket.created_at) * SOON:
                    from .notify import due_soon

                    due_soon(ticket, kind, deadline)
                continue
            if Ticket.objects.filter(pk=ticket.pk, **{f"{field}__isnull": True}).update(**{field: now}):
                reported += 1
                emit("tickets.ticket.sla_breached", {
                    "id": str(ticket.pk), "number": ticket.display_id, "title": ticket.title,
                    "status": ticket.status, "priority": ticket.priority, "kind": kind,
                    "due": deadline.isoformat(),
                    "organization_id": str(ticket.organization_id or ""),
                    # Der Name erst hier - gemeldet wird selten, gerechnet wird jedes offene Ticket.
                    "organization_name": ticket.organization.name if ticket.organization_id else "",
                    "company_id": str(ticket.company_id),
                })
    return f"{reported} Fristen verstrichen" if reported else "keine Frist verstrichen"
