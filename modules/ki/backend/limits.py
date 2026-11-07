"""
Grenzen und Verbrauch der KI (KI 1.0) - was ein Administrator unter KI → Einstellungen festlegt.

- **Je Antwort:** wie viel Verlauf an den Dienst geht (Zeichen; aeltere Nachrichten fallen weg,
  statt dass die Frage scheitert) und wie lange eine Antwort samt Werkzeugrunden laufen darf.
- **Je Konto und Tag:** Anfragen an den Dienst (jede Frage, jede Runde mit Werkzeugen, jeder
  Vorschlag, jede Antwort im Kunden-Portal) und Token, wenn der Dienst sie meldet. Gezaehlt in der
  Datenbank (`KiUsage`) - nicht im Zwischenspeicher, der je Prozess lebt; Loeschen von
  Unterhaltungen setzt nichts zurueck. Die Vorgabe gilt fuer alle, `KiAccountLimit` weicht je
  Konto davon ab. 0 heisst: keine Grenze.

Die Bremse je Minute und Stunde (`api._throttle`) bleibt daneben bestehen.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.db.models import F, Sum
from django.utils import timezone

from .models import KiAccountLimit, KiSettings, KiUsage

#: Vorgaben und erlaubte Spannen der Einstellungen: (Vorgabe, kleinster, groesster Wert).
HISTORY_CHARS = (60_000, 4_000, 1_000_000)
ANSWER_SECONDS = (300, 30, 1_800)
DAILY_REQUESTS = (300, 0, 1_000_000)
DAILY_TOKENS = (0, 0, 10_000_000_000)
#: Die Felder von `KiSettings`, die hier gelten, mit ihrer Spanne.
FIELDS = {"history_chars": HISTORY_CHARS, "answer_seconds": ANSWER_SECONDS,
          "daily_requests": DAILY_REQUESTS, "daily_tokens": DAILY_TOKENS}
#: Laenger laeuft keine Antwort - auch fuer den Platz eines Kontos im Zwischenspeicher (`api._begin`).
MAX_SECONDS = ANSWER_SECONDS[2]
#: So viele Tage zeigt die Uebersicht zusammengezaehlt.
WEEK = 7


class LimitError(ValueError):
    """Ein Wert ausserhalb der Spanne - die Meldung nennt Feld und Spanne."""

    def __init__(self, field: str, low: int, high: int):
        super().__init__(field)
        self.field, self.low, self.high = field, low, high


def clean(field: str, value, *, allow_none: bool = False) -> int | None:
    """Ein Wert aus dem Rumpf als ganze Zahl in der Spanne von `field` - sonst `LimitError`."""
    _default, low, high = FIELDS[field]
    if value is None or value == "":
        if allow_none:
            return None
        raise LimitError(field, low, high)
    if isinstance(value, int) and not isinstance(value, bool):
        number = value
    elif isinstance(value, str) and value.strip().isdigit() and len(value.strip()) <= 12:
        number = int(value.strip())
    else:
        # Keine Kommazahl, kein Wahrheitswert, keine Liste - nur ganze Zahlen.
        raise LimitError(field, low, high)
    if not low <= number <= high:
        raise LimitError(field, low, high)
    return number


def settings_out() -> dict:
    settings = KiSettings.load()
    return {name: getattr(settings, name) for name in FIELDS}


def history_chars() -> int:
    return KiSettings.load().history_chars


def answer_seconds() -> int:
    return min(KiSettings.load().answer_seconds, MAX_SECONDS)


def now() -> float:
    """Die Uhr der Grenzen - `time.monotonic()`, im Test ersetzbar."""
    return time.monotonic()


def deadline() -> float:
    """Bis wann (`now()`) eine Antwort laufen darf, die jetzt beginnt."""
    return now() + answer_seconds()


def past(deadline: float | None) -> bool:
    """Ist die Zeit einer Antwort um?"""
    return deadline is not None and now() > deadline


# --- Verbrauch je Konto und Tag -----------------------------------------------------------------


@dataclass(frozen=True)
class Limits:
    requests: int
    tokens: int


def limits_for(user) -> Limits:
    """Die Grenzen des Kontos: eigene, sonst die Vorgabe. 0 heisst keine Grenze."""
    settings = KiSettings.load()
    own = KiAccountLimit.objects.filter(user=user).first() if user is not None else None
    requests = own.daily_requests if own is not None and own.daily_requests is not None else settings.daily_requests
    tokens = own.daily_tokens if own is not None and own.daily_tokens is not None else settings.daily_tokens
    return Limits(requests=requests, tokens=tokens)


def _row(user) -> KiUsage:
    day = timezone.localdate()
    try:
        with transaction.atomic():
            return KiUsage.objects.get_or_create(user=user, day=day)[0]
    except IntegrityError:  # zwei Anfragen zugleich legten die Zeile an
        return KiUsage.objects.get(user=user, day=day)


def take(user) -> bool:
    """
    Zaehlt eine Anfrage an den Dienst - nur, wenn das Konto heute noch darf (in einem Schritt in der
    Datenbank, so kommen auch parallele Anfragen nicht darueber). False: Grenze erreicht, nichts
    gezaehlt. `user=None` (Aufgaben im Hintergrund) zaehlt fuer den Server, ohne Grenze.
    """
    row = _row(user)
    rows = KiUsage.objects.filter(pk=row.pk)
    if user is not None:
        limits = limits_for(user)
        if limits.requests:
            rows = rows.filter(requests__lt=limits.requests)
        if limits.tokens:
            rows = rows.filter(tokens__lt=limits.tokens)
    return rows.update(requests=F("requests") + 1) == 1


def add_tokens(user, tokens: int | None) -> None:
    """Die Token einer Antwort, wenn der Dienst sie gemeldet hat."""
    if not tokens or tokens < 0:
        return
    KiUsage.objects.filter(pk=_row(user).pk).update(tokens=F("tokens") + int(tokens))


def used_today(user) -> dict:
    row = KiUsage.objects.filter(user=user, day=timezone.localdate()).first()
    return {"requests": row.requests if row else 0, "tokens": row.tokens if row else 0}


def overview(accounts) -> dict:
    """
    Der Verbrauch fuer die Einstellungen: je Konto heute und in den letzten sieben Tagen, mit
    eigener Grenze (oder `None`: die Vorgabe). `accounts`: die Konten, die die Liste zeigen soll -
    dazu kommt jedes mit Verbrauch oder eigener Grenze.
    """
    from django.contrib.auth import get_user_model

    today = timezone.localdate()
    since = today - timedelta(days=WEEK - 1)
    week = {row["user"]: row for row in KiUsage.objects.filter(day__gte=since).values("user").annotate(
        requests=Sum("requests"), tokens=Sum("tokens"))}
    day = {row.user_id: row for row in KiUsage.objects.filter(day=today)}
    own = {row.user_id: row for row in KiAccountLimit.objects.all()}
    ids = {a.pk for a in accounts} | {pk for pk in week if pk is not None} | set(own)
    users = get_user_model().objects.filter(pk__in=ids).order_by("username")[:500]

    def numbers(pk) -> dict:
        return {"requests": day[pk].requests if pk in day else 0, "tokens": day[pk].tokens if pk in day else 0,
                "requests_week": (week.get(pk) or {}).get("requests") or 0,
                "tokens_week": (week.get(pk) or {}).get("tokens") or 0}

    return {
        "day": today.isoformat(),
        "accounts": [{
            "id": user.pk, "username": user.get_username(), "name": user.get_full_name() or user.get_username(),
            **numbers(user.pk),
            "daily_requests": own[user.pk].daily_requests if user.pk in own else None,
            "daily_tokens": own[user.pk].daily_tokens if user.pk in own else None,
        } for user in users],
        "server": numbers(None),
    }


def set_account(user, daily_requests: int | None, daily_tokens: int | None) -> None:
    """Eigene Grenzen eines Kontos - beide `None`: wieder die Vorgabe."""
    if daily_requests is None and daily_tokens is None:
        KiAccountLimit.objects.filter(user=user).delete()
        return
    KiAccountLimit.objects.update_or_create(user=user, defaults={"daily_requests": daily_requests,
                                                                  "daily_tokens": daily_tokens})
