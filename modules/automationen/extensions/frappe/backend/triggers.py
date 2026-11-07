"""
Frappe als Ausloeser: Webhooks in Frappe, Ereignisse hier.

Der Administrator waehlt DocTypes und Ereignisse (`after_insert`, `on_update`, `on_submit`,
`on_cancel`, `on_trash`). Fuer jedes Paar legt `sync` in Frappe ein Dokument `Webhook` an -
erkannt am Namen „WebSuite: <DocType> <Ereignis>“ und am Token in `request_url`, deshalb
idempotent: was fehlt, kommt dazu, was sich aendert, wird nachgezogen, was abgewaehlt ist, geht.

Frappe 16.53 (`frappe/integrations/doctype/webhook/webhook.py`, geprueft 26.10.2026) schickt den
Rumpf als `frappe.as_json(data)` (JSON, sortierte Schluessel, Einzug 1) und signiert bei
`enable_security` **genau diesen Text**: `X-Frappe-Webhook-Signature` =
base64(HMAC-SHA256(webhook_secret, rumpf)). `data` sind die Felder aus `webhook_data`
(`fieldname` → `key`), bei `request_structure` „Form URL-Encoded“ wie „JSON“ - der Rumpf ist in
beiden Faellen JSON. Welches Ereignis es war, steht nicht im Rumpf; es steht in unserer Adresse.

Hier wird daraus `frappe.<doctype>.<ereignis>` (`frappe.sales_invoice.on_submit`) im
Ereignisspeicher und fuer die Regeln - angemeldet unter dem Modul `frappe`, dessen Verbindung die
Daten liefert; der Empfang selbst gehoert der Erweiterung (Router mit `module=automationen.frappe`).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import re
from pathlib import Path

from django.conf import settings as django_settings
from django.utils import timezone

from core.backend.i18n import tr
from core.backend.platform import events
from core.backend.registry import EVENTS, RegistryError, register_event
from modules.automationen.public import ProviderError
from modules.frappe.public import FrappeError

from . import frappe_api
from .models import FrappeAutomationSettings

log = logging.getLogger(__name__)

#: Die Ereignisse, die Frappe als Webhook kennt und die hier etwas bedeuten (`on_change` feuert
#: zu oft, `workflow_transition` nur mit Workflow).
DOC_EVENTS = ("after_insert", "on_update", "on_submit", "on_cancel", "on_trash")
#: Nur fuer buchbare DocTypes - Frappe lehnt sie sonst ab (`validate_docevent`).
SUBMIT_EVENTS = ("on_submit", "on_cancel")
EVENT_MODULE = "frappe"
WEBHOOK_PREFIX = "WebSuite: "
HOOK_PATH = "/api/automationen/frappe/hook"
MAX_BODY = 256_000
MAX_TEXT = 1000
CACHE_FILE = "automationen_frappe_events.json"
_SLUG = re.compile(r"[^a-z0-9]+")


def slug(doctype: str) -> str:
    """`Sales Invoice` → `sales_invoice`, `HD Ticket` → `hd_ticket`."""
    return _SLUG.sub("_", doctype.strip().lower()).strip("_")


def event_name(doctype: str, event: str) -> str:
    return f"{EVENT_MODULE}.{slug(doctype)}.{event}"


def hook_url(base_url: str, token: str, event: str) -> str:
    return f"{base_url.rstrip('/')}{HOOK_PATH}/{token}/{event}"


# --- Ereignisse anmelden -----------------------------------------------------------------


def example_for(doctype: str, fields: list[str]) -> dict:
    example = {"id": "", "name": "", "doctype": doctype, "docstatus": "0"}
    for field in fields:
        example.setdefault(field, "")
    return example


def register_trigger_event(doctype: str, event: str, fields: list[str]) -> str:
    name = event_name(doctype, event)
    if name not in EVENTS:
        try:
            register_event(name, label=f"Frappe · {doctype} · {event}", module=EVENT_MODULE,
                           example=example_for(doctype, fields))
        except RegistryError:
            log.warning("Ereignis %s nicht angemeldet", name)
    return name


def ensure_events(settings: FrappeAutomationSettings | None = None) -> None:
    """Jedes gewaehlte Paar als Ereignis - aus der Datenbank; schadlos, wenn schon angemeldet."""
    settings = settings or FrappeAutomationSettings.load()
    for trigger in settings.triggers or []:
        register_trigger_event(str(trigger.get("doctype") or ""), str(trigger.get("event") or ""),
                               list(trigger.get("fields") or []))


def _cache_path() -> Path:
    return Path(django_settings.DATA_DIR) / CACHE_FILE


def write_cache(settings: FrappeAutomationSettings) -> None:
    """Die Paare in den Datenordner - `ready()` liest sie beim naechsten Start, ohne Datenbank."""
    try:
        _cache_path().write_text(json.dumps([{"doctype": t.get("doctype"), "event": t.get("event"),
                                              "fields": t.get("fields") or []} for t in settings.triggers or []]),
                                 encoding="utf-8")
    except OSError:
        log.exception("Ereignisse aus Frappe nicht gemerkt")


def register_cached_events() -> None:
    try:
        path = _cache_path()
        rows = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else []
    except (OSError, ValueError):
        return
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict) or not row.get("doctype"):
            continue
        if row.get("event") in DOC_EVENTS and slug(str(row["doctype"])):
            register_trigger_event(str(row["doctype"]), str(row["event"]), [str(f) for f in row.get("fields") or []])


# --- Die Auswahl pruefen ------------------------------------------------------------------


def clean_triggers(raw) -> list[dict]:
    """`[{doctype, event}]` aus dem Formular - ohne Doppelte, nur bekannte Ereignisse."""
    if not isinstance(raw, list):
        raise ProviderError(tr("Die Auslöser sind eine Liste."))
    seen, out = set(), []
    for item in raw:
        if not isinstance(item, dict):
            continue
        doctype, event = str(item.get("doctype") or "").strip()[:140], str(item.get("event") or "")
        if not doctype or not slug(doctype):
            continue
        if event not in DOC_EVENTS:
            raise ProviderError(tr("Unbekanntes Ereignis {event}.", event=repr(event)))
        if (doctype, event) in seen:
            continue
        seen.add((doctype, event))
        out.append({"doctype": doctype, "event": event})
    return out


def _merge(old: list[dict], new: list[dict]) -> list[dict]:
    """Die neue Auswahl, mit Feldern und Stand aus der alten, wo das Paar schon da war."""
    known = {(t.get("doctype"), t.get("event")): t for t in old or []}
    return [{**known.get((t["doctype"], t["event"]), {}), **t} for t in new]


# --- Webhooks in Frappe nachziehen -----------------------------------------------------------


def webhook_name(doctype: str, event: str) -> str:
    return f"{WEBHOOK_PREFIX}{doctype} {event}"[:140]


def _spec(settings: FrappeAutomationSettings, base_url: str, doctype: str, event: str, fields: list[str]) -> dict:
    return {
        "webhook_doctype": doctype, "webhook_docevent": event, "enabled": 1,
        "request_url": hook_url(base_url, settings.token, event), "request_method": "POST",
        "request_structure": "Form URL-Encoded", "timeout": 10,
        "enable_security": 1, "webhook_secret": settings.secret,
        "webhook_data": [{"fieldname": f, "key": f} for f in fields],
        "webhook_headers": [{"key": "X-WebSuite-Event", "value": event_name(doctype, event)}],
    }


def mine(api, token: str) -> list[dict]:
    """Unsere Webhooks drueben - am Token in der Adresse erkannt."""
    return api.list("Webhook", fields=("name", "webhook_doctype", "webhook_docevent", "request_url", "enabled"),
                    filters=[["request_url", "like", f"%{HOOK_PATH}/{token}/%"]])


def sync(settings: FrappeAutomationSettings, base_url: str, *, previous_token: str = "") -> FrappeAutomationSettings:
    """
    Fuer jedes gewaehlte Paar einen Webhook in Frappe - anlegen oder nachziehen -, die
    abgewaehlten loeschen. Der Stand je Paar steht danach an ihm (`state`: ok, error).
    `previous_token`: nach `renew` die Webhooks mit dem alten Token mitnehmen (umschreiben statt doppelt).
    """
    api = frappe_api.client()
    try:
        found = mine(api, previous_token) if previous_token else []
        found += mine(api, settings.token)
        existing = {(w.get("webhook_doctype"), w.get("webhook_docevent")): w for w in found}
    except FrappeError as error:
        settings.last_error = str(error)[:500]
        settings.save(update_fields=["last_error"])
        raise ProviderError(str(error)) from error
    for trigger in settings.triggers:
        doctype, event = trigger["doctype"], trigger["event"]
        try:
            if event in SUBMIT_EVENTS and frappe_api.is_submittable(api, doctype) is False:
                raise ProviderError(tr("{doctype} ist nicht buchbar – {event} gibt es dort nicht.", doctype=doctype,
                                       event=event))
            fields = [*STANDARD, *(f["fieldname"] for f in frappe_api.fields(api, doctype)
                                   if f["fieldname"] not in STANDARD)]
            spec = _spec(settings, base_url, doctype, event, fields)
            found = existing.pop((doctype, event), None)
            if found is None:
                api.insert("Webhook", {"name": webhook_name(doctype, event), **spec})
                trigger["webhook"] = webhook_name(doctype, event)
            else:
                api.update("Webhook", str(found["name"]), spec)
                trigger["webhook"] = str(found["name"])
            trigger["fields"], trigger["state"], trigger["error"] = fields, "ok", ""
        except (FrappeError, ProviderError) as error:
            trigger["state"], trigger["error"] = "error", str(error)[:300]
            trigger.setdefault("fields", [])
    for stale in existing.values():
        try:
            api.delete("Webhook", str(stale["name"]))
        except FrappeError as error:
            log.warning("Webhook %s in Frappe nicht entfernt: %s", stale.get("name"), error)
    settings.synced_at, settings.last_error = timezone.now(), ""
    settings.save(update_fields=["triggers", "synced_at", "last_error"])
    ensure_events(settings)
    write_cache(settings)
    return settings


STANDARD = list(frappe_api.STANDARD_FIELDS)


def renew(settings: FrappeAutomationSettings, base_url: str) -> FrappeAutomationSettings:
    """Neues Token und Geheimnis, die Webhooks drueben umgeschrieben - die alte Adresse gilt sofort nicht mehr."""
    previous = settings.token
    settings.renew()
    return sync(settings, base_url, previous_token=previous)


def choose(settings: FrappeAutomationSettings, raw, base_url: str) -> FrappeAutomationSettings:
    """Die Auswahl uebernehmen und die Webhooks nachziehen."""
    settings.triggers = _merge(settings.triggers, clean_triggers(raw))
    settings.save(update_fields=["triggers"])
    return sync(settings, base_url)


def ensure_trigger(doctype: str, event: str, base_url: str) -> None:
    """Ein Paar dazunehmen, falls es fehlt - fuer Vorlagen, die ein Ereignis aus Frappe brauchen."""
    settings = FrappeAutomationSettings.load()
    wanted = {"doctype": doctype, "event": event}
    if any(t.get("doctype") == doctype and t.get("event") == event for t in settings.triggers):
        if event_name(doctype, event) in EVENTS:
            return
    else:
        settings.triggers = _merge(settings.triggers, clean_triggers([*settings.triggers, wanted]))
        settings.save(update_fields=["triggers"])
    sync(settings, base_url)
    trigger = next(t for t in settings.triggers if t.get("doctype") == doctype and t.get("event") == event)
    if trigger.get("state") != "ok":
        raise ProviderError(tr("Der Webhook für {doctype} ({event}) liess sich in Frappe nicht anlegen: {error}",
                               doctype=doctype, event=event, error=trigger.get("error", "")))


def status(settings: FrappeAutomationSettings) -> dict:
    """Was drueben wirklich steht - fuer die Einstellungsseite („angelegt“ / „fehlt“)."""
    try:
        found = mine(frappe_api.client(), settings.token)
    except (FrappeError, ProviderError) as error:
        return {"ok": False, "error": str(error), "webhooks": {}}
    return {"ok": True, "error": "",
            "webhooks": {f"{w.get('webhook_doctype')}{'|'}{w.get('webhook_docevent')}": bool(w.get("enabled"))
                         for w in found}}


# --- Empfang ----------------------------------------------------------------------------


def signature_ok(secret: str, body: bytes, header: str) -> bool:
    expected = base64.b64encode(hmac.new(secret.encode("utf8"), body, hashlib.sha256).digest()).decode()
    return bool(secret) and hmac.compare_digest(expected, (header or "").strip())


def properties(payload: dict, allowed: list[str]) -> dict:
    """Text und Zahlen der erlaubten Felder - nichts Verschachteltes, nichts Riesiges."""
    out = {}
    for key in [*STANDARD, *allowed]:
        if key in out or key not in payload:
            continue
        value = payload[key]
        if isinstance(value, bool) or value is None:
            out[key] = value
        elif isinstance(value, (int, float)):
            out[key] = value
        elif isinstance(value, str):
            out[key] = value[:MAX_TEXT]
    out["id"] = str(payload.get("name") or "")
    return out


def receive(settings: FrappeAutomationSettings, event: str, payload: dict) -> str:
    """Aus dem geprueften Rumpf ein Ereignis - gibt den Namen zurueck oder `""`, wenn nicht gewaehlt."""
    doctype = str(payload.get("doctype") or "")
    trigger = next((t for t in settings.triggers if t.get("doctype") == doctype and t.get("event") == event), None)
    if trigger is None:
        return ""
    name = register_trigger_event(doctype, event, list(trigger.get("fields") or []))
    events.emit(name, properties(payload, list(trigger.get("fields") or [])))
    return name
