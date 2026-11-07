"""
Je Kampagne (oder Quelle): Besucher aus Umami, Leads (Organisationen), Termine und Kunden aus dem CRM.

- **Besucher** bringt eine Erweiterung (`visitors.source()`, heute `kampagnen.umami`: live aus
  Umami), gruppiert nach `utm_campaign` bzw. `utm_source`. Ohne sie gibt es keine Besucher-Spalten.
- **Leads** zaehlen je **Organisation** nach ihrem **ersten Kontakt**: eine Organisation gehoert
  der Kampagne ihrer ersten Einsendung und zaehlt in dem Zeitraum, in dem diese einging. Schreibt
  spaeter jemand anderes aus ihr, oder ueber eine andere Kampagne, aendert das nichts - zwei
  Personen derselben Firma sind ein Lead, ein Kunde (seit CRM 0.7).
- **Termine** und **Kunden** sagt das CRM (`organization_outcomes`): was aus diesen Organisationen
  bis heute wurde - „Kunde“ ist ihr Status.
"""

from __future__ import annotations

from datetime import timedelta
from typing import NamedTuple

from django.utils import timezone

from modules.crm.public import organization_outcomes

from . import visitors as visitor_sources
from .models import Attribution

GROUPINGS = {"campaign": "utm_campaign", "source": "utm_source"}


def period(days: int):
    days = max(1, min(int(days or 30), 366))
    end = timezone.now()
    start = timezone.localtime(end).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)
    return start, end


class Touch(NamedTuple):
    """Die erste Einsendung einer Organisation - nur, was die Übersicht braucht."""

    organization_id: object
    company_id: object
    created_at: object
    utm_campaign: str
    utm_source: str


def first_touches(start, end, companies=None) -> list[Touch]:
    """
    Die erste Einsendung jeder Organisation - nur die, die im Zeitraum eingingen. `companies` (Core
    1.3.5): nur Einsendungen dieser Unternehmen - je Unternehmen zaehlt die erste dort.

    Als Tupel statt als Objekte (Leistungstest 30.10.2026): bei 50 000 Einsendungen kostete das Anlegen der
    Objekte rund 600 ms, die Tupel rund 250 ms. Was nach dem Zeitraum einging, wird gar nicht erst gelesen.
    """
    first: dict = {}
    # Ohne Organisationen im Papierkorb (Core 1.3.8) - sie zaehlen erst wieder, wenn sie zurueckkommen.
    rows = Attribution.objects.filter(organization__deleted_at__isnull=True, created_at__lte=end).order_by("created_at")
    if companies is not None:
        rows = rows.filter(company_id__in=list(companies))
    for row in rows.values_list("organization_id", "company_id", "created_at", "utm_campaign", "utm_source"):
        first.setdefault((row[0], row[1]), row)
    return [Touch(*row) for row in first.values() if start <= row[2]]


def rate(part: int, whole: int) -> float | None:
    return round(part / whole * 100, 1) if whole else None


def build(days: int = 30, by: str = "campaign", companies=None) -> dict:
    """`companies`: die Unternehmen, die das Konto gerade sieht (Core 1.3.5) - ohne alle."""
    field = GROUPINGS.get(by, "utm_campaign")
    start, end = period(days)
    touches = first_touches(start, end, companies)
    # Was aus der Organisation wurde - im Unternehmen der Einsendung (CRM 0.8: Stand je Unternehmen).
    # Die Kennungen gehen als Unterabfrage ans CRM, nicht als Liste (Leistungstest 30.10.2026: 50 000
    # Kennungen als Parameter kosteten rund 850 ms): alle Organisationen mit einer Einsendung im
    # Zeitraum bei diesem Unternehmen - mehr als die ersten Kontakte, gezaehlt wird nur, was in
    # `touches` steht.
    outcomes: dict = {}
    for company in {t.company_id for t in touches}:
        ids = Attribution.objects.filter(company_id=company, created_at__gte=start, created_at__lte=end)
        outcomes.update({(key, company): value for key, value
                         in organization_outcomes(ids.values("organization_id"), company).items()})
    source = visitor_sources.source()
    has_umami = source is not None
    visitors = (source.by_campaign if field == "utm_campaign" else source.by_source)(start, end) if source else {}

    rows: dict[str, dict] = {}

    def row(key: str) -> dict:
        return rows.setdefault(key, {"key": key, "visitors": 0, "leads": 0, "appointments": 0, "customers": 0})

    for key, count in visitors.items():
        row(key)["visitors"] += count
    for touch in touches:
        entry = row(getattr(touch, field) or "")
        outcome = outcomes.get((str(touch.organization_id), touch.company_id))
        if outcome is None:  # inzwischen geloescht
            continue
        entry["leads"] += 1
        entry["appointments"] += outcome["appointment"]
        entry["customers"] += outcome["customer"]

    def finish(entry: dict) -> dict:
        return {**entry, "visitor_to_lead": rate(entry["leads"], entry["visitors"]),
                "lead_to_customer": rate(entry["customers"], entry["leads"])}

    result = sorted((finish(e) for e in rows.values()), key=lambda e: (-e["leads"], -e["visitors"], e["key"]))
    totals = {key: sum(e[key] for e in result) for key in ("visitors", "leads", "appointments", "customers")}
    return {"rows": result, "totals": finish({"key": "", **totals}), "umami": has_umami, "by": by,
            "start": start.isoformat(), "end": end.isoformat()}
