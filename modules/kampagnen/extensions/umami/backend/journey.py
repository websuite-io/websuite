"""
Der Weg ueber die eigenen Seiten: jeder Besuch, ueber die Besucher-Kennung.

Die Kennung vergibt das Plugin „WebSuite für WordPress“, meldet sie an Umami (`identify`) und
haengt sie ans Formular (`besucher`). Hier wird sie in den Einsendungen gesucht und in Umami
nachgeschlagen (`modules/webseiten/public/visitor_journey`) - keine E-Mail geht an Umami.

Seit CRM 0.7 je **Organisation** (`for_organization`): die Besucher-Kennungen aller ihrer
Einsendungen, gleich welche Person schrieb. Abgeholt beim Oeffnen der Organisation und eine Stunde
lang zwischengespeichert (`LeadJourney`, eine Zeile je Organisation).
"""

from __future__ import annotations

from datetime import timedelta
from urllib.parse import parse_qs

from django.utils import timezone

from modules.webseiten.public import umami_sites, visitor_journey

from modules.kampagnen.public import organization_attributions

from .models import LeadJourney

CACHE = timedelta(hours=1)
LOOKBACK = timedelta(days=90)


def _utm(query: str) -> dict[str, str]:
    params = parse_qs(query.lstrip("?"))
    return {key: params[key][0] for key in ("utm_source", "utm_campaign") if params.get(key)}


def summarize(events: list[dict]) -> dict:
    """Erster und letzter Kontakt, Besuche, Aufrufe, Ereignisse, Quellen und Kampagnen."""
    sources, campaigns = [], []
    for event in events:
        utm = _utm(event.get("query", ""))
        for value, bucket in ((event.get("referrer"), sources), (utm.get("utm_source"), sources),
                              (utm.get("utm_campaign"), campaigns)):
            if value and value not in bucket:
                bucket.append(value)
    return {
        "first_at": events[0]["at"] if events else None,
        "last_at": events[-1]["at"] if events else None,
        "visits": len({e["visit"] for e in events if e.get("visit")}),
        "pageviews": sum(1 for e in events if e["kind"] == "pageview"),
        "events": sum(1 for e in events if e["kind"] == "event"),
        "sources": sources,
        "campaigns": campaigns,
    }


def _empty(base: dict) -> dict:
    return {**base, "events": [], "errors": [], "summary": summarize([]), "fetched_at": None}


def for_organization(organization_id: str, *, refresh: bool = False) -> dict:
    """Der Weg einer Organisation - die Besuche aller Besucher-Kennungen ihrer Einsendungen."""
    attributions = organization_attributions(organization_id)
    visitor_ids = sorted({a["visitor_id"] for a in attributions if a["visitor_id"]})
    requests = [{"at": a["created_at"].isoformat(), "form": a["form_name"], "campaign": a["utm_campaign"]}
                for a in attributions]
    base = {"requests": requests, "has_visitor": bool(visitor_ids), "umami": bool(umami_sites())}
    if not visitor_ids or not base["umami"]:
        return _empty(base)

    cached = LeadJourney.objects.filter(organization_id=organization_id).first()
    now = timezone.now()
    if refresh or cached is None or cached.visitor_ids != visitor_ids or now - cached.fetched_at > CACHE:
        start = attributions[0]["created_at"] - LOOKBACK
        events, errors = {}, []
        for visitor in visitor_ids:
            found = visitor_journey(visitor, start, now)
            for event in found["events"]:
                events.setdefault(_event_key(event), event)
            errors += [error for error in found["errors"] if error not in errors]
        cached, _ = LeadJourney.objects.update_or_create(
            organization_id=organization_id,
            defaults={"visitor_ids": visitor_ids, "events": sorted(events.values(), key=lambda e: e["at"]),
                      "errors": errors, "fetched_at": now},
        )
    return {**base, "events": cached.events, "errors": cached.errors, "summary": summarize(cached.events),
            "fetched_at": cached.fetched_at.isoformat()}


def _event_key(event: dict) -> tuple:
    return tuple(event.get(name) for name in ("at", "site", "path", "kind", "name", "visit"))
