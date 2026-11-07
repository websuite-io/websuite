"""
Frappe als Ziel eigener Regeln - Werkzeuge, wie Module sie fuer MCP anmelden (`writes=True`):
Automationen bietet jedes schreibende Werkzeug als Aktion an, ohne die Erweiterung zu kennen.

- `frappe_insert` - ein Dokument anlegen (DocType, Felder).
- `frappe_set_value` - ein Feld eines Dokuments setzen.
- `frappe_submit` - ein Dokument buchen (`docstatus` 1 - Frappe prueft das Recht `submit`).
- `frappe_comment` - ein Kommentar am Dokument (Satz `Comment`).

Heikle DocTypes (Skripte, Konten, Rechte, Schema, Webhooks …, `BLOCKED_DOCTYPES`) lehnt jede Aktion
ab, bevor etwas nach Frappe geht - im Handler, also fuer Regeln und MCP gleich.

Sie laufen mit dem Schluessel der Verbindung des Moduls Frappe; eine Regel ruft sie nur, wenn ihre
Anlegerin die Erweiterung sehen darf (`rules.execute`), ueber MCP nur ein schreibender Zugang.
Die Schemata nennen, woher die Oberflaeche Auswahlen holt (`x-options`): DocTypes und Felder aus
den Meta-Daten der Instanz (`api.py`).
"""

from __future__ import annotations

from core.backend.i18n import tr
from core.backend.registry import McpTool, McpToolError
from core.backend.registry.state import is_enabled
from modules.automationen.public import ProviderError
from modules.frappe.public import FrappeError

from . import frappe_api

MODULE = "automationen.frappe"
META = "/api/automationen/frappe/meta"
DOCTYPE = {"type": "string", "description": "DocType in Frappe, etwa Customer oder Sales Invoice",
           "x-options": f"{META}/doctypes"}
NAME = {"type": "string", "description": "Name (Kennung) des Dokuments, etwa ACC-SINV-2026-00001"}
FIELD = {"type": "string", "description": "Feldname", "x-options": f"{META}/fields?doctype={{doctype}}"}
VALUES = {"type": "object", "description": "Feld → Wert", "additionalProperties": {"type": "string"},
          "x-options": f"{META}/fields?doctype={{doctype}}"}


#: DocTypes, die eine Regel oder ein MCP-Zugang nie anlegt, aendert, bucht oder kommentiert: Code und
#: Skripte auf dem Server, Konten, Rollen und Rechte, das Schema, Webhooks, Benachrichtigungen,
#: Druckformate, Berichte, Zeitplaene, Einstellungen und Importe - was dort steht, wirkt in Frappe
#: selbst weiter. Verglichen ohne Gross-/Kleinschreibung (die Datenbank von Frappe tut das auch).
BLOCKED_DOCTYPES = frozenset(name.casefold() for name in (
    "Server Script", "Client Script", "System Console", "User", "Role", "Has Role", "DocType", "Custom Field",
    "Property Setter", "Webhook", "Notification", "Print Format", "Report", "Scheduled Job Type", "System Settings",
    "Custom DocPerm", "DocPerm", "User Permission", "Role Profile", "Module Def", "Data Import",
))


def _normal(doctype: str) -> str:
    return " ".join(str(doctype or "").split()).casefold()


def blocked(doctype: str) -> bool:
    """Ist dieser DocType fuer Regeln und MCP gesperrt (`BLOCKED_DOCTYPES`)?"""
    return _normal(doctype) in BLOCKED_DOCTYPES


def _doctype(arguments: dict) -> str:
    """Der DocType der Aktion - kein Pfad (`/`, `\\`, `.`/`..`), keine Steuerzeichen, nicht gesperrt."""
    doctype = " ".join(_text(arguments, "doctype").split())
    if doctype in (".", "..") or any(c in doctype for c in "/\\") or any(ord(c) < 32 or ord(c) == 127 for c in doctype):
        raise McpToolError(tr("Den DocType {doctype} gibt es in Frappe nicht.", doctype=repr(doctype[:60])))
    if blocked(doctype):
        raise McpToolError(tr("Den DocType {doctype} ändern Automationen nicht.", doctype=doctype))
    return doctype


