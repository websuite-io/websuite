"""
Activepieces als Programm fuer Automationen - was `public/Provider` von ihm will.

Einspielen einer Vorlage (`flow.json` neben `vorlage.json`, darin `{"trigger": …}` im Format von
Activepieces):

1. Einmal je Activepieces: den Zugang zur WebSuite anlegen - ein Schluessel der WebSuite als
   Verbindung „WebSuite“ (geheimer Text, Kennung `websuite`). Die Vorlagen holen ihn mit
   `{{connections.websuite.secret_text}}` in den Kopf `Authorization` - so steht er nie im Flow.
   (Die Schreibweise mit Klammern, `connections['websuite']['secret_text']`, loest Activepieces
   0.82 falsch auf.)
2. Platzhalter ersetzen: `__WEBSUITE_URL__`.
3. Flow anlegen, befuellen, veroeffentlichen (das schaltet ihn ein). Activepieces veroeffentlicht
   auch einen Flow, dem eine Verbindung fehlt (etwa SMTP fuer den Mail-Schritt) - seine Laeufe
   scheiterten dann. Darum prueft die Erweiterung vorher, ob es jede genannte Verbindung gibt; fehlt
   eine, bleibt der Flow aus, mit dem Grund. Der Kunde legt sie in Activepieces an, waehlt sie im
   Schritt und schaltet in der WebSuite ein.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Iterator
from pathlib import Path

from core.backend.platform import connections
from modules.automationen.public import Context, Installed, Provider, ProviderError, Template

from .client import Client
from .models import ActivepiecesSettings
from core.backend.i18n import tr

TEMPLATES = Path(__file__).resolve().parent.parent / "vorlagen"
#: Kennung der Verbindung mit dem Schluessel der WebSuite in Activepieces.
WEBSUITE = "websuite"
KEY_NAME = "Activepieces (Automationen)"
#: Angehaengt an den Namen einer veraenderten alten Fassung, die nach einem Update stehen bleibt.
RETIRED = " (alte Fassung)"
#: Activepieces verlangt `lastUpdatedDate` an jedem Schritt; die Vorlagen lassen ihn weg.
STAMP = "2026-01-01T00:00:00.000Z"


def _connection():
    settings = ActivepiecesSettings.load()
    connection = connections.get(settings.connection_id, "activepieces")
    if connection is None:
        raise ProviderError(tr("Activepieces ist nicht verbunden – unter Automationen → Einstellungen wählen."))
    return settings, connection


def client() -> Client:
    return Client.for_connection(_connection()[1])


def ready() -> bool:
    try:
        _connection()
    except ProviderError:
        return False
    return True


def revoke_key(prefix: str) -> int:
    """Den Schluessel, den Activepieces bekam, widerrufen - er gilt sonst weiter, auch ohne Activepieces."""
    from django.utils import timezone

    from core.backend.platform.models import ApiKey

    if not prefix:
        return 0
    return ApiKey.objects.filter(prefix=prefix, name=KEY_NAME, revoked_at__isnull=True).update(revoked_at=timezone.now())


def _key_valid(prefix: str) -> bool:
    from core.backend.platform.models import ApiKey

    return bool(prefix) and ApiKey.objects.filter(prefix=prefix, name=KEY_NAME, revoked_at__isnull=True).exists()


def _websuite_key(api: Client, settings: ActivepiecesSettings, ctx: Context) -> set[str]:
    """
    Sorgt fuer die Verbindung „WebSuite“ in Activepieces; gibt die Kennungen aller Verbindungen dort
    zurueck. Neu ausgestellt wird, wenn sie dort fehlt oder ihr Schluessel hier widerrufen ist.
    """
    names = api.connection_names()
    if WEBSUITE in names and _key_valid(settings.key_prefix):
        return names
    secret = ctx.issue_key(KEY_NAME)
    try:
        api.put_secret(WEBSUITE, "WebSuite", secret)
    except ProviderError:
        revoke_key(secret[:10])
        raise
    revoke_key(settings.key_prefix)
    settings.key_prefix = secret[:10]
    settings.save(update_fields=["key_prefix"])
    return names | {WEBSUITE}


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


def steps(trigger: dict) -> Iterator[dict]:
    """Ausloeser und alle Schritte - auch die in Schleifen (`firstLoopAction`) und Zweigen (`children`)."""
    todo = [trigger]
    while todo:
        step = todo.pop()
        if not isinstance(step, dict):
            continue
        yield step
        todo.extend([step.get("nextAction"), step.get("firstLoopAction"), *(step.get("children") or [])])


def trigger_for(template: Template, *, base_url: str) -> dict:
    raw = json.loads((template.folder / "flow.json").read_text(encoding="utf-8"))
    trigger = _fill(raw["trigger"], {"__WEBSUITE_URL__": base_url.rstrip("/")})
    for step in steps(trigger):
        step.setdefault("lastUpdatedDate", STAMP)
        step.setdefault("valid", True)
    return trigger


_CONNECTION = re.compile(r"connections\['([^']+)'\]|connections\.([A-Za-z0-9_-]+)")


def needed(trigger: dict) -> dict[str, list[str]]:
    """Verbindung -> Schritte, die sie nennen (Anzeigename)."""
    out: dict[str, list[str]] = {}
    for step in steps(trigger):
        settings = step.get("settings") or {}
        text = json.dumps(settings.get("input") or {})
        for match in _CONNECTION.finditer(text):
            name = match.group(1) or match.group(2)
            out.setdefault(name, []).append(str(step.get("displayName") or step.get("name")))
    return out


#: Was an einem Schritt nicht zaehlt: Zeitstempel, Gueltigkeit, Beispieldaten, die genaue Version
#: eines Bausteins (Activepieces hebt sie selbst an) - und welche Verbindung ein Schritt nutzt:
#: sie waehlen ist Einrichtung, keine Aenderung; sie wird bei einem Update uebernommen.
_VOLATILE_STEP = {"lastUpdatedDate", "valid", "nextAction", "firstLoopAction", "children"}
_VOLATILE_SETTINGS = {"pieceVersion", "sampleData", "propertySettings", "inputUiInfo", "customLogoUrl"}


def _plain(step: dict) -> dict:
    settings = {k: v for k, v in (step.get("settings") or {}).items() if k not in _VOLATILE_SETTINGS}
    if isinstance(settings.get("input"), dict):
        settings["input"] = {k: v for k, v in settings["input"].items() if k != "auth"}
    return {**{k: v for k, v in step.items() if k not in _VOLATILE_STEP}, "settings": settings}


def _shape(step) -> object:
    if not isinstance(step, dict):
        return None
    return {**_plain(step), "next": _shape(step.get("nextAction")), "loop": _shape(step.get("firstLoopAction")),
            "children": [_shape(child) for child in step.get("children") or []]}


def checksum(trigger: dict) -> str:
    """Pruefsumme dessen, was der Flow tut - gleich, solange niemand ihn in Activepieces aendert."""
    return hashlib.sha256(json.dumps(_shape(trigger), sort_keys=True).encode()).hexdigest()


def _trigger_of(flow: dict) -> dict:
    return (flow.get("version") or {}).get("trigger") or {}


def _carry_auth(trigger: dict, old: dict) -> dict:
    """Die gewaehlten Verbindungen der alten Fassung in die neue - Schritt fuer Schritt, nach Name und Baustein."""
    chosen = {}
    for step in steps(old):
        settings = step.get("settings") or {}
        auth = (settings.get("input") or {}).get("auth")
        if auth:
            chosen[(step.get("name"), settings.get("pieceName"))] = auth
    for step in steps(trigger):
        settings = step.get("settings") or {}
        auth = chosen.get((step.get("name"), settings.get("pieceName")))
        if auth and isinstance(settings.get("input"), dict):
            settings["input"]["auth"] = auth
    return trigger


def _activate(api: Client, flow: dict, names: set[str] | None = None) -> tuple[bool, str]:
    """
    Einschalten: fehlt eine Verbindung, bleibt er aus (mit Grund). Sonst wird ein Entwurf
    veroeffentlicht - auch einer, den jemand in Activepieces bearbeitet hat -, ein veroeffentlichter
    Flow nur eingeschaltet.
    """
    flow_id = str(flow.get("id"))
    names = api.connection_names() if names is None else names
    missing = {name: where for name, where in needed(_trigger_of(flow)).items() if name not in names}
    if missing:
        listed = "; ".join(f"„{name}“ (Schritt {', '.join(where)})" for name, where in sorted(missing.items()))
        return False, f"In Activepieces fehlt die Verbindung {listed} – dort anlegen und im Schritt wählen."
    try:
        if (flow.get("version") or {}).get("state") == "LOCKED" and flow.get("publishedVersionId"):
            api.set_status(flow_id, True)
        else:
            api.publish(flow_id)
    except ProviderError as error:
        return False, str(error)
    return True, ""


def _webhook_url(connection, flow_id: str, template: Template) -> str:
    return f"{connection.url.rstrip('/')}/api/v1/webhooks/{flow_id}" if template.events else ""


def _create(api: Client, template: Template, trigger: dict) -> dict:
    """Flow anlegen und befuellen; scheitert das Befuellen, kommt der leere Flow wieder weg."""
    flow_id = str(api.create_flow(template.name).get("id") or "")
    if not flow_id:
        raise ProviderError(tr("Activepieces hat den Flow nicht angelegt."))
    try:
        return api.import_flow(flow_id, template.name, trigger)
    except ProviderError:
        api.delete_flow(flow_id)
        raise


def install(template: Template, ctx: Context) -> Installed:
    settings, connection = _connection()
    api = Client.for_connection(connection)
    names = _websuite_key(api, settings, ctx)
    flow = _create(api, template, trigger_for(template, base_url=ctx.base_url))
    flow_id = str(flow.get("id"))
    active, problem = _activate(api, flow, names)
    return Installed(remote_id=flow_id, webhook_url=_webhook_url(connection, flow_id, template),
                     checksum=checksum(_trigger_of(flow)), active=active, problem=problem)


def fingerprint(remote_id: str) -> str:
    return checksum(_trigger_of(client().flow(remote_id)))


def replace(template: Template, ctx: Context, remote_id: str) -> Installed:
    """
    Die neue Fassung an Ort und Stelle: derselbe Flow, also dieselbe Adresse des Webhooks - das
    Abonnement im Core bleibt gueltig. War er an, wird die neue Fassung veroeffentlicht.
    """
    settings, connection = _connection()
    api = Client.for_connection(connection)
    names = _websuite_key(api, settings, ctx)
    current = api.flow(remote_id)
    trigger = _carry_auth(trigger_for(template, base_url=ctx.base_url), _trigger_of(current))
    flow = api.import_flow(remote_id, template.name, trigger)
    active, problem = _activate(api, flow, names) if current.get("status") == "ENABLED" else (False, "")
    return Installed(remote_id=remote_id, webhook_url=_webhook_url(connection, remote_id, template),
                     checksum=checksum(_trigger_of(flow)), active=active, problem=problem)


def copy(template: Template, ctx: Context, remote_id: str) -> Installed:
    """
    In Activepieces veraendert: die neue Fassung kommt als eigener Flow daneben (mit den Verbindungen
    der alten), die alte bleibt ausgeschaltet stehen und heisst „… (alte Fassung)“.
    """
    settings, connection = _connection()
    api = Client.for_connection(connection)
    names = _websuite_key(api, settings, ctx)
    old = api.flow(remote_id)
    trigger = _carry_auth(trigger_for(template, base_url=ctx.base_url), _trigger_of(old))
    flow = _create(api, template, trigger)
    flow_id = str(flow.get("id"))
    api.set_status(remote_id, False)
    name = str((old.get("version") or {}).get("displayName") or template.name)
    if not name.endswith(RETIRED):
        api.rename(remote_id, f"{name}{RETIRED}"[:128])
    active, problem = _activate(api, flow, names)
    return Installed(remote_id=flow_id, webhook_url=_webhook_url(connection, flow_id, template),
                     checksum=checksum(_trigger_of(flow)), active=active, problem=problem)


#: Activepieces meldet `status` je Lauf; alles andere als diese gilt als gescheitert.
RUN_STATES = {"SUCCEEDED": "success", "RUNNING": "running", "QUEUED": "running", "SCHEDULED": "running",
              "PAUSED": "waiting"}


def runs(remote_id: str, limit: int = 10) -> list[dict]:
    base = _connection()[1].url.rstrip("/")
    return [{"id": str(run.get("id")), "status": RUN_STATES.get(str(run.get("status")), "error"),
             "started_at": run.get("startTime") or run.get("created"), "stopped_at": run.get("finishTime"),
             "url": f"{base}/runs/{run.get('id')}"}
            for run in client().runs(remote_id, limit)]


def set_active(remote_id: str, active: bool) -> None:
    api = client()
    if not active:
        api.set_status(remote_id, False)
        return
    ok, problem = _activate(api, api.flow(remote_id))
    if not ok:
        raise ProviderError(tr("Activepieces schaltet den Flow nicht ein: {problem}", problem=problem))


def remove(remote_id: str) -> None:
    client().delete_flow(remote_id)


def edit_url(remote_id: str) -> str:
    return f"{_connection()[1].url.rstrip('/')}/flows/{remote_id}"


PROVIDER = Provider(name="activepieces", label="automationen.activepieces.label", templates=TEMPLATES, ready=ready,
                    install=install, set_active=set_active, remove=remove, edit_url=edit_url,
                    module="automationen.activepieces", runs=runs, fingerprint=fingerprint, replace=replace, copy=copy)
