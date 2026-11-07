"""
Termine aus Nextcloud ueber CalDAV - nur lesend, ohne fremde Bibliothek.

- **Kalender**: `PROPFIND /remote.php/dav/calendars/<benutzer>/` mit `Depth: 1` - jede Sammlung mit
  `resourcetype` `calendar`, die `VEVENT` kann.
- **Termine**: `REPORT <kalender>` mit `calendar-query` und `time-range` (RFC 4791, 7.8). Mit
  `<c:expand>` rechnet Nextcloud (sabre/dav) Wiederholungen selbst aus und schickt die Zeiten in UTC.

XML liest `safe_xml` (kein `<!ENTITY`, kein UTF-16/32 - siehe `dashboard.web`, `feeds.py`), den
Kalender selbst ein kleiner Leser fuer iCalendar (RFC 5545): Zeilen entfalten, `VEVENT` mit
`SUMMARY`, `DTSTART`, `DTEND`.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime, timedelta
from urllib.parse import quote, unquote, urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from core.backend.i18n import tr
from core.backend.outbound import OutboundError, request

DAV = "{DAV:}"
CAL = "{urn:ietf:params:xml:ns:caldav}"
APPLE = "{http://apple.com/ns/ical/}"
MAX_EVENTS = 500

PROPFIND = b"""<?xml version="1.0" encoding="utf-8"?>
<d:propfind xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav" xmlns:x="http://apple.com/ns/ical/">
  <d:prop><d:displayname/><d:resourcetype/><c:supported-calendar-component-set/><x:calendar-color/></d:prop>
</d:propfind>"""

QUERY = """<?xml version="1.0" encoding="utf-8"?>
<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">
  <d:prop><c:calendar-data><c:expand start="{start}" end="{end}"/></c:calendar-data></d:prop>
  <c:filter><c:comp-filter name="VCALENDAR"><c:comp-filter name="VEVENT">
    <c:time-range start="{start}" end="{end}"/>
  </c:comp-filter></c:comp-filter></c:filter>