def _name(arguments: dict) -> str:
    name = _text(arguments, "name")
    if name in (".", ".."):
        raise McpToolError(tr("{name} fehlt.", name="name"))
    return name


def _api():
    if not is_enabled(MODULE):
        raise McpToolError(tr("Die Erweiterung Frappe der Automationen ist ausgeschaltet."))
    try:
        return frappe_api.client()
    except ProviderError as error:
        raise McpToolError(str(error)) from error


def _text(arguments: dict, name: str, limit: int = 140) -> str:
    value = arguments.get(name)
    if value is None or str(value).strip() == "":
        raise McpToolError(tr("{name} fehlt.", name=name))
    return str(value).strip()[:limit]


def _values(arguments: dict) -> dict:
    values = arguments.get("values")
    if not isinstance(values, dict) or not values:
        raise McpToolError(tr("values ist ein Objekt Feld → Wert."))
    return {str(k)[:140]: v for k, v in values.items() if str(k).strip()}


def _done(api, doctype: str, doc: dict | None, name: str = "") -> dict:
    name = str((doc or {}).get("name") or name)
    return {"doctype": doctype, "name": name, "url": api.url(doctype, name)}


def frappe_insert(user, arguments):
    doctype = _doctype(arguments)
    api = _api()
    try:
        return _done(api, doctype, api.insert(doctype, _values(arguments)))
    except FrappeError as error:
        raise McpToolError(str(error)) from error


def frappe_set_value(user, arguments):
    doctype, name, field = _doctype(arguments), _name(arguments), _text(arguments, "field")
    api = _api()
    try:
        return _done(api, doctype, api.update(doctype, name, {field: arguments.get("value", "")}), name)
    except FrappeError as error:
        raise McpToolError(str(error)) from error


def frappe_submit(user, arguments):
    doctype, name = _doctype(arguments), _name(arguments)
    api = _api()
    try:
        return _done(api, doctype, api.update(doctype, name, {"docstatus": 1}), name)
    except FrappeError as error:
        raise McpToolError(str(error)) from error


def frappe_comment(user, arguments):
    doctype, name = _doctype(arguments), _name(arguments)
    text = _text(arguments, "text", 10_000)
    api = _api()
    try:
        comment = api.insert("Comment", {"comment_type": "Comment", "reference_doctype": doctype,
                                         "reference_name": name, "content": text})
    except FrappeError as error:
        raise McpToolError(str(error)) from error
    return {**_done(api, doctype, None, name), "comment": str(comment.get("name") or "")}


TOOLS = [
    McpTool(name="frappe_insert", title="Dokument in Frappe anlegen", writes=True,
            description="Ein Dokument in Frappe (ERPNext, CRM, Helpdesk …) anlegen - etwa einen Kunden.",
            input_schema={"type": "object", "properties": {"doctype": DOCTYPE, "values": VALUES},
                          "required": ["doctype", "values"]},
            handler=frappe_insert),
    McpTool(name="frappe_set_value", title="Feld in Frappe ändern", writes=True,
            description="Ein Feld eines Dokuments in Frappe setzen.",
            input_schema={"type": "object", "properties": {"doctype": DOCTYPE, "name": NAME, "field": FIELD,
                                                           "value": {"type": "string"}},
                          "required": ["doctype", "name", "field"]},
            handler=frappe_set_value),
    McpTool(name="frappe_submit", title="Dokument in Frappe buchen", writes=True,
            description="Ein Dokument in Frappe buchen (docstatus 1) - etwa eine Rechnung.",
            input_schema={"type": "object", "properties": {"doctype": DOCTYPE, "name": NAME},
                          "required": ["doctype", "name"]},
            handler=frappe_submit),
    McpTool(name="frappe_comment", title="Kommentar in Frappe", writes=True,
            description="Einen Kommentar an ein Dokument in Frappe schreiben.",
            input_schema={"type": "object", "properties": {"doctype": DOCTYPE, "name": NAME,
                                                           "text": {"type": "string"}},
                          "required": ["doctype", "name", "text"]},
            handler=frappe_comment),
]
