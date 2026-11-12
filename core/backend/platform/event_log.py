"""
Der Ereignisspeicher - alles, was in der WebSuite geschieht, als Zeile (`EventRecord`).

Die Grundlage fuer das Modul KPI (Auswertungen zusammenklicken: Zeitreihe, Trichter, Liegezeit …)
und die Tagesspur der Zeiterfassung. Gesammelt wird, bevor die Fragen feststehen; Plan:
`docs/roadmap/v1-3/ereignisspeicher.md`.

Woher die Zeilen kommen:

- **Ereignisse der Module** (`events.emit`) - jedes, mit Bezug aus dem Namen (`crm.lead.created`
  → `crm.lead`, Kennung `data["id"]`) und dem Konto, das gerade schreibt (`acting_as`).
- **`record()`** fuer alles andere, etwa Ausfaelle: eine Aufgabe scheitert (`core.schedule.failed`)
  und laeuft wieder (`core.schedule.recovered`). Spaeter Apps, Webseiten, ERPNext.

Speichern darf nie etwas anderes scheitern lassen: Fehler landen im Protokoll, nicht beim
Aufrufer. Aufbewahrt wird `MODULSTACK_EVENT_LOG_DAYS` Tage (Vorgabe 400 - ein Jahr Vergleich
plus ein Monat), aufgeraeumt taeglich (`core.events.cleanup`).
"""

from __future__ import annotations

import contextlib
import contextvars
import logging
import os
from datetime import datetime, timedelta

from django.utils import timezone

log = logging.getLogger(__name__)

#: Was in `properties` hoechstens steht - ein Ereignis ist kein Speicher fuer Dateien.
MAX_PROPERTIES_BYTES = 16_000

_paused = contextvars.ContextVar("modulstack_event_log_paused", default=False)


@contextlib.contextmanager
def paused():
    """
    Fuer die Dauer des Blocks wird nichts gespeichert (`record`, `record_many`) - fuer Beispieldaten im Betrieb
    (`platform/samples.py`): ihre zurueckdatierten Ereignisse wuerden sonst die echten Kennzahlen verfaelschen.
    """
    token = _paused.set(True)
    try:
        yield
    finally:
        _paused.reset(token)


def keep_days() -> int:
    try:
        return max(1, int(os.environ.get("MODULSTACK_EVENT_LOG_DAYS") or 400))
    except ValueError:
        return 400


def company_of(value) -> str | None:
    """
    Das Unternehmen eines Ereignisses (Core 1.3.5, Stufe 6) - aus `company_id` der Daten, wenn es ein
    Unternehmen ist, das es gibt; sonst keines.
    """
    import uuid

    if value in (None, ""):
        return None
    try:
        pk = uuid.UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        return None
    from .models import Company

    return str(pk) if Company.objects.filter(pk=pk).exists() else None


def record(kind: str, *, source: str, subject_type: str = "", subject_id="", actor=None,
           properties: dict | None = None, at: datetime | None = None, company=None) -> None:
    """
    Ein Ereignis speichern. Wirft nie - ein Ereignis darf nichts anderes aufhalten. `company`: das
    Unternehmen (Kennung) - ohne Angabe das aus `properties["company_id"]`.
    """
    if _paused.get():
        return
    try:
        if not kind.startswith(source.split(".")[0] + "."):
            raise ValueError(f"Die Art {kind!r} gehoert nicht zur Quelle {source!r}.")
        from core.backend.registry.state import is_enabled

        if source != "core" and not is_enabled(source):
            return
        props = properties if isinstance(properties, dict) else {}
        if len(str(props)) > MAX_PROPERTIES_BYTES:
            props = {"_gekuerzt": True}
        from .models import EventRecord

        EventRecord.objects.create(
            at=at or timezone.now(), source=source[:80], kind=kind[:120],
            subject_type=str(subject_type or "")[:80], subject_id=str(subject_id or "")[:120],
            actor=actor if getattr(actor, "pk", None) else None, properties=props,
            company_id=company_of(company if company is not None else props.get("company_id")),
        )
    except Exception:  # noqa: BLE001 - Sammeln darf nie das Eigentliche scheitern lassen
        log.exception("Ereignis %s nicht gespeichert", kind)


def record_many(source: str, events, *, batch: int = 2000) -> int:
    """
    Viele Ereignisse auf einmal (Core 1.3.8) - fuer Masse im Leistungstest und Uebernahmen. `events`
    sind dicts mit den Feldern von `record` (`kind`, `subject_type`, `subject_id`, `actor`,
    `properties`, `at`, `company`); eine Art einer fremden Quelle scheitert laut. Gibt die Zahl zurueck.
    """
    from core.backend.registry.state import is_enabled

    from .models import EventRecord

    if _paused.get() or (source != "core" and not is_enabled(source)):
        return 0
    prefix = source.split(".")[0] + "."
    rows = []
    for event in events:
        kind = str(event["kind"])
        if not kind.startswith(prefix):
            raise ValueError(f"Die Art {kind!r} gehoert nicht zur Quelle {source!r}.")
        props = event.get("properties") if isinstance(event.get("properties"), dict) else {}
        actor = event.get("actor")
        rows.append(EventRecord(
            at=event.get("at") or timezone.now(), source=source[:80], kind=kind[:120],
            subject_type=str(event.get("subject_type") or "")[:80], subject_id=str(event.get("subject_id") or "")[:120],
            actor=actor if getattr(actor, "pk", None) else None, properties=props,
            company_id=event.get("company") or None))
    EventRecord.objects.bulk_create(rows, batch_size=batch)
    return len(rows)


def from_module_event(body: dict, module: str, actor=None) -> None:
    """Ein Ereignis eines Moduls (`events.emit`) - der Bezug folgt dem Namen."""
    name = str(body.get("event") or "")
    data = body.get("data") if isinstance(body.get("data"), dict) else {}
    subject_type = name.rsplit(".", 1)[0] if name.count(".") >= 2 else ""
    record(
        name, source=module, subject_type=subject_type, subject_id=data.get("id", ""),
        actor=actor, properties=data, at=_parse(body.get("at")),
    )


def cleanup() -> str:
    """Was aelter ist als die Aufbewahrung, geht."""
    from .models import EventRecord

    deleted, _ = EventRecord.objects.filter(at__lt=timezone.now() - timedelta(days=keep_days())).delete()
    return f"{deleted} alte Ereignisse entfernt" if deleted else ""


def forget(subject_type: str, subject_id) -> int:
    """Alle Ereignisse zu einem Bezug loeschen - etwa wenn eine Person ihre Daten geloescht haben will."""
    from .models import EventRecord

    deleted, _ = EventRecord.objects.filter(subject_type=subject_type, subject_id=str(subject_id)).delete()
    return deleted


def _parse(value) -> datetime | None:
    from django.utils.dateparse import parse_datetime

    return parse_datetime(value) if isinstance(value, str) else None
