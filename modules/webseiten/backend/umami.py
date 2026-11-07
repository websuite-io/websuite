"""
Der Draht zu Umami (selbst gehostet; geprueft gegen den Code von Umami 3.4).

Angemeldet wird mit einem API-Schluessel (`umami_…`, in Umami unter Einstellungen → API-Schluessel)
als `Authorization: Bearer`. Aeltere Fassungen ohne Schluessel: Benutzer und Passwort, dann holt
`POST /api/auth/login` ein Token.

Was gebraucht wird:

- `GET /api/websites` → `{"data": [{"id", "name", "domain"}], "count"}`
- `GET /api/websites/{id}/stats?startAt&endAt` → `{"pageviews", "visitors", "visits", "bounces",
  "totaltime", "comparison": {…}}` - in Umami 2 je Kennzahl `{"value", "prev"}`
- `GET /api/websites/{id}/pageviews?startAt&endAt&unit=day&timezone` → `{"pageviews": [{x, y}],
  "sessions": [{x, y}]}`
- `GET /api/websites/{id}/metrics?startAt&endAt&type=…&limit` → `[{x, y}]`
- `GET /api/websites/{id}/sessions?startAt&endAt&distinctId=…` → `{"data": [{"id", "firstAt", …}]}`
- `GET /api/websites/{id}/sessions/{sid}/activity?startAt&endAt&distinctId=…` → `[{"createdAt",
  "urlPath", "urlQuery", "referrerDomain", "eventId", "eventType" (1 Aufruf, 2 Ereignis),
  "eventName", "visitId"}]` - ueber alle Sitzungen derselben Kennung (`identify`)

Zeiten sind Millisekunden seit 1970.
"""

from __future__ import annotations

from datetime import datetime
from urllib.parse import urlsplit

from django.conf import settings

from core.backend.outbound import OutboundError, request
from core.backend.platform import connections
from core.backend.i18n import tr

#: Die Gruppen der Detailseite: Schluessel → Typ in Umami.
METRIC_TYPES = {
    "pages": "path",
    "entry": "entry",
    "exit": "exit",
    "titles": "title",
    "referrers": "referrer",
    "channels": "channel",
    "utm_source": "utmSource",
    "utm_medium": "utmMedium",
    "utm_campaign": "utmCampaign",
    "countries": "country",
    "regions": "region",
    "devices": "device",
    "browsers": "browser",
    "os": "os",
    "screens": "screen",
    "languages": "language",
    "events": "event",
}


class UmamiError(Exception):
    """Eine Meldung, die man einem Menschen zeigen kann."""


def ms(moment: datetime) -> int:
    return int(moment.timestamp() * 1000)


class Client:
    def __init__(self, url: str, secret: str, username: str = ""):
        self.base = url.strip().rstrip("/")
        self.secret = secret or ""
        self.username = username or ""
        self._token = ""

    @classmethod
    def for_connection(cls, connection) -> "Client":
        return cls(connection.url, connection.secret, str((connection.options or {}).get("username") or ""))

    def token(self) -> str:
        if self.secret.startswith("umami_") or not self.username:
            if not self.secret:
                raise UmamiError(tr("Kein API-Schlüssel in der Verbindung."))
            return self.secret
        if not self._token:
            try:
                response = request("POST", f"{self.base}/api/auth/login", purpose="webseiten.umami",
                                   json={"username": self.username, "password": self.secret}, raise_for_status=False)
            except OutboundError as error:
                raise UmamiError(tr("Umami nicht erreichbar: {error}", error=error)) from error
            if response.status_code >= 400:
                raise UmamiError(tr("Anmeldung bei Umami gescheitert – Benutzer oder Passwort falsch."))
            self._token = (response.json() or {}).get("token") or ""
        return self._token

    def get(self, path: str, **params):
        try:
            response = request("GET", f"{self.base}/api{path}", purpose="webseiten.umami", params=params,
                               headers={"Authorization": f"Bearer {self.token()}", "Accept": "application/json"},
                               raise_for_status=False, timeout=20)
        except OutboundError as error:
            raise UmamiError(tr("Umami nicht erreichbar: {error}", error=error)) from error
        if response.status_code in (401, 403):
            raise UmamiError(tr("Umami lehnt den Zugang ab – API-Schlüssel prüfen."))
        if response.status_code == 404:
            raise UmamiError(tr("In Umami nicht gefunden – ist die Website noch da?"))
        if response.status_code >= 400:
            raise UmamiError(tr("Umami antwortet mit {status_code}.", status_code=response.status_code))
        try:
            return response.json()
        except ValueError as error:
            raise UmamiError(tr("Umami antwortet nicht mit JSON – stimmt die Adresse?")) from error

    def websites(self) -> list[dict]:
        data = self.get("/websites", pageSize=200)
        rows = data.get("data") if isinstance(data, dict) else data
        return [{"id": str(w.get("id")), "name": str(w.get("name") or ""), "domain": str(w.get("domain") or "")}
                for w in rows or [] if isinstance(w, dict) and w.get("id")]

    def stats(self, website_id: str, start: datetime, end: datetime) -> dict:
        return normalize_stats(self.get(f"/websites/{website_id}/stats", startAt=ms(start), endAt=ms(end)))

    def daily(self, website_id: str, start: datetime, end: datetime) -> dict[str, dict[str, int]]:
        """Je Tag (`YYYY-MM-DD`) Seitenaufrufe und Besucher."""
        data = self.get(f"/websites/{website_id}/pageviews", startAt=ms(start), endAt=ms(end), unit="day",
                        timezone=settings.TIME_ZONE)
        days: dict[str, dict[str, int]] = {}
        for key, field in (("pageviews", "pageviews"), ("sessions", "visitors")):
            for point in (data or {}).get(key) or []:
                day = str(point.get("x") or "")[:10]
                if day:
                    days.setdefault(day, {"pageviews": 0, "visitors": 0})[field] = int(point.get("y") or 0)
        return days

    def metrics(self, website_id: str, kind: str, start: datetime, end: datetime, limit: int = 10) -> list[dict]:
        data = self.get(f"/websites/{website_id}/metrics", startAt=ms(start), endAt=ms(end), type=kind, limit=limit)
        return [{"x": str(row.get("x") if row.get("x") is not None else ""), "y": int(row.get("y") or 0)}
                for row in data or [] if isinstance(row, dict)]


