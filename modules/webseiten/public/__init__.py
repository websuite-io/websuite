"""
Die oeffentliche Schnittstelle der Webseiten fuer Python - fuer die Kampagnen.

Wer hier importiert, braucht `webseiten` in `depends_on` seiner `module.json`. Herausgegeben
werden Werte, keine Modelle.
"""

from datetime import date, datetime, timedelta

from modules.webseiten.backend import umami
from modules.webseiten.backend.models import Website, WebsiteDay

__all__ = ["daily_visitors", "umami_sites", "visitor_journey", "visitors_by_campaign", "visitors_by_source"]


def umami_sites() -> list[dict]:
    """Die Seiten, die mit Umami verbunden sind."""
    return [
        {"id": str(w.id), "name": w.name, "url": w.url, "umami_website_id": w.umami_website_id}
        for w in Website.objects.exclude(umami_connection_id="").exclude(umami_website_id="")
    ]


def daily_visitors(start: date, end: date) -> dict[str, int]:
    """Besucher aller Seiten je Tag (`YYYY-MM-DD`), aus dem gespeicherten Verlauf (bis 90 Tage)."""
    out: dict[str, int] = {}
    for row in WebsiteDay.objects.filter(day__gte=start, day__lte=end).values("day", "visitors"):
        key = row["day"].isoformat()
        out[key] = out.get(key, 0) + row["visitors"]
    return out


def visitors_by_campaign(start: datetime, end: datetime) -> dict[str, int]:
    """
    Besucher je `utm_campaign` ueber alle Seiten - live aus Umami. Eine Seite, deren Umami
    nicht antwortet, fehlt in der Summe (statt dass alles scheitert).
    """
    return _visitors_by("utmCampaign", start, end)


def visitors_by_source(start: datetime, end: datetime) -> dict[str, int]:
    """Besucher je `utm_source` ueber alle Seiten - wie `visitors_by_campaign`."""
    return _visitors_by("utmSource", start, end)


def _visitors_by(kind: str, start: datetime, end: datetime) -> dict[str, int]:
    totals: dict[str, int] = {}
    for website in Website.objects.exclude(umami_connection_id="").exclude(umami_website_id=""):
        client = umami.client_for(website)
        if client is None:
            continue
        try:
            rows = client.metrics(website.umami_website_id, kind, start, end, limit=100)
        except umami.UmamiError:
            continue
        for row in rows:
            if row["x"]:
                totals[row["x"]] = totals.get(row["x"], 0) + row["y"]
    return totals


def visitor_journey(visitor_id: str, start: datetime, end: datetime) -> dict:
    """
    Alles, was eine Besucher-Kennung (`umami.identify`) auf den Seiten getan hat - ueber alle
    mit Umami verbundenen Seiten, aelteste zuerst: `{"events": [{"at", "site", "path", "query",
    "referrer", "kind", "name", "visit"}], "errors": [..]}`. Eine Seite, deren Umami nicht
    antwortet, steht in `errors` statt alles scheitern zu lassen.
    """
    events, errors, seen = [], [], set()
    if not visitor_id:
        return {"events": [], "errors": []}
    for website in Website.objects.exclude(umami_connection_id="").exclude(umami_website_id=""):
        client = umami.client_for(website)
        if client is None:
            continue
        try:
            found = umami.sessions(client, website.umami_website_id, visitor_id, start, end)
            if not found:
                continue
            # Eine Sitzung genuegt: Umami haengt die anderen derselben Kennung selbst an.
            rows = umami.activity(client, website.umami_website_id, found[0], visitor_id, start, end + timedelta(days=1))
        except umami.UmamiError as error:
            errors.append(f"{website.name}: {error}")
            continue
        for row in rows:
            key = (website.pk, row["id"] or row["at"] + row["path"])
            if key in seen:
                continue
            seen.add(key)
            events.append({**row, "site": website.name})
    events.sort(key=lambda e: e["at"])
    return {"events": events, "errors": errors}