</c:calendar-query>"""


class CalDavError(Exception):
    pass


_ENTITY = re.compile(rb"<!ENTITY", re.IGNORECASE)
_WIDE = (b"\xff\xfe", b"\xfe\xff", b"\x00\x00\xfe\xff", b"\xff\xfe\x00\x00")


def safe_xml(data: bytes) -> ET.Element:
    if data.startswith(_WIDE) or b"\x00" in data[:200] or _ENTITY.search(data):
        raise CalDavError(tr("Nextcloud antwortet nicht mit lesbarem XML."))
    try:
        return ET.fromstring(data)
    except ET.ParseError as error:
        raise CalDavError(tr("Nextcloud antwortet nicht mit lesbarem XML.")) from error


def base_url(connection) -> str:
    return (connection.url or "").strip().rstrip("/")


def _dav(connection, method: str, path: str, body: bytes, depth: str):
    user = str((connection.options or {}).get("username") or "")
    if not user or not connection.secret or not base_url(connection):
        raise CalDavError(tr("Benutzer oder App-Passwort fehlt in der Verbindung."))
    try:
        response = request(method, base_url(connection) + path, purpose="dashboard.calendar",
                           auth=(user, connection.secret), content=body, timeout=15, raise_for_status=False,
                           headers={"Depth": depth, "Content-Type": "application/xml; charset=utf-8"})
    except OutboundError as error:
        raise CalDavError(tr("Nextcloud nicht erreichbar: {error}", error=error)) from error
    if response.status_code in (401, 403):
        raise CalDavError(tr("Nextcloud lehnt den Zugang ab – Benutzer oder App-Passwort prüfen."))
    if response.status_code != 207:
        raise CalDavError(tr("Nextcloud antwortet mit {status_code}.", status_code=response.status_code))
    return safe_xml(response.content)


def home(connection) -> str:
    """Der Pfad der Kalender des Benutzers der Verbindung - relativ zur Adresse von Nextcloud."""
    user = str((connection.options or {}).get("username") or "")
    return f"/remote.php/dav/calendars/{quote(user, safe='')}/"


def calendars(connection) -> list[dict]:
    root = _dav(connection, "PROPFIND", home(connection), PROPFIND, "1")
    out = []
    for item in root.iter(f"{DAV}response"):
        href = (item.findtext(f"{DAV}href") or "").strip()
        prop = item.find(f"{DAV}propstat/{DAV}prop")
        if not href or prop is None or prop.find(f"{DAV}resourcetype/{CAL}calendar") is None:
            continue
        comps = prop.find(f"{CAL}supported-calendar-component-set")
        if comps is not None and not any(c.get("name") == "VEVENT" for c in comps):
            continue
        out.append({
            "href": href,
            "title": (prop.findtext(f"{DAV}displayname") or unquote(href.rstrip("/").rsplit("/", 1)[-1]))[:120],
            "color": (prop.findtext(f"{APPLE}calendar-color") or "")[:9],
        })
    return out


def _stamp(day: date) -> str:
    return day.strftime("%Y%m%dT000000Z")


def events(connection, href: str, start: date, end: date) -> list[dict]:
    """Die Termine zwischen `start` und `end` (ohne `end`), nach Beginn."""
    prefix = urlsplit(base_url(connection)).path
    if not href.startswith(prefix + "/remote.php/dav/calendars/") or ".." in href:
        raise CalDavError(tr("Diesen Kalender gibt es nicht."))
    body = QUERY.format(start=_stamp(start), end=_stamp(end)).encode()
    root = _dav(connection, "REPORT", href[len(prefix):], body, "1")
    found = []
    for data in root.iter(f"{CAL}calendar-data"):
        found += parse_ics(data.text or "")
        if len(found) >= MAX_EVENTS:
            break
    return sorted(found, key=lambda e: e["start"])[:MAX_EVENTS]


# --- iCalendar -------------------------------------------------------------------


def unfold(text: str) -> list[str]:
    lines: list[str] = []
    for raw in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw[:1] in (" ", "\t") and lines:
            lines[-1] += raw[1:]
        elif raw:
            lines.append(raw)
    return lines


def _split(line: str) -> tuple[str, dict, str]:
    head, _, value = line.partition(":")
    name, *params = head.split(";")
    return name.upper(), {k.upper(): v.strip('"') for k, _, v in (p.partition("=") for p in params)}, value


def unescape(value: str) -> str:
    return re.sub(r"\\([\\;,nN])", lambda m: "\n" if m[1] in "nN" else m[1], value)


def moment(value: str, params: dict) -> tuple[str, bool] | None:
    """`(ISO, ganztags)` - UTC mit `Z`, mit `TZID` umgerechnet, sonst „schwebend“ (Ortszeit)."""
    value = value.strip()
    try:
        if params.get("VALUE") == "DATE" or re.fullmatch(r"\d{8}", value):
            return datetime.strptime(value[:8], "%Y%m%d").date().isoformat(), True
        moment_ = datetime.strptime(value.rstrip("Z")[:15], "%Y%m%dT%H%M%S")
    except ValueError:
        return None
    if value.endswith("Z"):
        return moment_.replace(tzinfo=UTC).isoformat(), False
    if params.get("TZID"):
        try:
            return moment_.replace(tzinfo=ZoneInfo(params["TZID"])).astimezone(UTC).isoformat(), False
        except (ZoneInfoNotFoundError, ValueError):
            pass
    return moment_.isoformat(), False


def parse_ics(text: str) -> list[dict]:
    out, current, depth = [], None, 0
    for line in unfold(text):
        name, params, value = _split(line)
        if name == "BEGIN":
            if value.upper() == "VEVENT" and current is None:
                current, depth = {}, 0
            elif current is not None:
                depth += 1  # VALARM und Co. im Termin
            continue
        if name == "END":
            if current is not None and depth:
                depth -= 1
            elif current is not None and value.upper() == "VEVENT":
                if current.get("start") and not current.get("cancelled"):
                    out.append({"title": current.get("title") or "", "start": current["start"],
                                "end": current.get("end") or current["start"], "allDay": current.get("allDay", False)})
                current = None
            continue
        if current is None or depth:
            continue
        if name == "SUMMARY":
            current["title"] = unescape(value)[:200]
        elif name in ("DTSTART", "DTEND"):
            parsed = moment(value, params)
            if parsed:
                current["start" if name == "DTSTART" else "end"] = parsed[0]
                if name == "DTSTART":
                    current["allDay"] = parsed[1]
        elif name == "STATUS" and value.upper() == "CANCELLED":
            current["cancelled"] = True
    return out


def month_range(month: str) -> tuple[date, date] | None:
    """Der Monat `YYYY-MM` mit einer Woche davor und zwei danach - so viel zeigt das Raster."""
    try:
        first = datetime.strptime(month, "%Y-%m").date().replace(day=1)
    except ValueError:
        return None
    following = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    return first - timedelta(days=7), following + timedelta(days=14)
