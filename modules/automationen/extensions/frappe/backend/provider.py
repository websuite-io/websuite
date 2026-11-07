"""
Frappe als Programm fuer Automationen - was `public/Provider` von ihm will.

Anders als n8n fuehrt Frappe keine Workflows der WebSuite aus. Die Vorlagen dieser Erweiterung
sind darum **eigene Regeln** (`extra={"rules": True}`): `vorlage.json` wie bei n8n, daneben
`regel.json` mit dem Rumpf der Regel (wie `POST /api/automationen/rules`). Braucht eine Vorlage ein
Ereignis aus Frappe (`frappe_triggers` in `vorlage.json`), legt das Einspielen den Webhook drueben
an. Die Liste zeigt dazu, was in Frappe selbst laeuft (`listing.py`).
"""

from __future__ import annotations

import json
from pathlib import Path

from core.backend.i18n import tr
from modules.automationen.public import (
    Context, Installed, Provider, ProviderError, RuleError, Template, add_rule, remove_rule, rule_runs,
    set_rule_enabled,
)
from modules.frappe.public import NotConfigured, frappe_client

from . import frappe_api, listing, triggers

MODULE = "automationen.frappe"
TEMPLATES = Path(__file__).resolve().parent.parent / "vorlagen"


def ready() -> bool:
    try:
        frappe_client(purpose=MODULE)
    except NotConfigured:
        return False
    try:
        triggers.ensure_events()
    except Exception:  # noqa: BLE001 - die Liste darf nicht an den Ereignissen scheitern
        pass
    return True


def _read(template: Template, name: str) -> dict:
    path = template.folder / name
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ProviderError(tr("Die Vorlage {name} ist unlesbar.", name=template.id)) from error


#: Steht in `regel.json` fuer die Mail-Adresse dessen, der einspielt - beim Einspielen ersetzt, danach
#: aendert man sie in der Regel.
INSTALLER_EMAIL = "{installer_email}"


def _fill(value, email: str):
    if isinstance(value, dict):
        return {key: _fill(item, email) for key, item in value.items()}
    if isinstance(value, list):
        return [_fill(item, email) for item in value]
    return value.replace(INSTALLER_EMAIL, email) if isinstance(value, str) else value


def install(template: Template, ctx: Context) -> Installed:
    for pair in _read(template, "vorlage.json").get("frappe_triggers") or []:
        if isinstance(pair, dict):
            triggers.ensure_trigger(str(pair.get("doctype") or ""), str(pair.get("event") or ""), ctx.base_url)
    email = str(getattr(ctx.user, "email", "") or "")
    spec = {**_fill(_read(template, "regel.json"), email), "name": template.name.removeprefix("WebSuite: ")[:100]}
    try:
        rule_id = add_rule(spec, created_by=ctx.user)
    except RuleError as error:
        raise ProviderError(str(error)) from error
    return Installed(remote_id=str(rule_id), webhook_url="", checksum="", active=True)


def set_active(remote_id: str, active: bool) -> None:
    try:
        set_rule_enabled(remote_id, active)
    except (RuleError, ValueError) as error:
        raise ProviderError(str(error)) from error


def remove(remote_id: str) -> None:
    try:
        remove_rule(remote_id)
    except ValueError:
        pass


def runs(remote_id: str, limit: int = 10) -> list[dict]:
    try:
        return rule_runs(remote_id, limit)
    except ValueError:
        return []


def edit_url(remote_id: str) -> str:
    return ""


PROVIDER = Provider(name="frappe", label="automationen.frappe.label", templates=TEMPLATES, ready=ready,
                    install=install, set_active=set_active, remove=remove, edit_url=edit_url, module=MODULE,
                    runs=runs, external=listing.external, set_external_enabled=listing.set_enabled,
                    extra={"rules": True})