def sessions(client: "Client", website_id: str, distinct_id: str, start: datetime, end: datetime) -> list[str]:
    data = client.get(f"/websites/{website_id}/sessions", startAt=ms(start), endAt=ms(end),
                      distinctId=distinct_id, pageSize=50)
    rows = data.get("data") if isinstance(data, dict) else data
    return [str(row["id"]) for row in rows or [] if isinstance(row, dict) and row.get("id")]


def activity(client: "Client", website_id: str, session_id: str, distinct_id: str, start: datetime,
             end: datetime) -> list[dict]:
    data = client.get(f"/websites/{website_id}/sessions/{session_id}/activity", startAt=ms(start), endAt=ms(end),
                      distinctId=distinct_id)
    out = []
    for row in data or []:
        if not isinstance(row, dict) or not row.get("createdAt"):
            continue
        out.append({
            "id": str(row.get("eventId") or ""),
            "at": str(row["createdAt"]),
            "path": str(row.get("urlPath") or ""),
            "query": str(row.get("urlQuery") or ""),
            "referrer": str(row.get("referrerDomain") or ""),
            "kind": "event" if int(row.get("eventType") or 1) == 2 else "pageview",
            "name": str(row.get("eventName") or ""),
            "visit": str(row.get("visitId") or ""),
        })
    return out


def _value(entry) -> int:
    """Umami 3: eine Zahl; Umami 2: `{"value": n, "prev": m}`."""
    if isinstance(entry, dict):
        entry = entry.get("value")
    try:
        return int(entry or 0)
    except (TypeError, ValueError):
        return 0


def normalize_stats(data: dict) -> dict:
    keys = ("pageviews", "visitors", "visits", "bounces", "totaltime")
    data = data if isinstance(data, dict) else {}
    current = {key: _value(data.get(key)) for key in keys}
    comparison = data.get("comparison") if isinstance(data.get("comparison"), dict) else None
    if comparison is not None:
        previous = {key: _value(comparison.get(key)) for key in keys}
    else:
        previous = {key: _value((data.get(key) or {}).get("prev") if isinstance(data.get(key), dict) else 0) for key in keys}
    return {**current, "previous": previous}


def suggest(websites: list[dict], url: str) -> str:
    """Die Umami-Website mit derselben Domain (ohne `www.`) - oder leer."""
    host = (urlsplit(url).hostname or "").removeprefix("www.")
    for website in websites:
        if website["domain"].strip().lower().removeprefix("www.").split("/")[0] == host:
            return website["id"]
    return ""


def test_connection(connection) -> dict:
    """Die Pruefung der Verbindungsart `umami` (Einstellungen → Verbindungen): liefert die Websites."""
    try:
        websites = Client.for_connection(connection).websites()
    except UmamiError as error:
        return {"ok": False, "detail": str(error)}
    return {"ok": True, "detail": f"{len(websites)} Websites", "extra": {"websites": websites}}


def connection_in_use(connection) -> list[str]:
    from .models import Website

    return ["webseiten.connection.usedBy"] if Website.objects.filter(umami_connection_id=str(connection.id)).exists() else []


def client_for(website) -> Client | None:
    connection = connections.get(website.umami_connection_id, "umami")
    if connection is None or not website.umami_website_id:
        return None
    return Client.for_connection(connection)
