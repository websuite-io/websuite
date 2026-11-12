"""
Der Uebungsmodus (Core 1.3.8, `docs/roadmap/v1-3-8/onboarding.md`): einen Schritt ausprobieren, ohne dass
etwas gespeichert wird oder nach aussen geht.

Die Seite schickt den Kopf `X-Modulstack-Practice: 1`. Die Anfrage geht den **normalen Weg** - dieselbe API,
dieselben Pruefungen und Rechte -, laeuft aber in einer Transaktion, die am Ende zurueckgerollt wird (wie der
Probelauf beim Import). Die Antwort ist echt (Nummer, Feldfehler), gespeichert ist nichts; sie traegt den Kopf
`X-Modulstack-Practice: 1`.

Was die Datenbank nicht zurueckholt, haelt der Uebungsmodus an:

- **Ereignisse und Signale** (`events.muted`) - keine Regeln, Webhooks, Automationen; was erst beim Abschluss
  der Transaktion liefe (`on_commit`), entfaellt mit dem Zurueckrollen.
- **HTTP nach aussen** (`core.backend.outbound`) scheitert mit `PracticeBlocked` (ein `OutboundError`).
- **Mail** (`PracticeMailBackend`) geht nicht hinaus.
- **Dateien:** Hochladen (`multipart/form-data`) wird abgelehnt.

Mit `0` ist eine Anfrage ausdruecklich echt (das Onboarding hakt so ab, waehrend die Seite uebt).

Erlaubt ist er nur, wo ein Pfad dafuer angemeldet ist (`register_practice`, `/api/db/` immer) - andere Pfade
koennten Dateien schreiben oder dem Server Auftraege geben. Und nur aus der Sitzung: mit API-Schluessel
(`Authorization`) oder ohne Anmeldung wird der Kopf abgelehnt, nicht uebergangen.
"""

from __future__ import annotations

import re
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar

from django.db import connections, transaction
from django.http import JsonResponse
from django.utils.module_loading import import_string

from core.backend.i18n import tr

HEADER = "HTTP_X_MODULSTACK_PRACTICE"
RESPONSE_HEADER = "X-Modulstack-Practice"
READ_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
STEP = re.compile(r"^[a-z0-9_-]+(\.[a-z0-9_-]+)+$")

_active: ContextVar[bool] = ContextVar("practice_active", default=False)
_completed: ContextVar[list | None] = ContextVar("practice_completed", default=None)
#: Wer erledigte Schritte speichert - die Erweiterung `core.onboarding` setzt es (`set_recorder`).
_recorder = None


def practicing() -> bool:
    return _active.get()


@contextmanager
def sealed():
    """
    Fuer die Dauer des Blocks geht nichts nach aussen - HTTP scheitert mit `PracticeBlocked`, Mail wird nicht
    verschickt -, wie beim Ueben, aber ohne zurueckzurollen. Fuer Beispieldaten im Betrieb (`platform/samples.py`).
    """
    token = _active.set(True)
    try:
        yield
    finally:
        _active.reset(token)


def set_recorder(recorder) -> None:
    """`recorder(user, step, state)` mit `state` `done` oder `practiced` - oder `None` (Onboarding aus)."""
    global _recorder
    _recorder = recorder


def complete(user, step: str) -> None:
    if not isinstance(step, str) or len(step) > 120 or not STEP.match(step):
        raise ValueError(f"Kein Schritt: {step!r}")
    if user is None or not getattr(user, "is_authenticated", False):
        return
    pending = _completed.get()
    if _active.get() and pending is not None:
        pending.append((user, step))
        return
    if _recorder is not None:
        _recorder(user, step, "done")


def _deny(status: int, message: str) -> JsonResponse:
    response = JsonResponse({"detail": message, "practice": "denied"}, status=status)
    response[RESPONSE_HEADER] = "denied"
    return response


def _allowed_path(path: str) -> bool:
    from core.backend.registry import PRACTICE_PATHS

    return any(p.matches(path) for p in PRACTICE_PATHS)


class PracticeMiddleware:
    """Eine Anfrage mit `X-Modulstack-Practice: 1` laeuft ganz und wird dann verworfen."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # `0`: ausdruecklich echt - etwa das Abhaken im Onboarding, waehrend die Seite uebt.
        if request.META.get(HEADER) in (None, "0"):
            return self.get_response(request)
        if request.META.get(HEADER) != "1":
            return _deny(400, tr("Unbekannter Übungsmodus."))
        if not getattr(request, "user", None) or not request.user.is_authenticated:
            return _deny(403, tr("Üben geht nur angemeldet."))
        if "HTTP_AUTHORIZATION" in request.META:
            return _deny(403, tr("Üben geht nur in der Sitzung, nicht mit einem Schlüssel."))
        if request.method in READ_METHODS:
            return self.get_response(request)
        if not _allowed_path(request.path):
            return _deny(409, tr("Das geht im Übungsmodus nicht."))
        if (request.META.get("CONTENT_TYPE") or "").lower().startswith("multipart/"):
            return _deny(409, tr("Im Übungsmodus lassen sich keine Dateien hochladen."))
        return self._practice(request)

    def _practice(self, request):
        from core.backend.platform.events import muted

        from core.backend.accounts import throttle

        active, completed = _active.set(True), _completed.set([])
        try:
            with throttle.counted_after_rollback() as counted, ExitStack() as stack:
                aliases = list(connections)
                for alias in aliases:
                    stack.enter_context(transaction.atomic(using=alias))
                stack.enter_context(muted())
                response = self.get_response(request)
                # Alles verwerfen - auch was erst beim Abschluss liefe (`on_commit`).
                for alias in aliases:
                    transaction.set_rollback(True, using=alias)
            done = list(_completed.get() or [])
            # Bremsen gelten auch beim Ueben - sonst liesse sich ein gebremster Weg unbegrenzt aufrufen.
            throttle.replay(counted)
        finally:
            _active.reset(active)
            _completed.reset(completed)
        # Erst nach dem Zurueckrollen: geuebt - das darf bleiben.
        if _recorder is not None:
            for user, step in done:
                _recorder(user, step, "practiced")
        response[RESPONSE_HEADER] = "1"
        return response


class PracticeMailBackend:
    """
    Der Mailversand hinter jedem anderen (`OPTIONS.backend`): im Uebungsmodus geht nichts hinaus - die Mails
    gelten als verschickt, damit die Seite wie sonst weiterlaeuft.
    """

    def __init__(self, backend: str = "django.core.mail.backends.dummy.EmailBackend", **options):
        self.inner = import_string(backend)(**options)

    def open(self):
        return None if practicing() else self.inner.open()

    def close(self):
        return None if practicing() else self.inner.close()

    def send_messages(self, messages):
        if practicing():
            return len(list(messages or []))
        return self.inner.send_messages(messages)

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *exc):
        self.close()
