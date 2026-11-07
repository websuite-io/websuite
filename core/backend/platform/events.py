"""
Ereignisse der Module - fuer Empfaenger im eigenen Prozess, den Ereignisspeicher und Webhooks.

Ein Modul meldet seine Ereignisse in `ready()` an (`register_event` in der Registry) und sendet
sie, wo sie entstehen:

    from core.backend.platform.events import emit

    emit("crm.lead.created", {"id": "42", "title": "…"})

`emit` wartet, bis die Transaktion steht (`on_commit`) - ein Ereignis, dessen Speichern
scheitert, geht nie hinaus. Ein abgeschaltetes Modul sendet nichts. Danach bekommt es jeder
Empfaenger (`register_event_handler`) und der Ereignisspeicher (`event_log.py`).

Nach aussen schickt es die Core-Erweiterung `core.webhooks`
(`core/extensions/webhooks/backend/delivery.py`): sie empfaengt jedes Ereignis wie ein Modul und
stellt es den passenden Abonnements zu. Die Abonnements (`Webhook`) und ihr Anlegen hier bleiben
im Core - Module wie Automationen verwalten ihre eigenen, auch wenn die Erweiterung gerade aus ist.
"""

from __future__ import annotations

import logging
import secrets
import uuid
from contextlib import contextmanager
from contextvars import ContextVar

from django.db import transaction
from django.utils import timezone

from core.backend.registry import EVENT_HANDLERS, EVENTS, RegistryError
from core.backend.registry.state import is_enabled

from core.backend.database.actor import current_actor

from . import event_log
from .connections import check_url
from .models import Webhook
from core.backend.i18n import tr

log = logging.getLogger(__name__)


# --- Senden --------------------------------------------------------------------


def available_events() -> list:
    """Die Ereignisse der eingeschalteten Module, in der Reihenfolge der Anmeldung."""
    return [event for event in EVENTS.values() if is_enabled(event.module)]


#: Solange gesetzt, meldet `emit` nichts - beim Anlegen von Demo-Daten (`platform/demo.py`): sonst
#: liefen Regeln und Webhooks fuer erfundene Daten, und die Kennzahlen saehen nur „heute“.
_muted: ContextVar = ContextVar("modulstack_events_muted", default=False)


@contextmanager
def muted():
    """Fuer die Dauer des Blocks keine Ereignisse - weder an Empfaenger noch in den Speicher."""
    token = _muted.set(True)
    try:
        yield
    finally:
        _muted.reset(token)


def emit(name: str, data: dict) -> None:
    """Ein Ereignis melden - weitergegeben wird, sobald die Transaktion steht."""
    event = EVENTS.get(name)
    if event is None:
        raise RegistryError(f"Das Ereignis {name!r} ist nicht angemeldet (`register_event`).")
    if not is_enabled(event.module) or _muted.get():
        return
    body = {"id": str(uuid.uuid4()), "event": name, "at": timezone.now().isoformat(), "data": data}
    # Wer gehandelt hat, jetzt - beim Abschluss der Transaktion kann `acting_as` schon vorbei sein.
    # In den Ereignisspeicher, nicht in den Webhook: nach aussen geht wie bisher nur `data`.
    actor = current_actor()
    transaction.on_commit(lambda: (_handle(body), event_log.from_module_event(body, event.module, actor)))


def notify(name: str, data: dict) -> None:
    """
    Wie `emit`, wirft aber nie - fuer Meldungen des Systems (eine Aufgabe scheitert, eine App
    faellt aus), die das Melden selbst nicht aufhalten darf.
    """
    try:
        emit(name, data)
    except Exception:  # noqa: BLE001
        log.exception("Ereignis %s nicht gemeldet", name)


def _handle(body: dict) -> None:
    """Wer Ereignisse im eigenen Prozess empfaengt (`register_event_handler`) - Module, `core.webhooks`."""
    for entry in list(EVENT_HANDLERS):
        if not is_enabled(entry.module):
            continue
        try:
            entry.handler(body)
        except Exception:  # noqa: BLE001 - ein Empfaenger darf das Speichern nie scheitern lassen
            log.exception("Ereignis %s an %s", body.get("event"), entry.module)


# --- Abonnements -----------------------------------------------------------------


def new_secret() -> str:
    return f"whsec_{secrets.token_urlsafe(32)}"


def clean_events(events) -> list[str]:
    """Nur angemeldete Ereignisse, jedes einmal - ein Tippfehler wird laut, nicht still."""
    if not isinstance(events, (list, tuple)):
        raise ValueError(tr("`events` ist eine Liste von Ereignisnamen."))
    names = list(dict.fromkeys(str(name) for name in events))
    unknown = [name for name in names if name not in EVENTS]
    if unknown:
        raise ValueError(tr("Unbekannte Ereignisse: {unknown}", unknown=', '.join(unknown)))
    return names


def subscribe(url: str, events, *, label: str, module: str = "", secret: str = "", created_by=None) -> Webhook:
    """Ein Abonnement anlegen - fuer Module wie Automationen, die es selbst verwalten."""
    return Webhook.objects.create(
        label=(label or "Webhook")[:100], url=check_url(url), secret=secret or new_secret(),
        events=clean_events(events), module=module, created_by=created_by,
    )


def unsubscribe(webhook_id) -> None:
    Webhook.objects.filter(pk=webhook_id).delete()


def set_enabled(webhook: Webhook, enabled: bool) -> Webhook:
    webhook.enabled = bool(enabled)
    if webhook.enabled:
        webhook.failures = 0
        webhook.disabled_reason = ""
    webhook.save(update_fields=["enabled", "failures", "disabled_reason"])
    return webhook
