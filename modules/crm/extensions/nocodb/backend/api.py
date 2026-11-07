"""
`/api/crm/nocodb` - NocoDB in den Einstellungen des CRM (Erweiterung `crm.nocodb`).

Lesen darf jedes Konto, das das CRM sieht (Seitenleiste, Stand des Abgleichs);
aendern, Tabellen holen und abgleichen nur ein Administrator. Zugangsdaten
kommen hier nie vor - nur die `id` der Verbindung aus dem Core.
"""

import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.platform import connections
from core.backend.platform.access import ApiKeyAuth
from modules.crm.public import ORGANIZATION_STATUSES

from . import nocodb, nocodb_config
from .models import ExternalTable
from core.backend.i18n import tr

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("NocoDB einrichten darf nur ein Administrator."))


def sync_state() -> dict:
    """Der Stand aus der Datei - ein Lauf, dessen Prozess nicht mehr lebt, ist gescheitert."""
    state = nocodb_config.read_sync()
    if state.get("state") == "running" and not alive(state.get("pid")):
        state = {**state, "state": "failed", "error": "Der Abgleich wurde unterbrochen."}
        nocodb_config.write_sync(state)
    return state


def alive(pid) -> bool:
    try:
        os.kill(int(pid), 0)
    except (TypeError, ValueError, OSError):
        return False
    return True


def overview() -> dict:
    stored = nocodb_config.read()
    connection = connections.get(stored["connection_id"], "nocodb")
    tables = [
        {"id": table_id, **entry, **nocodb_config.table_settings(table_id), "people": table_id == stored["people_table"]}
        for table_id, entry in stored["tables"].items()
    ]
    tables.sort(key=lambda t: t.get("position", 0))
    return {
        "connection_id": stored["connection_id"] if connection else "",
        "base_id": stored["base_id"],
        "people_table": stored["people_table"],
        "tables": tables,
        # Die Zuordnung, wie sie gilt (Vorgabe + Einstellungen), und was man waehlen kann.
        "mapping": nocodb.effective_mapping(stored["mapping"]),
        "statuses": [value for value, _ in ORGANIZATION_STATUSES],
        "interval_minutes": stored.get("interval_minutes", 0),
        "write_back": bool(stored.get("write_back")),
        # Ohne Einstellung laeuft noch die Umgebung - die Seite sagt es.
        "from_environment": connection is None and bool(os.environ.get("MODULSTACK_NOCODB_TOKEN")),
        "sync": sync_state(),
    }


@router.get("")
def get_settings(request):
    # Welche Base, welche Zuordnung - Einstellungen, also nur fuer Administratoren (Rechte, 20.10.2026).
    require_admin(request)
    return overview()


@router.put("")
def put_settings(request, body: dict = Body(...)):
    require_admin(request)
    stored = nocodb_config.read()
    if "connection_id" in body:
        connection_id = str(body.get("connection_id") or "")
        if connection_id and connections.get(connection_id, "nocodb") is None:
            raise HttpError(400, tr("Diese NocoDB-Verbindung gibt es nicht."))
        if connection_id != stored["connection_id"]:
            # Andere Verbindung, andere Base: was ueber Tabellen bekannt war, gilt nicht mehr.
            stored.update(base_id="", people_table="", tables={})
        stored["connection_id"] = connection_id
    if "base_id" in body and str(body["base_id"] or "") != stored["base_id"]:
        stored.update(base_id=str(body["base_id"] or ""), people_table="", tables={})
    if "people_table" in body:
        people = str(body["people_table"] or "")
        if people and people not in stored["tables"]:
            raise HttpError(400, tr("Diese Tabelle gibt es in der Base nicht - erst „Tabellen aktualisieren“."))
        stored["people_table"] = people
    for table_id, change in (body.get("tables") or {}).items():
        if table_id not in stored["tables"] or not isinstance(change, dict):
            continue
        entry = stored["tables"][table_id]
        if "enabled" in change:
            entry["enabled"] = bool(change["enabled"])
        if "in_sidebar" in change:
            entry["in_sidebar"] = bool(change["in_sidebar"])
        if "label" in change:
            entry["label"] = str(change["label"] or "").strip()[:100]
        # Name und Seitenleiste wirken sofort, nicht erst nach dem naechsten Abgleich.
        ExternalTable.objects.filter(external_id=table_id).update(
            label=entry.get("label", ""), in_sidebar=entry.get("in_sidebar", True)
        )
    if "mapping" in body:
        stored["mapping"] = checked_mapping(body["mapping"], stored)
    if "interval_minutes" in body:
        minutes = int(body["interval_minutes"] or 0)
        if minutes and minutes < 5:
            raise HttpError(400, tr("Höchstens alle 5 Minuten."))
        stored["interval_minutes"] = minutes
    if "write_back" in body:
        stored["write_back"] = bool(body["write_back"])
    nocodb_config.write(stored)
    return overview()


