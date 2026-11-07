"""
Fragen an den Ereignisspeicher - die Rechenbausteine fuer das Modul KPI.

Jede Abfrage ist eine Beschreibung (`dict`, gespeichert als Auswertung im Modul KPI):

- `timeseries`: Anzahl, Summe, Schnitt … je Stunde/Tag/Woche/Monat, gruppiert nach einem Feld.
- `funnel`: Schritte A → B → C je Vorgang, in Reihenfolge und Zeitfenster - mit Quote je Stufe.
- `duration`: Zeit zwischen Art A und Art B je Vorgang (Liegezeit) - Schnitt, Median, 90 %, Verteilung.
- `frequency`: wie oft je Vorgang - Verteilung und die Spitzenreiter.
- `rows`: die Ereignisse selbst, gefiltert.

**Felder** in Filtern und Gruppierung: `kind`, `source`, `subject_id`, `actor` (eine Person) und
`prop:<name>` fuer jede Eigenschaft. Der **Vorgang** (`case`) ist `subject` (die Kennung des
Bezugs) oder `prop:<name>` - so treffen sich etwa ein Lead (`crm.lead.created`, Bezug) und seine
Anrufe (`crm.activity.created`, `prop:lead_id`) in einem Trichter.

**Unternehmen** (Core 1.3.5, Stufe 6): `run(..., companies=[…])` liest nur Ereignisse dieser
Unternehmen und die ohne Unternehmen (System, gemeinsame Daten) - das Modul KPI gibt die, die das
Konto gerade sieht (`visible_ids`: das gewaehlte, unter „Alle“ alle eigenen). Feld `company` in Filtern
und Gruppierung. Ohne `companies` (Befehle, Tests): alle.

**Personen:** nach `actor` filtern oder gruppieren geht nur mit `people=True` - das Modul KPI gibt
es nur mit dem Recht „KPI nach Personen“ (`docs/roadmap/v1-3/ereignisspeicher.md`).

Gerechnet wird in Python ueber die gefilterten Zeilen, nicht mit Besonderheiten einer Datenbank:
so gleich auf SQLite und PostgreSQL. Mehr als `MAX_ROWS` Zeilen liest keine Abfrage; das Ergebnis
sagt dann `truncated`.
"""

from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta

from django.utils import timezone
from django.utils.dateparse import parse_datetime
from core.backend.i18n import tr

#: Hoechstens so viele Zeilen je Abfrage.
MAX_ROWS = 200_000
INTERVALS = ("hour", "day", "week", "month")
METRICS = ("count", "sum", "avg", "min", "max", "unique")
OPS = ("eq", "neq", "in", "contains", "gt", "lt", "exists")


class QueryError(ValueError):
    """Eine Beschreibung, die nicht geht - der Text darf in die Oberflaeche."""


#: Die Unternehmen, deren Ereignisse eine Abfrage liest - `None`: alle (gesetzt von `run`/`kinds`).
_companies: ContextVar = ContextVar("event_query_companies", default=None)


#: Die Quellen (Module), deren Ereignisse eine Abfrage nicht liest - gesetzt von `run`/`kinds` mit `user`.
_hidden: ContextVar = ContextVar("event_query_hidden_sources", default=())


def hidden_sources(user) -> list[str]:
    """
    Die Module, deren Ereignisse dieses Konto nicht liest: die es nicht sieht (`is_allowed`) - die
    Eigenschaften eines Ereignisses tragen Inhalte des Moduls (etwa den Text eines Kommentars).
    """
    from core.backend.registry import EVENTS
    from core.backend.registry.access import is_allowed

    sources = {event.module for event in EVENTS.values() if event.module and event.module != "core"}
    return sorted(source for source in sources if not is_allowed(user, source.split(".", 1)[0]))


@contextmanager
def _within(companies, user=None):
    token = _companies.set(None if companies is None else [str(pk) for pk in companies])
    hidden = _hidden.set(tuple(hidden_sources(user)) if user is not None else ())
    try:
        yield
    finally:
        _companies.reset(token)
        _hidden.reset(hidden)


def _scoped(qs):
    """Nur Ereignisse der gesehenen Unternehmen und die ohne Unternehmen - und nur aus Modulen, die das Konto sieht."""
    from django.db.models import Q

    hidden = _hidden.get()
    if hidden:
        qs = qs.exclude(source__in=list(hidden))
    companies = _companies.get()
    if companies is None:
        return qs
    return qs.filter(Q(company_id__in=companies) | Q(company__isnull=True))


# --- Grundlagen ------------------------------------------------------------------


