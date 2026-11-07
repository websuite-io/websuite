"""
Dienste, Wetter und Neuigkeiten - die Daten der Widgets aus `dashboard.web`.

Abgerufen wird immer vom Server, ueber den ausgehenden Client des Core - nie aus dem Browser:
so gibt es keine Anfragen an fremde Seiten aus der Seite heraus, und jede Antwort ist begrenzt
(Zeit, Groesse, Anzahl) und kurz zwischengespeichert.

**SSRF.** Dienste und Feeds tippt ein Benutzer ein. Abgefragt werden sie nur im Internet
(`public_only`). Adressen im eigenen Netz prueft „Dienste“ nur, wenn ein *Administrator* es in
seinem Widget freigibt (`private=true`) - von einem anderen Konto wird der Schalter ignoriert,
sonst waere das Dashboard ein Weg ins interne Netz. Ob ein Name ins eigene Netz zeigt, sagt die
Meldung nur einem Administrator. Jeder Abruf hat eine Gesamtfrist, und je Konto gibt es eine Bremse
(`throttle.too_often`); ein API-Schluessel erreicht den Router nicht (`session_only`). Das Wetter
fragt nur Open-Meteo.
"""

from __future__ import annotations

import hashlib
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from urllib.parse import urlsplit

from django.core.cache import cache
from django.db import connections
from ninja import Query, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts import throttle
from core.backend.i18n import current as current_language
from core.backend.i18n import tr
from core.backend.outbound import OutboundError
from core.backend.outbound import request as outbound

from . import feeds
from .net import check_url, fetch

router = Router(auth=django_auth)

MAX_SITES = 20
MONITOR_TIMEOUT = 5
MONITOR_CACHE = 60
#: Hoechstens so lange je Dienst - `HEAD` und, bei 405/501, `GET` zusammen.
MONITOR_DEADLINE = 8
#: Wie viele Dienste gleichzeitig - 20 nacheinander mit je 5 s waeren zu lang.
WORKERS = 6

MAX_FEEDS = 10
MAX_FEED_BYTES = 2 * 1024 * 1024
FEED_CACHE = 15 * 60
FEED_TIMEOUT = 8
#: Hoechstens so lange je Feed, mit allen Umleitungen und dem ganzen Inhalt.
FEED_DEADLINE = 15

#: Abrufe je Konto und Endpunkt im Fenster - das Widget fragt jede Minute (Dienste) bzw. jede
#: Viertelstunde (Neuigkeiten); Platz fuer mehrere Widgets und Fenster.
RATE_LIMIT = 120
RATE_WINDOW = timedelta(minutes=10)

WEATHER_CACHE = 15 * 60
PLACE_CACHE = 24 * 60 * 60
GEOCODING = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST = "https://api.open-meteo.com/v1/forecast"


def _key(*parts) -> str:
    return "dashboard.web:" + hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()


def _each(job, values: list) -> list:
    """`job` fuer jeden Wert, in Reihenfolge - mit `WORKERS > 1` nebeneinander."""
    if WORKERS <= 1 or len(values) <= 1:
        return [job(v) for v in values]

    def run(value):
        try:
            return job(value)
        finally:
            connections.close_all()  # jeder Faden hat seine eigene Verbindung zur Datenbank

    with ThreadPoolExecutor(max_workers=min(WORKERS, len(values))) as pool:
        return list(pool.map(run, values))


def _brake(request, what: str) -> None:
    if throttle.too_often(f"dashboard.web.{what}:{request.user.pk}", RATE_LIMIT, RATE_WINDOW):
        raise HttpError(429, tr("Zu viele Abrufe in kurzer Zeit - bitte warte einen Moment."))


def _unique(values: list[str], limit: int, what: str) -> list[str]:
    out = list(dict.fromkeys(v.strip() for v in values if v and v.strip()))
    if len(out) > limit:
        raise HttpError(400, tr("Höchstens {count} {what}.", count=limit, what=what))
    return out


# --- Dienste ------------------------------------------------------------------


