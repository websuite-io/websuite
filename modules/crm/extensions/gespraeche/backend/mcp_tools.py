"""
Was eine KI ueber MCP mit den Gespraechen tun kann - dieselben Pruefungen wie `/api/crm/gespraeche`
(`conversations.py`): sie sieht, was das Konto sieht, und legt an, was es anlegen duerfte. Dateien
laedt sie nicht hoch; den Text der Transkripte liest sie mit `gespraeche_get`.
"""

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.registry import McpTool, McpToolError

from . import conversations, options
from .models import ConversationFile

ID = {"type": "string", "description": "UUID"}
#: So viel Text je Transkript geht an das Modell.
TEXT_LIMIT = 20_000


def _run(call):
    try:
        return call()
    except (conversations.NotFound, conversations.Forbidden, DataRuleError) as error:
        raise McpToolError(str(error)) from error


def gespraeche_list(user, arguments: dict):
    params = {k: arguments.get(k) for k in ("organization_id", "kind", "q", "days", "from", "to") if arguments.get(k)}
    params["limit"] = arguments.get("limit") or 20
    rows, total = _run(lambda: conversations.search(user, params))
    items = conversations.out(rows, str(arguments.get("q") or ""))
    return {"total": total, "kinds": [{"key": k["key"], "label": k["label"]} for k in options.kinds() if k["enabled"]],
            "items": [{k: item[k] for k in ("id", "organization_id", "organization_name", "kind", "kind_label",
                                             "occurred_at", "duration_minutes", "outcome", "next_step", "snippet",
                                             "match")} | {"files": len(item["files"])} for item in items]}


def gespraeche_get(user, arguments: dict):
    conversation = _run(lambda: conversations.get(user, arguments.get("id")))
    item = conversations.out([conversation], detail=True)[0]
    texts = {str(f.id): f.text[:TEXT_LIMIT] for f in ConversationFile.objects.filter(conversation=conversation)
             if f.text}
    item["files"] = [{"name": f["name"], "kind": f["kind"], "text": texts.get(f["id"], "")} for f in item["files"]]
    return item


def gespraeche_create(user, arguments: dict):
    if not arguments.get("organization_id"):
        raise McpToolError(tr("organization_id fehlt. Erst crm_search aufrufen."))
    allowed = ("organization_id", "kind", "occurred_at", "duration_minutes", "location", "link", "notes", "outcome",
               "next_step", "contact_ids")
    body = {k: arguments[k] for k in allowed if k in arguments}
    conversation, _ = _run(lambda: conversations.create(user, body))
    return {"id": str(conversation.id), "kind_label": conversation.kind_label,
            "occurred_at": conversation.occurred_at.isoformat()}


TOOLS = [
    McpTool(
        name="gespraeche_list", title="Gespräche auflisten",
        description="Gespräche im CRM (Opening, Setting, Closing, Kundenmeeting …): nach Organisation, Art, "
                    "Zeitraum (days oder from/to als JJJJ-MM-TT) und Suche in Notizen und Transkripten. Neueste zuerst.",
        input_schema={"type": "object", "properties": {
            "organization_id": ID, "kind": {"type": "string", "description": "Schlüssel der Art, mehrere mit Komma"},
            "q": {"type": "string"}, "days": {"type": "integer"}, "from": {"type": "string"},
            "to": {"type": "string"}, "limit": {"type": "integer"},
        }},
        handler=gespraeche_list,
    ),
    McpTool(
        name="gespraeche_get", title="Gespräch lesen",
        description="Ein Gespräch mit Notizen, Ergebnis, nächstem Schritt, Teilnehmern und dem Text seiner Transkripte.",
        input_schema={"type": "object", "properties": {"id": ID}, "required": ["id"]},
        handler=gespraeche_get,
    ),
    McpTool(
        name="gespraeche_create", title="Gespräch anlegen", writes=True,
        description="Ein Gespräch an einer Organisation festhalten - Art (Schlüssel aus gespraeche_list.kinds), "
                    "Zeit (ISO 8601), Dauer in Minuten, Ort oder Link (https), Notizen, Ergebnis, nächster Schritt. "
                    "Schreibt einen Eintrag in die Chronik.",
        input_schema={"type": "object", "properties": {
            "organization_id": ID, "kind": {"type": "string"}, "occurred_at": {"type": "string"},
            "duration_minutes": {"type": "integer"}, "location": {"type": "string"}, "link": {"type": "string"},
            "notes": {"type": "string"}, "outcome": {"type": "string"}, "next_step": {"type": "string"},
            "contact_ids": {"type": "array", "items": ID},
        }, "required": ["organization_id", "kind"]},
        handler=gespraeche_create,
    ),
]