def _period(spec: dict) -> tuple[datetime, datetime]:
    now = timezone.now()
    end = _when(spec.get("end")) or now
    start = _when(spec.get("start"))
    if start is None:
        days = spec.get("days", 30)
        try:
            days = max(1, min(int(days), 3650))
        except (TypeError, ValueError) as exc:
            raise QueryError(tr("`days` ist eine Zahl.")) from exc
        start = end - timedelta(days=days)
    if start >= end:
        raise QueryError(tr("Der Anfang liegt nach dem Ende."))
    return start, end


def _when(value) -> datetime | None:
    if not value:
        return None
    parsed = parse_datetime(str(value))
    if parsed is None:
        raise QueryError(tr("Kein Zeitpunkt: {value}", value=repr(value)))
    return parsed if timezone.is_aware(parsed) else timezone.make_aware(parsed)


def _field(row: dict, key: str):
    if key == "kind":
        return row["kind"]
    if key == "source":
        return row["source"]
    if key == "subject_id":
        return row["subject_id"]
    if key == "actor":
        return row["actor_id"]
    if key == "company":
        return str(row["company_id"]) if row.get("company_id") else None
    if key.startswith("prop:"):
        return (row["properties"] or {}).get(key[5:])
    raise QueryError(tr("Unbekanntes Feld {key} - erlaubt sind kind, source, subject_id, actor, company, prop:<name>.", key=repr(key)))


def _check_people(keys, people: bool) -> None:
    if not people and "actor" in keys:
        raise QueryError(tr("Nach Personen auswerten darf nur, wer das Recht „KPI nach Personen“ hat."))


def _number(value) -> float | None:
    if isinstance(value, bool):
        return float(value)
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _matches(row: dict, filters: list) -> bool:
    for flt in filters:
        value = _field(row, flt["key"])
        op, want = flt.get("op", "eq"), flt.get("value")
        if op == "exists":
            ok = value not in (None, "")
        elif op == "eq":
            ok = str(value) == str(want) if value is not None else want in (None, "")
        elif op == "neq":
            ok = str(value) != str(want)
        elif op == "in":
            ok = str(value) in {str(v) for v in (want or [])}
        elif op == "contains":
            ok = str(want or "").lower() in str(value or "").lower()
        elif op in ("gt", "lt"):
            a, b = _number(value), _number(want)
            ok = a is not None and b is not None and (a > b if op == "gt" else a < b)
        else:
            raise QueryError(tr("Unbekannter Vergleich {op}.", op=repr(op)))
        if not ok:
            return False
    return True


def _clean_filters(filters, people: bool) -> list:
    if not isinstance(filters, list):
        raise QueryError(tr("`filters` ist eine Liste."))
    out = []
    for flt in filters:
        if not isinstance(flt, dict) or not flt.get("key"):
            raise QueryError(tr("Ein Filter braucht `key`."))
        if flt.get("op", "eq") not in OPS:
            raise QueryError(tr("Unbekannter Vergleich {value}.", value=repr(flt.get('op'))))
        out.append(flt)
    _check_people([f["key"] for f in out], people)
    return out


def _rows(kinds, start, end, filters) -> tuple[list[dict], bool]:
    from .models import EventRecord

    if not kinds:
        raise QueryError(tr("Mindestens eine Art wählen."))
    qs = (_scoped(EventRecord.objects.filter(kind__in=list(kinds), at__gte=start, at__lt=end))
          .order_by("at").values("id", "at", "kind", "source", "subject_type", "subject_id", "actor_id",
                                 "company_id", "properties"))
    rows = list(qs[: MAX_ROWS + 1])
    truncated = len(rows) > MAX_ROWS
    rows = rows[:MAX_ROWS]
    return [r for r in rows if _matches(r, filters)], truncated


def _bucket(at: datetime, interval: str) -> str:
    local = timezone.localtime(at)
    if interval == "hour":
        return local.strftime("%Y-%m-%dT%H:00")
    if interval == "day":
        return local.strftime("%Y-%m-%d")
    if interval == "week":
        monday = local - timedelta(days=local.weekday())
        return monday.strftime("%Y-%m-%d")
    return local.strftime("%Y-%m")


def _all_buckets(start: datetime, end: datetime, interval: str) -> list[str]:
    out, step = [], {"hour": timedelta(hours=1), "day": timedelta(days=1), "week": timedelta(days=7),
                     "month": timedelta(days=28)}[interval]
    cursor = start
    while cursor < end and len(out) < 2000:
        bucket = _bucket(cursor, interval)
        if not out or out[-1] != bucket:
            out.append(bucket)
        cursor += step
    last = _bucket(end - timedelta(seconds=1), interval)
    if not out or out[-1] != last:
        out.append(last)
    return out


def _case(row: dict, case: str):
    if case == "subject":
        return row["subject_id"] or None
    value = _field(row, case)
    return None if value in (None, "") else str(value)


