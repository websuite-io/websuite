"""
Was eine KI ueber MCP mit den Bausteinen tun kann - dieselben Zeilen und Pruefungen wie `/api/db`.

- `projekte_bausteine`: je Bausteinart der Baustein einer Organisation (id aus `crm_search`) mit Stand,
  Bereichen, Fragen (je mit `section`) und Antworten, dazu die Projekte mit Meilensteinen dazu.
- `projekte_baustein_speichern` (aendernd): Antworten setzen und auf Wunsch fertig - Pflichtfragen,
  Unternehmen und Kunde prueft das Modell; Dateien gehen nur ueber die Oberflaeche.
"""

from django.core.exceptions import ValidationError

from core.backend.database.db_api import base_queryset
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.registry import TABLES, McpTool, McpToolError

from . import milestones, questions
from .models import DONE, DRAFT, Asset


def _organization(user, value):
    try:
        found = base_queryset(TABLES["crm_organizations"], user).filter(pk=value).first() if value else None
    except (ValueError, ValidationError):
        found = None
    if found is None:
        raise McpToolError(tr("Diese Organisation gibt es nicht."))
    return found


def bausteine(user, arguments: dict) -> dict:
    org = _organization(user, arguments.get("organization_id"))
    rows = milestones.organization_overview(user, org.pk)
    answers = {str(a.asset_type_id): a.answers for a in base_queryset(TABLES["projekte_assets"], user).filter(organization=org)}
    kinds = {str(k.pk): questions.with_sections(k.questions, k.sections)
             for k in base_queryset(TABLES["projekte_asset_types"], user)}
    return {"organization": org.name, "types": [
        {**row, "sections": kinds.get(row["asset_type"]["id"], ([], []))[1],
         "questions": kinds.get(row["asset_type"]["id"], ([], []))[0], "answers": answers.get(row["asset_type"]["id"], {})}
        for row in rows]}


def speichern(user, arguments: dict) -> dict:
    org = _organization(user, arguments.get("organization_id"))
    try:
        kind = base_queryset(TABLES["projekte_asset_types"], user).filter(pk=arguments.get("asset_type_id")).first()
    except (ValueError, ValidationError):
        kind = None
    if kind is None:
        raise McpToolError(tr("Diese Bausteinart gibt es nicht."))
    answers = arguments.get("answers") or {}
    if not isinstance(answers, dict):
        raise McpToolError(tr("Die Antworten sind Paare aus Frage und Antwort."))
    asset = base_queryset(TABLES["projekte_assets"], user, write=True).filter(organization=org, asset_type=kind).first()
    if asset is None:
        asset = Asset(user=user, organization=org, asset_type=kind, answers={})
    asset.answers = {**(asset.answers or {}), **answers}
    asset.status = DONE if arguments.get("done") is True else (asset.status or DRAFT)
    try:
        asset.save()
    except DataRuleError as error:
        raise McpToolError(str(error)) from error
    return {"id": str(asset.pk), **milestones.asset_out(asset), "answers": asset.answers}


TOOLS = [
    McpTool(
        name="projekte_bausteine", title="Bausteine eines Kunden",
        description="Je Bausteinart (Marketing-Thesis, Zielgruppe …) der Baustein einer Organisation (id aus crm_search): "
                    "Stand (missing, draft, stale, ready), Bereiche (sections), Fragen mit id, kind und section, Antworten "
                    "und die Projekte, deren Meilensteine ihn haben (milestone_title).",
        input_schema={"type": "object", "properties": {"organization_id": {"type": "string"}}, "required": ["organization_id"]},
        handler=bausteine,
    ),
    McpTool(
        name="projekte_baustein_speichern", title="Baustein ausfüllen", writes=True,
        description="Antworten eines Bausteins setzen ({frage_id: text}, bei kind=list eine Liste von Texten; ids aus "
                    "projekte_bausteine); done=true setzt ihn fertig "
                    "(alle Pflichtfragen nötig) - Meilensteine mit diesem Baustein in Projekten des Kunden gelten dann als erreicht.",
        input_schema={"type": "object", "properties": {
            "organization_id": {"type": "string"}, "asset_type_id": {"type": "string"},
            "answers": {"type": "object"}, "done": {"type": "boolean"}},
            "required": ["organization_id", "asset_type_id"]},
        handler=speichern,
    ),
]
