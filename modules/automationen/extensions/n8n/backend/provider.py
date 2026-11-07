"""
n8n als Programm fuer Automationen - was `public/Provider` von ihm will.

Einspielen einer Vorlage (`workflow.json` neben `vorlage.json`):

1. Einmal je n8n: den Zugang zur WebSuite anlegen - ein Schluessel der WebSuite als Anmeldung
   „Header Auth“ (`Authorization: Bearer ms_…`), gemerkt in `N8nSettings.credential_id`.
2. Platzhalter ersetzen: `__WEBSUITE_URL__`, `__WEBHOOK_PATH__`, `__CREDENTIAL_ID__`,
   `__CREDENTIAL_NAME__`. Der Pfad des Webhooks ist eine neue UUID - nicht zu erraten.
3. Workflow anlegen, einschalten. n8n (ab 2.x) schaltet keinen Workflow ein, dem ein Zugang fehlt
   (etwa SMTP fuer den Mail-Knoten) - dann bleibt er ausgeschaltet stehen, mit dem Grund; der
   Kunde traegt den Zugang in n8n ein und schaltet in der WebSuite ein.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from pathlib import Path

from core.backend.platform import connections
from modules.automationen.public import Context, Installed, Provider, ProviderError, Template

from .client import Client
from .models import N8nSettings
from core.backend.i18n import tr

TEMPLATES = Path(__file__).resolve().parent.parent / "vorlagen"
CREDENTIAL_NAME = "WebSuite"
KEY_NAME = "n8n (Automationen)"
#: Angehaengt an den Namen einer veraenderten alten Fassung, die nach einem Update stehen bleibt.
RETIRED = " (alte Fassung)"


def _connection():
    settings = N8nSettings.load()
    connection = connections.get(settings.connection_id, "n8n")
    if connection is None:
        raise ProviderError(tr("n8n ist nicht verbunden – unter Automationen → Einstellungen wählen."))
    return settings, connection


def client() -> Client:
    return Client.for_connection(_connection()[1])


def ready() -> bool:
    try:
        _connection()
    except ProviderError:
        return False
    return True


def _credential(api: Client, settings: N8nSettings, ctx: Context) -> str:
    if settings.credential_id:
        return settings.credential_id
    secret = ctx.issue_key(KEY_NAME)
    created = api.create_credential(CREDENTIAL_NAME, "httpHeaderAuth", {"name": "Authorization", "value": f"Bearer {secret}"})
    if not created.get("id"):
        revoke_key(secret[:10])
        raise ProviderError(tr("n8n hat den Zugang zur WebSuite nicht angelegt."))
    settings.credential_id, settings.key_prefix = str(created["id"]), secret[:10]
    settings.save(update_fields=["credential_id", "key_prefix"])
    return settings.credential_id


def revoke_key(prefix: str) -> int:
    """Den Schluessel, den n8n bekam, widerrufen - er gilt sonst weiter, auch ohne n8n."""
    from django.utils import timezone

    from core.backend.platform.models import ApiKey

    if not prefix:
        return 0
    return ApiKey.objects.filter(prefix=prefix, name=KEY_NAME, revoked_at__isnull=True).update(revoked_at=timezone.now())


def _fill(value, values: dict):
    if isinstance(value, str):
        for key, replacement in values.items():
            value = value.replace(key, replacement)
        return value
    if isinstance(value, list):
        return [_fill(item, values) for item in value]
    if isinstance(value, dict):
        return {key: _fill(item, values) for key, item in value.items()}
    return value


def workflow_for(template: Template, *, base_url: str, credential_id: str, path: str) -> dict:
    raw = json.loads((template.folder / "workflow.json").read_text(encoding="utf-8"))
    filled = _fill(raw, {"__WEBSUITE_URL__": base_url.rstrip("/"), "__WEBHOOK_PATH__": path,
                         "__CREDENTIAL_ID__": credential_id, "__CREDENTIAL_NAME__": CREDENTIAL_NAME})
    return {"name": template.name, "nodes": filled.get("nodes", []), "connections": filled.get("connections", {}),
            "settings": filled.get("settings") or {"executionOrder": "v1"}}


#: Was an einem Knoten zaehlt. Nicht: `position` (verschoben ist nicht geaendert), `id`,
#: `webhookId` - die setzt n8n selbst -, und `credentials`: einen Zugang eintragen (SMTP) ist
#: Einrichtung, keine Aenderung; er wird bei einem Update uebernommen (`_carry_credentials`).
NODE_KEYS = ("name", "type", "typeVersion", "parameters", "disabled")


def checksum(workflow: dict) -> str:
    """Pruefsumme dessen, was der Workflow tut - gleich, solange niemand ihn in n8n aendert."""
    nodes = sorted(({key: node[key] for key in NODE_KEYS if key in node} for node in workflow.get("nodes", [])),
                   key=lambda node: node.get("name", ""))
    stable = json.dumps({"nodes": nodes, "connections": workflow.get("connections", {})}, sort_keys=True)
    return hashlib.sha256(stable.encode()).hexdigest()


def install(template: Template, ctx: Context) -> Installed:
    settings, connection = _connection()
    api = Client.for_connection(connection)
    path = str(uuid.uuid4())
    workflow = workflow_for(template, base_url=ctx.base_url, credential_id=_credential(api, settings, ctx), path=path)
    created = api.create_workflow(workflow)
    remote_id = str(created.get("id") or "")
    if not remote_id:
        raise ProviderError(tr("n8n hat den Workflow nicht angelegt."))
    active, problem = _activate(api, remote_id)
    webhook_url = f"{connection.url.rstrip('/')}/webhook/{path}" if template.events else ""
    return Installed(remote_id=remote_id, webhook_url=webhook_url, checksum=checksum(workflow), active=active,
                     problem=problem)


def _activate(api: Client, remote_id: str) -> tuple[bool, str]:
    try:
        api.activate(remote_id)
    except ProviderError as error:
        return False, str(error)
    return True, ""


def _webhook_path(workflow: dict) -> str:
    for node in workflow.get("nodes", []):
        if node.get("type") == "n8n-nodes-base.webhook":
            return str((node.get("parameters") or {}).get("path") or "")
    return ""


def _carry_credentials(workflow: dict, old: dict) -> dict:
    """Zugaenge der alten Fassung in die neue - Knoten fuer Knoten, nach Name und Typ."""
    found = {(n.get("name"), n.get("type")): n.get("credentials") for n in old.get("nodes", []) if n.get("credentials")}
    for node in workflow["nodes"]:
        carried = found.get((node.get("name"), node.get("type")))
        if carried:
            node["credentials"] = {**carried, **(node.get("credentials") or {})}
    return workflow


def fingerprint(remote_id: str) -> str:
    return checksum(client().workflow(remote_id))


def replace(template: Template, ctx: Context, remote_id: str) -> Installed:
    """
    Die neue Fassung an Ort und Stelle: dieselbe Kennung, derselbe Pfad des Webhooks - das
    Abonnement im Core bleibt gueltig. War der Workflow an, wird er wieder eingeschaltet
    (n8n 2.x veroeffentlicht erst dann die neue Fassung).
    """
    settings, connection = _connection()
    api = Client.for_connection(connection)
    current = api.workflow(remote_id)
    path = _webhook_path(current) or str(uuid.uuid4())
    workflow = workflow_for(template, base_url=ctx.base_url, credential_id=_credential(api, settings, ctx), path=path)
    _carry_credentials(workflow, current)
    api.update_workflow(remote_id, workflow)
    active, problem = _activate(api, remote_id) if current.get("active") else (False, "")
    webhook_url = f"{connection.url.rstrip('/')}/webhook/{path}" if template.events else ""
    return Installed(remote_id=remote_id, webhook_url=webhook_url, checksum=checksum(workflow), active=active,
                     problem=problem)


def copy(template: Template, ctx: Context, remote_id: str) -> Installed:
    """
    In n8n veraendert: die neue Fassung kommt daneben (mit den Zugaengen der alten), die alte
    bleibt ausgeschaltet stehen und heisst „… (alte Fassung)“. Was dort geaendert wurde, ist nicht
    verloren - wer will, uebertraegt es von Hand.
    """
    settings, connection = _connection()
    api = Client.for_connection(connection)
    old = api.workflow(remote_id)
    path = str(uuid.uuid4())
    workflow = workflow_for(template, base_url=ctx.base_url, credential_id=_credential(api, settings, ctx), path=path)
    _carry_credentials(workflow, old)
    new_id = str(api.create_workflow(workflow).get("id") or "")
    if not new_id:
        raise ProviderError(tr("n8n hat die neue Fassung nicht angelegt."))
    api.deactivate(remote_id)
    name = str(old.get("name") or template.name)
    if not name.endswith(RETIRED):
        api.update_workflow(remote_id, {**old, "name": f"{name}{RETIRED}"[:128]})
    active, problem = _activate(api, new_id)
    webhook_url = f"{connection.url.rstrip('/')}/webhook/{path}" if template.events else ""
    return Installed(remote_id=new_id, webhook_url=webhook_url, checksum=checksum(workflow), active=active,
                     problem=problem)


#: n8n meldet `status` je Lauf; alles andere als diese gilt als „laeuft“.
RUN_STATES = {"success": "success", "error": "error", "crashed": "error", "canceled": "error",
              "running": "running", "new": "running", "waiting": "waiting"}


def runs(remote_id: str, limit: int = 10) -> list[dict]:
    base = _connection()[1].url.rstrip("/")
    return [{"id": str(run.get("id")), "status": RUN_STATES.get(str(run.get("status")), "running"),
             "started_at": run.get("startedAt"), "stopped_at": run.get("stoppedAt"),
             "url": f"{base}/workflow/{remote_id}/executions/{run.get('id')}"}
            for run in client().executions(remote_id, limit)]


def set_active(remote_id: str, active: bool) -> None:
    api = client()
    if not active:
        api.deactivate(remote_id)
        return
    try:
        api.activate(remote_id)
    except ProviderError as error:
        raise ProviderError(tr("n8n schaltet den Workflow nicht ein: {error}", error=error)) from error


def remove(remote_id: str) -> None:
    client().delete_workflow(remote_id)


def edit_url(remote_id: str) -> str:
    return f"{_connection()[1].url.rstrip('/')}/workflow/{remote_id}"


PROVIDER = Provider(name="n8n", label="automationen.n8n.label", templates=TEMPLATES, ready=ready, install=install,
                    set_active=set_active, remove=remove, edit_url=edit_url, module="automationen.n8n", runs=runs,
                    fingerprint=fingerprint, replace=replace, copy=copy)
