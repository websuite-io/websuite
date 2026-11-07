"""
`/api/webhooks` - Einstellungen → Verbindungen → Webhooks (Core-Erweiterung `core.webhooks`).

- `GET|POST /api/webhooks`, `PUT|DELETE /api/webhooks/{id}` - Abonnements.
- `GET /api/webhooks/{id}/deliveries` - die letzten Zustellungen.
- `POST /api/webhooks/{id}/test` - ein Testereignis, sofort.
- `POST /api/webhooks/deliveries/{id}/resend` - eine Zustellung noch einmal.

Alles nur fuer Administratoren und nur mit Sitzung, nicht mit Schluessel (`SESSION_ONLY`): ein
Abonnement leitet alle Ereignisse dauerhaft ab - mit einem erbeuteten Schluessel bliebe es auch
nach dessen Widerruf bestehen. Module (Automationen) legen ihre Abonnements in Python an. Das Geheimnis kommt nur beim Anlegen und beim Erneuern
zurueck. Ein Abonnement, das ein Modul angelegt hat, aendert nur das Modul; hier laesst es sich
ein- und ausschalten.
"""

from ninja import Body, Router
from ninja.errors import HttpError

from core.backend.accounts.reauth import require_recent_login
from core.backend.platform import events
from core.backend.platform.events_api import event_info
from core.backend.platform.models import Webhook, WebhookDelivery

from . import delivery as delivery_queue
from core.backend.i18n import tr

router = Router()


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Webhooks verwaltet nur ein Administrator."))


def webhook_info(hook: Webhook, *, secret: bool = False) -> dict:
    out = {
        "id": str(hook.id),
        "label": hook.label,
        "url": hook.url,
        "events": hook.events,
        "enabled": hook.enabled,
        "module": hook.module,
        "failures": hook.failures,
        "disabled_reason": hook.disabled_reason,
        "last_delivery_at": hook.last_delivery_at.isoformat() if hook.last_delivery_at else None,
        "last_delivery_ok": hook.last_delivery_ok,
        "pending": hook.deliveries.filter(state=WebhookDelivery.PENDING).count(),
        "created_at": hook.created_at.isoformat(),
    }
    if secret:
        out["secret"] = hook.secret
    return out


def delivery_info(delivery: WebhookDelivery) -> dict:
    return {
        "id": str(delivery.id),
        "event_id": str(delivery.event_id),
        "event": delivery.event,
        "state": delivery.state,
        "attempts": delivery.attempts,
        "last_status": delivery.last_status,
        "last_error": delivery.last_error,
        "created_at": delivery.created_at.isoformat(),
        "next_attempt_at": delivery.next_attempt_at.isoformat(),
        "finished_at": delivery.finished_at.isoformat() if delivery.finished_at else None,
        "payload": delivery.payload,
    }


def find(webhook_id: str) -> Webhook:
    try:
        hook = Webhook.objects.filter(pk=webhook_id).first()
    except Exception:  # keine gueltige UUID
        hook = None
    if hook is None:
        raise HttpError(404, tr("Diesen Webhook gibt es nicht."))
    return hook


def owned_by_module(hook: Webhook) -> None:
    if hook.module:
        raise HttpError(409, tr("Diesen Webhook verwaltet das Modul {module}.", module=repr(hook.module)))


def overview() -> dict:
    return {"webhooks": [webhook_info(hook) for hook in Webhook.objects.all()],
            "events": [event_info(event) for event in events.available_events()]}


@router.get("")
def list_webhooks(request):
    require_admin(request)
    return overview()


def _fields(body: dict, hook: Webhook | None = None) -> dict:
    values = {}
    try:
        if "url" in body or hook is None:
            values["url"] = events.check_url(str(body.get("url") or ""))
        if "events" in body or hook is None:
            values["events"] = events.clean_events(body.get("events") or [])
    except ValueError as error:
        raise HttpError(400, str(error)) from error
    if "label" in body or hook is None:
        values["label"] = (str(body.get("label") or "").strip() or "Webhook")[:100]
    return values


@router.post("")
def create_webhook(request, body: dict = Body(...)):
    require_admin(request)
    require_recent_login(request)
    hook = Webhook.objects.create(**_fields(body), secret=events.new_secret(), created_by=request.user,
                                  enabled=bool(body.get("enabled", True)))
    return {**overview(), "created": webhook_info(hook, secret=True)}


@router.put("/{webhook_id}")
def update_webhook(request, webhook_id: str, body: dict = Body(...)):
    require_admin(request)
    hook = find(webhook_id)
    if "enabled" in body:
        events.set_enabled(hook, bool(body["enabled"]))
    changes = {key: value for key, value in body.items() if key != "enabled"}
    if changes:
        require_recent_login(request)
        owned_by_module(hook)
        for key, value in _fields(changes, hook).items():
            setattr(hook, key, value)
        hook.save()
    return overview()


@router.post("/{webhook_id}/secret")
def renew_secret(request, webhook_id: str):
    require_admin(request)
    require_recent_login(request)
    hook = find(webhook_id)
    owned_by_module(hook)
    hook.secret = events.new_secret()
    hook.save(update_fields=["secret"])
    return webhook_info(hook, secret=True)


@router.delete("/{webhook_id}")
def delete_webhook(request, webhook_id: str):
    require_admin(request)
    hook = find(webhook_id)
    owned_by_module(hook)
    hook.delete()
    return overview()


@router.get("/{webhook_id}/deliveries")
def list_deliveries(request, webhook_id: str):
    require_admin(request)
    hook = find(webhook_id)
    return {"deliveries": [delivery_info(d) for d in hook.deliveries.all()[:50]]}


@router.post("/{webhook_id}/test")
def test_webhook(request, webhook_id: str):
    require_admin(request)
    return delivery_info(delivery_queue.send_test(find(webhook_id)))


@router.post("/deliveries/{delivery_id}/resend")
def resend_delivery(request, delivery_id: str):
    require_admin(request)
    try:
        delivery = WebhookDelivery.objects.select_related("webhook").filter(pk=delivery_id).first()
    except Exception:
        delivery = None
    if delivery is None:
        raise HttpError(404, tr("Diese Zustellung gibt es nicht."))
    return delivery_info(delivery_queue.resend(delivery))