def checked_mapping(mapping, stored: dict) -> dict:
    """
    Nur bekannte CRM-Felder, nur Spalten, die es in der Personentabelle gibt, nur Status
    des CRM - sonst 400 mit dem, was nicht stimmt. Gespeichert wird nur, was von der
    Vorgabe abweicht, damit eine bessere Vorgabe spaeter auch hier ankommt.
    """
    if not isinstance(mapping, dict):
        raise HttpError(400, tr("'mapping' muss ein Objekt sein."))
    people = stored["tables"].get(stored["people_table"]) or {}
    titles = {c["title"] for c in people.get("columns") or []}
    fields, status = mapping.get("fields") or {}, mapping.get("status") or {}
    problems = [tr("unbekanntes Feld {field}", field=repr(k)) for k in fields if k not in nocodb.DEFAULT_FIELDS]
    problems += [tr("Spalte {column} gibt es nicht", column=repr(v))
                 for v in fields.values() if v and titles and v not in titles]
    statuses = dict(ORGANIZATION_STATUSES)
    problems += [tr("Status {status} gibt es im CRM nicht", status=repr(v)) for v in status.values() if v not in statuses]
    if problems:
        raise HttpError(400, tr("Zuordnung: {problems}", problems="; ".join(problems)))
    return {
        "fields": {k: v for k, v in fields.items() if v != nocodb.DEFAULT_FIELDS[k]},
        "status": {k: v for k, v in status.items() if nocodb.STATUS.get(k) != v},
    }


@router.post("/discover")
def discover(request):
    """„Tabellen aktualisieren“: alle Tabellen der Base holen; neue kommen dazu, verschwundene werden markiert."""
    require_admin(request)
    try:
        cfg = nocodb.config_for_discovery()
        found = nocodb.discover(cfg)
    except nocodb.NocoDBError as error:
        raise HttpError(400, str(error)) from error
    stored = nocodb_config.read()
    seen = set()
    for position, table in enumerate(found):
        seen.add(table["id"])
        entry = stored["tables"].get(table["id"]) or {"enabled": True, "in_sidebar": True, "label": "", "new": True}
        if table["id"] in stored["tables"]:
            entry.pop("new", None)
        entry.update(title=table["title"], columns=table["columns"], rows=table["rows"], position=position, gone=False)
        stored["tables"][table["id"]] = entry
    for table_id, entry in stored["tables"].items():
        if table_id not in seen:
            entry["gone"] = True
    stored["discovered_at"] = timezone.now().isoformat()
    nocodb_config.write(stored)
    return overview()


@router.get("/sync")
def get_sync(request):
    require_admin(request)
    return sync_state()


@router.post("/sync")
def start_sync(request):
    """Den Abgleich als eigenen Prozess starten - er braucht fast eine Minute."""
    require_admin(request)
    if sync_state().get("state") == "running":
        raise HttpError(409, tr("Ein Abgleich läuft schon."))
    try:
        nocodb.config()
    except nocodb.NocoDBError as error:
        raise HttpError(400, str(error)) from error
    nocodb_config.write_sync({"state": "running", "started_at": timezone.now().isoformat(), "step": "", "by": request.user.username})
    launch(request.user.username)
    return sync_state()


def launch(username: str) -> None:
    """Wie `start_job()` in `core/backend/platform/modules_api.py`, nur mit eigenem Befehl und eigener Sperre."""
    root = Path(settings.REPO_ROOT)
    log = (Path(settings.DATA_DIR) / "crm_sync.log").open("a", encoding="utf-8")
    process = subprocess.Popen(
        [sys.executable, str(root / "core" / "backend" / "manage.py"), "crm_nocodb_import", "--user", username, "--job"],
        cwd=root,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        env={**os.environ, "MODULSTACK_DATA_DIR": str(settings.DATA_DIR), "MODULSTACK_PRODUCT": settings.PRODUCT.name},
    )
    state = nocodb_config.read_sync()
    nocodb_config.write_sync({**state, "pid": process.pid})


# --- Webhook (CRM 0.3) ------------------------------------------


@router.post("/webhook", auth=[django_auth, ApiKeyAuth()])
def webhook(request):
    """
    Fuer einen Webhook in NocoDB („nach Aendern/Anlegen/Loeschen“): startet den Abgleich,
    wenn keiner laeuft. Angemeldet mit einem API-Schluessel eines Admins aus
    Einstellungen → Verbindungen, im Kopf `Authorization: Bearer …`.
    """
    require_admin(request)
    if sync_state().get("state") == "running":
        return {"started": False, "reason": "läuft schon"}
    try:
        nocodb.config()
    except nocodb.NocoDBError as error:
        raise HttpError(400, str(error)) from error
    nocodb_config.write_sync({"state": "running", "started_at": timezone.now().isoformat(), "by": "webhook"})
    launch(request.user.username)
    return {"started": True}
