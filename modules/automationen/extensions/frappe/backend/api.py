"""
`/api/automationen/frappe` - die Ausloeser aus Frappe und die Meta-Daten fuer Formulare. Nur fuer
Administratoren.

- `GET /settings` - gewaehlte Ausloeser mit Stand, moegliche Ereignisse (Token und Geheimnis nie).
- `PUT /settings` `{triggers: [{doctype, event}]}` - Auswahl uebernehmen und die Webhooks in Frappe
  nachziehen (frische Anmeldung: legt drueben Webhooks mit unserem Geheimnis an).
- `POST /sync` - die Webhooks nur nachziehen.
- `POST /secret` - Token und Geheimnis neu wuerfeln und die Webhooks drueben nachziehen (frische
  Anmeldung) - falls das Geheimnis in falsche Haende kam.
- `GET /status` - was drueben wirklich steht (angelegt / fehlt).
- `GET /meta/doctypes`, `GET /meta/fields?doctype=…` - Auswahlen fuer die Oberflaeche, zwischengespeichert.
- `POST /hook/{token}/{event}` - **oeffentlich, ohne CSRF** (`webhook=True`): der Webhook aus Frappe.
  Token in der Adresse, Signatur `X-Frappe-Webhook-Signature` ueber den Rumpf, Bremse je Token;
  daraus ein Ereignis `frappe.<doctype>.<ereignis>` (`triggers.py`).
"""

from __future__ import annotations

import json
from datetime import timedelta

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.accounts.throttle import too_often
from core.backend.i18n import tr
from core.backend.platform.access import public_url
from core.backend.registry.state import is_enabled
from modules.automationen.public import ProviderError
from modules.frappe.public import FrappeError

from . import frappe_api, triggers
from .actions import blocked
from .models import FrappeAutomationSettings
from .provider import MODULE

router = Router(auth=django_auth)
hook_router = Router(auth=None)
#: So viele Anfragen je Token und Minute - mehr schickt kein Frappe im Betrieb, ein Fluter schon.
HOOK_LIMIT, HOOK_WINDOW = 600, timedelta(minutes=1)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Das richtet nur ein Administrator ein."))


def settings_info(settings: FrappeAutomationSettings, request) -> dict:
    return {
        "configured": _configured(),
        "events": list(triggers.DOC_EVENTS),
        "triggers": [{"doctype": t.get("doctype", ""), "event": t.get("event", ""), "webhook": t.get("webhook", ""),
                      "state": t.get("state", ""), "error": t.get("error", ""),
                      "event_name": triggers.event_name(t.get("doctype", ""), t.get("event", "")),
                      "fields": list(t.get("fields") or [])}
                     for t in settings.triggers or []],
        "synced_at": settings.synced_at.isoformat() if settings.synced_at else None,
        "last_error": settings.last_error,
    }


def _configured() -> bool:
    try:
        frappe_api.client()
    except ProviderError:
        return False
    return True


def _error(error: Exception) -> HttpError:
    return HttpError(502, str(error))


@router.get("/settings")
def get_settings(request):
    require_admin(request)
    settings = FrappeAutomationSettings.load()
    triggers.ensure_events(settings)
    return settings_info(settings, request)


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    require_admin(request)
    require_recent_login(request)
    settings = FrappeAutomationSettings.load()
    try:
        settings = triggers.choose(settings, body.get("triggers") or [], public_url(request))
    except ProviderError as error:
        raise _error(error) from error
    return settings_info(settings, request)


@router.post("/sync")
def sync(request):
    require_admin(request)
    require_recent_login(request)
    try:
        settings = triggers.sync(FrappeAutomationSettings.load(), public_url(request))
    except ProviderError as error:
        raise _error(error) from error
    return settings_info(settings, request)


@router.post("/secret")
def new_secret(request):
    require_admin(request)
    require_recent_login(request)
    try:
        settings = triggers.renew(FrappeAutomationSettings.load(), public_url(request))
    except ProviderError as error:
        raise _error(error) from error
    return settings_info(settings, request)


@router.get("/status")
def status(request):
    require_admin(request)
    return triggers.status(FrappeAutomationSettings.load())


@router.get("/meta/doctypes")
def meta_doctypes(request):
    require_admin(request)
    try:
        rows = frappe_api.doctypes(frappe_api.client())
    except (ProviderError, FrappeError) as error:
        raise _error(error) from error
    return {"options": [{"value": d["name"], "label": d["name"], "detail": d["module"],
                         "submittable": d["is_submittable"]} for d in rows if not blocked(d["name"])]}


@router.get("/meta/fields")
def meta_fields(request, doctype: str = ""):
    require_admin(request)
    if not doctype.strip():
        return {"options": []}
    try:
        rows = frappe_api.fields(frappe_api.client(), doctype.strip()[:140])
    except (ProviderError, FrappeError) as error:
        raise _error(error) from error
    return {"options": [{"value": f["fieldname"], "label": f["label"], "detail": f["fieldtype"], "required": f["reqd"]}
                        for f in rows]}


# --- Der Webhook aus Frappe --------------------------------------------------------------


@hook_router.post("/{token}/{event}")
def hook(request, token: str, event: str):
    if not is_enabled(MODULE) or not token or len(token) > 64:
        raise HttpError(404, tr("Unbekannte Adresse."))
    settings = FrappeAutomationSettings.objects.filter(token=token).first()
    if settings is None or event not in triggers.DOC_EVENTS:
        raise HttpError(404, tr("Unbekannte Adresse."))
    # Erst die Bremse, dann die Signatur: auch falsche Signaturen zaehlen.
    if too_often(f"automationen.frappe:{token}", HOOK_LIMIT, HOOK_WINDOW):
        raise HttpError(429, tr("Zu viele Anfragen."))
    body = request.body
    if len(body) > triggers.MAX_BODY:
        raise HttpError(413, tr("Die Anfrage ist zu gross."))
    if not triggers.signature_ok(settings.secret, body, request.headers.get("X-Frappe-Webhook-Signature", "")):
        raise HttpError(401, tr("Die Signatur passt nicht – stimmt das Geheimnis des Webhooks in Frappe?"))
    try:
        payload = json.loads(body or b"{}")
    except ValueError:
        raise HttpError(400, tr("Die Anfrage ist kein JSON.")) from None
    if not isinstance(payload, dict):
        raise HttpError(400, tr("Die Anfrage ist kein JSON-Objekt."))
    name = triggers.receive(settings, event, payload)
    if not name:
        raise HttpError(404, tr("Dieses Ereignis ist nicht gewählt."))
    return {"ok": True, "event": name}
