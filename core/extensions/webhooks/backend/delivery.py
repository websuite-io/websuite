"""
Webhooks zustellen - die Core-Erweiterung `core.webhooks`.

Die Ereignisse sendet der Core (`platform/events.py`); diese Erweiterung empfaengt jedes wie ein
Modul (`register_event_handler`) und stellt es zu:

1. Je passendem Abonnement (`Webhook`) eine Zeile in der Warteschlange (`WebhookDelivery`).
2. Die Aufgabe `core.webhooks` (Dienst `run_schedules`, jede Minute) stellt zu: `POST` mit dem
   Rumpf als JSON, unterschrieben mit dem Geheimnis des Abonnements. Eine langsame Gegenseite
   bremst so nie jemanden, der gerade speichert.

Die Unterschrift: `X-Modulstack-Signature: sha256=<HMAC-SHA256 ueber "<zeit>.<rumpf>">`, dazu
`X-Modulstack-Timestamp: <zeit>` (Sekunden seit 1970) und `X-Modulstack-Event`.

Scheitert eine Zustellung (Netz, 408, 429, 5xx), folgt der naechste Versuch nach `BACKOFF`;
nach dem letzten gilt sie als gescheitert - ebenso sofort bei jedem anderen Status ab 400.
Nach `MAX_FAILURES` gescheiterten Zustellungen in Folge schaltet sich das Abonnement ab.

Aus heisst aus: kein Ereignis kommt mehr in die Warteschlange, die Aufgabe ruht, `/api/webhooks`
antwortet mit 404. Die Abonnements bleiben (Tabellen im Core) und laufen weiter, wenn sie wieder an ist.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import time
import uuid
from datetime import timedelta

from django.utils import timezone

from core.backend.outbound import OutboundError, request
from core.backend.platform.models import Webhook, WebhookDelivery
from core.backend.registry.state import is_enabled

log = logging.getLogger(__name__)

#: Minuten bis zum 2., 3. … Versuch - zusammen knapp 21 Stunden, der letzte Versuch nach etwa einem Tag.
BACKOFF = (1, 5, 30, 120, 360, 720, 240)
#: Gescheiterte Zustellungen in Folge, nach denen ein Abonnement sich abschaltet.
MAX_FAILURES = 50
#: Wie viele Zustellungen ein Lauf der Aufgabe hoechstens versucht.
BATCH = 200
#: Wie lange das Protokoll bleibt.
KEEP_DONE = timedelta(days=7)
KEEP_FAILED = timedelta(days=30)
#: Ein Status, bei dem ein zweiter Versuch Aussicht hat.
RETRY_STATUS = frozenset({408, 429})
#: Das Ereignis, das „Testereignis senden“ schickt - nicht angemeldet, nie von `emit`.
TEST_EVENT = "core.webhook.test"


# --- In die Warteschlange ------------------------------------------------------------


def enqueue(body: dict) -> int:
    """Der Empfaenger jedes Ereignisses: je passendem Abonnement eine Zustellung - Fehler hier halten das Speichern nie auf."""
    try:
        # Das Abonnement eines abgeschalteten Moduls (Automationen) ruht mit ihm.
        hooks = [hook for hook in Webhook.objects.filter(enabled=True)
                 if body["event"] in (hook.events or []) and (not hook.module or is_enabled(hook.module))]
        now = timezone.now()
        WebhookDelivery.objects.bulk_create(
            WebhookDelivery(webhook=hook, event_id=body["id"], event=body["event"], payload=body, next_attempt_at=now)
            for hook in hooks
        )
        return len(hooks)
    except Exception:  # noqa: BLE001 - ein Ereignis darf nie das Speichern im Modul scheitern lassen
        log.exception("Ereignis %s nicht in die Warteschlange", body.get("event"))
        return 0

# --- Zustellen -------------------------------------------------------------------


def sign(secret: str, timestamp: int, body: bytes) -> str:
    digest = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def deliver(delivery: WebhookDelivery) -> bool:
    """Ein Versuch. `True`, wenn die Gegenseite mit 2xx antwortet."""
    hook = delivery.webhook
    body = json.dumps(delivery.payload, ensure_ascii=False, separators=(",", ":")).encode()
    timestamp = int(time.time())
    headers = {
        "Content-Type": "application/json",
        "X-Modulstack-Event": delivery.event,
        "X-Modulstack-Delivery": str(delivery.id),
        "X-Modulstack-Timestamp": str(timestamp),
        "X-Modulstack-Signature": sign(hook.secret, timestamp, body),
    }
    delivery.attempts += 1
    status, error = None, ""
    try:
        response = request("POST", hook.url, purpose="core.webhooks", headers=headers, content=body,
                           retry=False, raise_for_status=False, timeout=10)
        status = response.status_code
        if status >= 300:
            error = f"Antwort {status}"
    except OutboundError as exc:
        error = str(exc) or "nicht erreichbar"

    now = timezone.now()
    ok = status is not None and 200 <= status < 300
    retry = not ok and (status is None or status >= 500 or status in RETRY_STATUS)
    delivery.last_status, delivery.last_error = status, error[:300]
    if ok:
        delivery.state, delivery.finished_at = WebhookDelivery.DONE, now
    elif retry and delivery.attempts <= len(BACKOFF):
        delivery.next_attempt_at = now + timedelta(minutes=BACKOFF[delivery.attempts - 1])
    else:
        delivery.state, delivery.finished_at = WebhookDelivery.FAILED, now
    delivery.save()

    if delivery.event != TEST_EVENT:
        _note(hook, ok, final=delivery.state != WebhookDelivery.PENDING)
    return ok


def _note(hook: Webhook, ok: bool, *, final: bool) -> None:
    """Stand am Abonnement - und abschalten, wenn es zu oft hintereinander scheitert."""
    hook.last_delivery_at, hook.last_delivery_ok = timezone.now(), ok
    if ok:
        hook.failures = 0
    elif final:
        hook.failures += 1
        if hook.failures >= MAX_FAILURES and hook.enabled:
            hook.enabled = False
            hook.disabled_reason = f"Abgeschaltet nach {hook.failures} gescheiterten Zustellungen in Folge."
            log.warning("Webhook %s abgeschaltet: %s", hook.pk, hook.disabled_reason)
    hook.save(update_fields=["last_delivery_at", "last_delivery_ok", "failures", "enabled", "disabled_reason"])


def run() -> str:
    """Die Aufgabe `core.webhooks`: faellige Zustellungen versuchen, altes Protokoll loeschen."""
    now = timezone.now()
    due = list(
        WebhookDelivery.objects.select_related("webhook")
        .filter(state=WebhookDelivery.PENDING, next_attempt_at__lte=now, webhook__enabled=True)
        .order_by("next_attempt_at")[:BATCH]
    )
    sent = sum(1 for delivery in due if deliver(delivery))
    WebhookDelivery.objects.filter(state=WebhookDelivery.DONE, created_at__lt=now - KEEP_DONE).delete()
    WebhookDelivery.objects.filter(state=WebhookDelivery.FAILED, created_at__lt=now - KEEP_FAILED).delete()
    waiting = WebhookDelivery.objects.filter(state=WebhookDelivery.PENDING).count()
    if not due:
        return f"Nichts fällig, {waiting} warten." if waiting else "Nichts fällig."
    return f"{sent} von {len(due)} zugestellt, {waiting} warten."


def interval() -> int:
    """Jede Minute, solange es ein eingeschaltetes Abonnement gibt."""
    try:
        return 1 if Webhook.objects.filter(enabled=True).exists() else 0
    except Exception:  # Tabelle noch nicht angelegt (vor der ersten Migration)
        return 0


def send_test(hook: Webhook) -> WebhookDelivery:
    """„Testereignis senden“ - sofort, nicht ueber die Warteschlange."""
    body = {"id": str(uuid.uuid4()), "event": TEST_EVENT, "at": timezone.now().isoformat(),
            "data": {"webhook": str(hook.pk), "label": hook.label}}
    delivery = WebhookDelivery.objects.create(webhook=hook, event_id=body["id"], event=TEST_EVENT, payload=body,
                                              next_attempt_at=timezone.now())
    delivery.attempts = len(BACKOFF)  # kein Wiederholen: das Ergebnis zeigt sich gleich
    deliver(delivery)
    return delivery


def resend(delivery: WebhookDelivery) -> WebhookDelivery:
    """Dasselbe Ereignis noch einmal, als neue Zustellung (gleiche `id` im Rumpf)."""
    return WebhookDelivery.objects.create(webhook=delivery.webhook, event_id=delivery.event_id, event=delivery.event,
                                          payload=delivery.payload, next_attempt_at=timezone.now())