def check_site(url: str, private: bool, explain: bool = False) -> dict:
    """
    Erreichbar? `HEAD`, bei 405/501 `GET` (ohne den Inhalt zu lesen); Umleitung zaehlt als erreichbar.
    `explain` (Administratoren): die genaue Meldung bei Zielen im eigenen Netz - eigener Eintrag
    im Zwischenspeicher, damit sie nie ein anderes Konto sieht.
    """
    key = _key("monitor", private, explain, url)
    if (hit := cache.get(key)) is not None:
        return hit
    started = time.monotonic()
    deadline = started + MONITOR_DEADLINE
    try:
        check_url(url)
        result = fetch("HEAD", url, purpose="dashboard.web.monitor", public_only=not private,
                       timeout=MONITOR_TIMEOUT, max_bytes=0, deadline=deadline, explain=explain)
        if result.status in (405, 501):
            result = fetch("GET", url, purpose="dashboard.web.monitor", public_only=not private,
                           timeout=MONITOR_TIMEOUT, max_bytes=0, deadline=deadline, explain=explain)
        answer = {"url": url, "ok": result.status < 400, "status": result.status,
                  "ms": int((time.monotonic() - started) * 1000), "error": ""}
    except OutboundError as error:
        answer = {"url": url, "ok": False, "status": None, "ms": None, "error": str(error)}
    cache.set(key, answer, MONITOR_CACHE)
    return answer


@router.get("/monitor")
def monitor(request, url: list[str] = Query([]), private: bool = False):
    """Je Adresse: erreichbar, Status, Antwortzeit. `private` gilt nur fuer Administratoren."""
    sites = _unique(url, MAX_SITES, tr("Dienste"))
    _brake(request, "monitor")
    admin = bool(request.user.is_staff)
    allow_private = private and admin
    return {"sites": _each(lambda u: check_site(u, allow_private, admin), sites), "private": allow_private}


# --- Neuigkeiten ----------------------------------------------------------------


def read_feed(url: str, explain: bool = False) -> dict:
    key = _key("rss", explain, url)
    if (hit := cache.get(key)) is not None:
        return hit
    try:
        result = fetch("GET", url, purpose="dashboard.web.rss", public_only=True, timeout=FEED_TIMEOUT,
                       max_bytes=MAX_FEED_BYTES, follow=3, deadline=time.monotonic() + FEED_DEADLINE,
                       explain=explain,
                       headers={"Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.5"})
        if result.status >= 400:
            raise OutboundError(tr("{host} antwortet mit {status_code}.", host=urlsplit(result.url).hostname,
                                   status_code=result.status))
        parsed = feeds.parse(result.body, result.url)
        answer = {"url": url, "ok": True, "error": "", **parsed}
    except OutboundError as error:
        answer = {"url": url, "ok": False, "error": str(error), "title": "", "link": "", "items": []}
    except feeds.FeedError:
        # Nie der Fehler des Parsers - er nennte Zeile, Spalte und Inhalt.
        answer = {"url": url, "ok": False, "error": tr("Kein lesbarer RSS- oder Atom-Feed."), "title": "",
                  "link": "", "items": []}
    cache.set(key, answer, FEED_CACHE)
    return answer


@router.get("/rss")
def rss(request, feed: list[str] = Query([]), limit: int = 10):
    """Die neuesten `limit` Eintraege aller Feeds, nach Datum; je Feed, ob er ging."""
    urls = _unique(feed, MAX_FEEDS, tr("Feeds"))
    limit = max(1, min(limit, 50))
    _brake(request, "rss")
    admin = bool(request.user.is_staff)
    results = _each(lambda u: read_feed(u, admin), urls)
    items = [
        {**item, "source": result["title"] or (urlsplit(result["url"]).hostname or "")}
        for result in results for item in result["items"]
    ]
    items.sort(key=lambda i: i["date"] or "", reverse=True)
    return {
        "items": items[:limit],
        "feeds": [{"url": r["url"], "ok": r["ok"], "error": r["error"], "title": r["title"], "link": r["link"]}
                  for r in results],
    }


# --- Wetter -------------------------------------------------------------------


def _json(url: str, params: dict, purpose: str) -> dict:
    try:
        response = outbound("GET", url, params=params, purpose=purpose, public_only=True, timeout=8)
        data = response.json()
    except OutboundError as error:
        raise HttpError(502, tr("Das Wetter ist gerade nicht abrufbar ({error}).", error=error)) from error
    except ValueError as error:
        raise HttpError(502, tr("Das Wetter ist gerade nicht abrufbar.")) from error
    return data if isinstance(data, dict) else {}