# --- Bausteine -------------------------------------------------------------------


def timeseries(spec: dict, *, people: bool = False) -> dict:
    start, end = _period(spec)
    interval = spec.get("interval", "day")
    if interval not in INTERVALS:
        raise QueryError(tr("Unbekannte Spanne {interval}.", interval=repr(interval)))
    metric = spec.get("metric", "count")
    if metric not in METRICS:
        raise QueryError(tr("Unbekannte Kennzahl {metric}.", metric=repr(metric)))
    field = spec.get("field", "")
    if metric not in ("count",) and not field:
        raise QueryError(tr("Für Summe, Schnitt, Minimum, Maximum und Anzahl verschiedener braucht es ein Feld."))
    group_by = spec.get("group_by") or ""
    filters = _clean_filters(spec.get("filters", []), people)
    _check_people([group_by, field], people)
    rows, truncated = _rows(spec.get("kinds") or [], start, end, filters)

    cells: dict[tuple, list] = defaultdict(list)
    for row in rows:
        group = str(_field(row, group_by)) if group_by else ""
        cells[(group, _bucket(row["at"], interval))].append(_field(row, field) if field else 1)

    def reduce(values: list):
        if metric == "count":
            return len(values)
        if metric == "unique":
            return len({str(v) for v in values if v not in (None, "")})
        numbers = [n for n in (_number(v) for v in values) if n is not None]
        if not numbers:
            return None
        return {"sum": sum, "avg": statistics.fmean, "min": min, "max": max}[metric](numbers)

    buckets = _all_buckets(start, end, interval)
    groups = sorted({g for g, _ in cells}, key=lambda g: -sum(len(v) for (gg, _), v in cells.items() if gg == g))
    series = [
        {"group": g, "values": [reduce(cells[(g, b)]) if (g, b) in cells else (0 if metric in ("count", "sum", "unique") else None)
                                for b in buckets]}
        for g in groups[:12]
    ]
    return {"buckets": buckets, "series": series, "rows": len(rows), "truncated": truncated}


def funnel(spec: dict, *, people: bool = False) -> dict:
    start, end = _period(spec)
    steps = spec.get("steps") or []
    if not isinstance(steps, list) or len(steps) < 2:
        raise QueryError(tr("Ein Trichter braucht mindestens zwei Schritte."))
    window = timedelta(days=max(1, min(int(spec.get("window_days") or 30), 3650)))
    truncated = False
    # Je Schritt: Vorgang -> fruehester Zeitpunkt (nach dem Vorgaenger, im Zeitfenster).
    reached: dict = {}
    counts = []
    for index, step in enumerate(steps):
        filters = _clean_filters(step.get("filters", []), people)
        rows, cut = _rows([step.get("kind")], start, end, filters)
        truncated = truncated or cut
        case = step.get("case") or "subject"
        _check_people([case], people)
        times: dict = {}
        for row in rows:
            key = _case(row, case)
            if key is None:
                continue
            if index == 0:
                times.setdefault(key, row["at"])
            elif key in reached and reached[key] <= row["at"] <= reached[key] + window:
                times.setdefault(key, row["at"])
        reached = times
        counts.append(len(times))
    out = []
    for index, (step, count) in enumerate(zip(steps, counts)):
        out.append({
            "label": step.get("label") or step.get("kind"),
            "count": count,
            "of_first": round(count / counts[0], 4) if counts[0] else 0,
            "of_previous": round(count / counts[index - 1], 4) if index and counts[index - 1] else (1 if index == 0 else 0),
        })
    return {"steps": out, "truncated": truncated}


def duration(spec: dict, *, people: bool = False) -> dict:
    start, end = _period(spec)
    first, second = spec.get("from") or {}, spec.get("to") or {}
    if not first.get("kind") or not second.get("kind"):
        raise QueryError(tr("Liegezeit braucht eine Art „von“ und eine Art „bis“."))
    _check_people([first.get("case") or "", second.get("case") or ""], people)
    begin_rows, cut1 = _rows([first["kind"]], start, end, _clean_filters(first.get("filters", []), people))
    stop_rows, cut2 = _rows([second["kind"]], start, end, _clean_filters(second.get("filters", []), people))
    began: dict = {}
    for row in begin_rows:
        key = _case(row, first.get("case") or "subject")
        if key is not None:
            began.setdefault(key, row["at"])
    seconds: dict = {}
    for row in stop_rows:
        key = _case(row, second.get("case") or "subject")
        if key in began and key not in seconds and row["at"] >= began[key]:
            seconds[key] = (row["at"] - began[key]).total_seconds()
    values = sorted(seconds.values())
    open_cases = len(began) - len(seconds)
    if not values:
        return {"count": 0, "open": open_cases, "avg_s": None, "median_s": None, "p90_s": None, "max_s": None,
                "histogram": [], "longest": [], "truncated": cut1 or cut2}
    p90 = values[min(len(values) - 1, int(round(0.9 * (len(values) - 1))))]
    return {
        "count": len(values),
        "open": open_cases,
        "avg_s": statistics.fmean(values),
        "median_s": statistics.median(values),
        "p90_s": p90,
        "max_s": values[-1],
        "histogram": _histogram(values),
        "longest": [{"case": k, "seconds": s} for k, s in sorted(seconds.items(), key=lambda kv: -kv[1])[:10]],
        "truncated": cut1 or cut2,
    }


