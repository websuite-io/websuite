"""
`/api/dashboard/zahlen` - echte Werte fuer Kennzahl, Verlauf und Aktivitaet (Dashboard 1.0).

Die Quelle ist der Ereignisspeicher des Core: was in den Modulen geschieht (`events.emit`), steht dort
als Zeile. Das Dashboard kennt dabei kein Modul - es zaehlt die Ereignisse, die angemeldet sind
(`register_event`), und zeigt ihren Namen (`label`, ein Schluessel fuer `t()`).

Wer was sieht:

- **Arten** (`/kinds`): nur Ereignisse der Module, die dieses Konto erreicht (`module_usable`: an und
  fuer seine Gruppen frei); Ereignisse des Core (Ausfaelle von Aufgaben) nur Administratoren.
- **Zahlen** (`/series`): nur fuer eine solche Art, nur ueber die Unternehmen, die das Konto gerade
  sieht (`companies.visible_ids`, wie im Modul KPI) und die ohne Unternehmen. Gezaehlt wird, nie
  nach Personen.
- **Aktivitaet** (`/activity`): nur was dieses Konto selbst getan hat (`actor`) - nach anderen
  Personen auswerten gehoert ins Modul KPI und braucht dort ein eigenes Recht.

Fragt ein Konto eine Art, die es nicht sehen darf, heisst die Antwort wie bei einer, die es nicht
gibt (404) - so verraet sie nichts.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from django.db.models import Q
from django.utils import timezone
from ninja import Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.database import companies
from core.backend.i18n import tr
from core.backend.platform import event_query
from core.backend.platform.events import available_events
from core.backend.platform.module_gate import module_usable

router = Router(auth=django_auth)

#: Zeitraeume, die die Widgets anbieten (Tage) - mehr rechnet der Server nicht.
DAYS = (7, 14, 30, 90)
#: Hoechstens so viele Eintraege in der Aktivitaet, und nur aus so vielen Tagen.
ACTIVITY_LIMIT = 50
ACTIVITY_DAYS = 30


def usable_events(user) -> dict:
    """Die Ereignisse, die dieses Konto zaehlen darf - Name → Ereignis, in der Reihenfolge der Anmeldung."""
    out = {}
    for event in available_events():
        if event.module == "core":
            if not user.is_staff:
                continue
        elif not module_usable(user, event.module):
            continue
        out[event.name] = event
    return out


def _event_or_404(request, kind: str):
    event = usable_events(request.user).get(kind)
    if event is None:
        raise HttpError(404, tr("Diese Zahl gibt es hier nicht."))
    return event


def _days(value) -> int:
    try:
        days = int(value)
    except (TypeError, ValueError):
        days = 0
    if days not in DAYS:
        raise HttpError(400, tr("Unbekannter Zeitraum."))
    return days


def _local_midnight(day) -> datetime:
    return timezone.make_aware(datetime(day.year, day.month, day.day))


def period(days: int, now: datetime | None = None) -> tuple[list, datetime, datetime]:
    """
    Die Tage des Zeitraums (heute zuletzt) und die Grenzen beider Zeitraeume: `start` bis `end` ist
    der Zeitraum davor plus der jetzige - zusammen `2 * days` Tage, je ab Mitternacht (Ortszeit).
    """
    today = timezone.localdate(now or timezone.now())
    dates = [today - timedelta(days=days - 1 - i) for i in range(days)]
    start = _local_midnight(dates[0] - timedelta(days=days))
    end = _local_midnight(today + timedelta(days=1))
    return dates, start, end


@router.get("/kinds")
def kinds(request):
    """Was sich zaehlen laesst - fuer die Auswahl in Kennzahl und Verlauf."""
    return {"kinds": [{"name": e.name, "label": e.label, "module": e.module}
                      for e in usable_events(request.user).values()]}


@router.get("/series")
def series(request, kind: str = "", days: int = 7):
    """
    Wie oft `kind` je Tag geschah - im Zeitraum (`days` Tage bis heute) und im Zeitraum davor, Tag
    fuer Tag daneben (fuer den Vergleich), mit den Summen.
    """
    event = _event_or_404(request, kind)
    days = _days(days)
    dates, start, end = period(days)
    try:
        result = event_query.run(
            {"type": "timeseries", "kinds": [event.name], "interval": "day",
             "start": start.isoformat(), "end": end.isoformat()},
            companies=companies.visible_ids(request.user))
    except event_query.QueryError as error:  # pragma: no cover - die Beschreibung baut der Server selbst
        raise HttpError(400, str(error)) from error
    counts = dict(zip(result["buckets"], result["series"][0]["values"])) if result["series"] else {}

    def count(day) -> int:
        return int(counts.get(day.strftime("%Y-%m-%d")) or 0)

    current = [count(day) for day in dates]
    previous = [count(day - timedelta(days=days)) for day in dates]
    return {
        "kind": event.name, "label": event.label, "days": days,
        "dates": [day.isoformat() for day in dates],
        "values": current, "previous": previous,
        "total": sum(current), "previous_total": sum(previous),
        "truncated": bool(result.get("truncated")),
    }


def _title(properties) -> str:
    """Wovon das Ereignis handelt - ein Titel oder Name aus dem Inhalt, wenn es einen gibt."""
    if not isinstance(properties, dict):
        return ""
    for key in ("title", "name", "subject", "label"):
        value = properties.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()[:120]
    return ""


@router.get("/activity")
def activity(request, limit: int = 20):
    """Was dieses Konto zuletzt getan hat - die neuesten Ereignisse mit ihm als Handelndem."""
    from core.backend.platform.models import EventRecord

    events = usable_events(request.user)
    limit = max(1, min(int(limit or 20), ACTIVITY_LIMIT))
    since = timezone.now() - timedelta(days=ACTIVITY_DAYS)
    visible = companies.visible_ids(request.user)
    rows = (EventRecord.objects
            .filter(actor=request.user, kind__in=list(events), at__gte=since)
            .filter(Q(company_id__in=visible) | Q(company__isnull=True))
            .order_by("-at", "id")  # im selben Augenblick zuerst, was zuerst gemeldet wurde
            .values("at", "kind", "subject_id", "properties")[: limit * 2])
    items, seen = [], set()
    for row in rows:
        # Ein Vorgang meldet manchmal zwei Arten im selben Augenblick (ein Alias wie `crm.lead.created`
        # neben `crm.organization.created`) - in der Aktivitaet steht er einmal.
        key = (row["subject_id"], row["at"].replace(microsecond=0)) if row["subject_id"] else None
        if key in seen:
            continue
        if key:
            seen.add(key)
        items.append({"at": row["at"].isoformat(), "kind": row["kind"], "label": events[row["kind"]].label,
                      "module": events[row["kind"]].module, "title": _title(row["properties"])})
        if len(items) >= limit:
            break
    return {"items": items}


def _first_kind(ctx) -> str:
    """Fuer den Leistungstest: die erste Art, die es gibt - ohne Ereignisse kein Messpunkt."""
    from core.backend.platform.models import EventRecord

    known = {e.name for e in available_events()}
    for kind in EventRecord.objects.values_list("kind", flat=True).distinct()[:200]:
        if kind in known:
            return f"/api/dashboard/zahlen/series?kind={kind}&days=90"
    return ""


CHECKS = [
    {"name": "dashboard.zahlen.series", "label": "Dashboard: Verlauf über 90 Tage",
     "path": _first_kind, "max_ms": 800, "max_queries": 15},
    {"name": "dashboard.zahlen.activity", "label": "Dashboard: Aktivität",
     "path": "/api/dashboard/zahlen/activity?limit=50", "max_ms": 500, "max_queries": 15},
]