def find_place(query: str) -> dict | None:
    """„Berlin“ oder „Springfield, US“: der Ort bei Open-Meteo - hinter dem Komma Land oder Region."""
    name, _, hint = query.partition(",")
    name, hint = name.strip(), hint.strip().lower()
    lang = current_language()
    key = _key("place", lang, name.lower(), hint)
    if (hit := cache.get(key)) is not None:
        return hit or None
    data = _json(GEOCODING, {"name": name, "count": 10, "language": lang, "format": "json"},
                 "dashboard.web.weather")
    results = [r for r in data.get("results") or [] if isinstance(r, dict)]

    def fits(r):
        return any(hint and str(r.get(k) or "").lower().startswith(hint) for k in ("country_code", "country", "admin1"))

    # Glance schreibt „Berlin, Germany“ - das Land kommt bei Open-Meteo in der Sprache des Kontos
    # („Deutschland“). Passt der Zusatz zu keinem Treffer, gilt der erste.
    chosen = next((r for r in results if fits(r)), results[0] if results else None)
    place = {} if chosen is None else {
        "name": str(chosen.get("name") or name)[:80], "country": str(chosen.get("country") or "")[:60],
        "region": str(chosen.get("admin1") or "")[:60],
        "latitude": float(chosen["latitude"]), "longitude": float(chosen["longitude"]),
    }
    cache.set(key, place, PLACE_CACHE)
    return place or None


def forecast(latitude: float, longitude: float, imperial: bool = False) -> dict:
    key = _key("weather", round(latitude, 2), round(longitude, 2), imperial)
    if (hit := cache.get(key)) is not None:
        return hit
    data = _json(FORECAST, {
        "latitude": round(latitude, 4), "longitude": round(longitude, 4),
        "current": "temperature_2m,weather_code,is_day",
        "hourly": "temperature_2m,weather_code,precipitation_probability",
        "daily": "temperature_2m_max,temperature_2m_min,weather_code",
        "timezone": "auto", "forecast_days": 2,
        **({"temperature_unit": "fahrenheit"} if imperial else {}),
    }, "dashboard.web.weather")
    current = data.get("current") or {}
    hourly = data.get("hourly") or {}
    daily = data.get("daily") or {}
    now = str(current.get("time") or "")[:13]  # „2026-10-26T14“ - ab der laufenden Stunde
    times = list(hourly.get("time") or [])
    start = next((i for i, t in enumerate(times) if str(t)[:13] >= now), 0) if now else 0

    def at(series, i):
        values = hourly.get(series) or []
        return values[i] if i < len(values) else None

    answer = {
        "current": {"temperature": current.get("temperature_2m"), "code": current.get("weather_code"),
                    "day": bool(current.get("is_day", 1)), "time": current.get("time")},
        "today": {"min": (daily.get("temperature_2m_min") or [None])[0],
                  "max": (daily.get("temperature_2m_max") or [None])[0],
                  "code": (daily.get("weather_code") or [None])[0]},
        "hours": [{"time": times[i], "temperature": at("temperature_2m", i), "code": at("weather_code", i),
                   "rain": at("precipitation_probability", i)} for i in range(start, min(start + 24, len(times)))],
        "timezone": str(data.get("timezone") or ""),
    }
    cache.set(key, answer, WEATHER_CACHE)
    return answer


@router.get("/weather")
def weather(request, place: str = "", units: str = "metric"):
    place = place.strip()[:100]
    if not place:
        raise HttpError(400, tr("Erst einen Ort eintragen."))
    # Jeder neue Ort ist ein Abruf nach außen - dieselbe Bremse je Konto wie bei Diensten und Feeds.
    _brake(request, "weather")
    found = find_place(place)
    if not found:
        raise HttpError(404, tr("Den Ort „{place}“ kennt Open-Meteo nicht.", place=place))
    imperial = units == "imperial"
    return {"place": found, "units": "imperial" if imperial else "metric",
            **forecast(found["latitude"], found["longitude"], imperial)}