def _histogram(values: list[float]) -> list[dict]:
    """Verteilung in lesbaren Stufen: Minuten, Stunden, Tage, Wochen."""
    limits = [60, 300, 900, 3600, 4 * 3600, 86400, 3 * 86400, 7 * 86400, 30 * 86400]
    counts = Counter()
    for value in values:
        upto = next((limit for limit in limits if value <= limit), None)
        counts[upto] += 1
    return [{"upto_s": limit, "count": counts.get(limit, 0)} for limit in [*limits, None] if counts.get(limit)]


def frequency(spec: dict, *, people: bool = False) -> dict:
    start, end = _period(spec)
    case = spec.get("case") or "subject"
    _check_people([case], people)
    rows, truncated = _rows(spec.get("kinds") or [], start, end, _clean_filters(spec.get("filters", []), people))
    per_case = Counter(key for key in (_case(row, case) for row in rows) if key is not None)
    distribution = Counter(per_case.values())
    return {
        "cases": len(per_case),
        "total": sum(per_case.values()),
        "distribution": [{"times": times, "cases": n} for times, n in sorted(distribution.items())],
        "top": [{"case": k, "count": n} for k, n in per_case.most_common(10)],
        "truncated": truncated,
    }


def rows(spec: dict, *, people: bool = False) -> dict:
    start, end = _period(spec)
    found, truncated = _rows(spec.get("kinds") or [], start, end, _clean_filters(spec.get("filters", []), people))
    limit = max(1, min(int(spec.get("limit") or 100), 500))
    newest = list(reversed(found))[:limit]
    return {
        "rows": [
            {"at": r["at"].isoformat(), "kind": r["kind"], "source": r["source"], "subject_type": r["subject_type"],
             "subject_id": r["subject_id"], "actor_id": r["actor_id"] if people else None,
             "company_id": str(r["company_id"]) if r["company_id"] else None, "properties": r["properties"]}
            for r in newest
        ],
        "total": len(found),
        "truncated": truncated,
    }


QUERIES = {"timeseries": timeseries, "funnel": funnel, "duration": duration, "frequency": frequency, "rows": rows}


def run(spec: dict, *, people: bool = False, companies=None, user=None) -> dict:
    """
    Eine Auswertung rechnen - `spec["type"]` waehlt den Baustein. `companies`: nur Ereignisse dieser
    Unternehmen (und die ohne); `None` alle. `user`: nur Ereignisse der Module, die dieses Konto sieht.
    """
    if not isinstance(spec, dict):
        raise QueryError(tr("Die Beschreibung ist ein Objekt."))
    query = QUERIES.get(spec.get("type", ""))
    if query is None:
        raise QueryError(tr("Unbekannte Auswertung {value} - erlaubt: {queries}.", value=repr(spec.get('type')), queries=', '.join(QUERIES)))
    with _within(companies, user):
        return query(spec, people=people)


def kinds(days: int = 365, *, companies=None, user=None) -> list[dict]:
    """
    Welche Arten es im Speicher gibt, mit Anzahl, letztem Zeitpunkt und den Feldern ihrer Eigenschaften
    - mit `companies` nur aus Ereignissen dieser Unternehmen (und denen ohne), mit `user` nur aus
    Modulen, die das Konto sieht.
    """
    with _within(companies, user):
        return _kinds(days)


def _kinds(days: int) -> list[dict]:
    from django.db.models import Count, Max

    from .models import EventRecord

    since = timezone.now() - timedelta(days=days)
    out = []
    for row in (_scoped(EventRecord.objects.filter(at__gte=since)).values("kind", "source")
                .annotate(count=Count("id"), last=Max("at")).order_by("source", "kind")):
        fields: set[str] = set()
        for props in _scoped(EventRecord.objects.filter(kind=row["kind"])).order_by("-at").values_list("properties", flat=True)[:50]:
            if isinstance(props, dict):
                fields.update(props)
        out.append({"kind": row["kind"], "source": row["source"], "count": row["count"],
                    "last_at": row["last"].isoformat(), "fields": sorted(fields)})
    return out
