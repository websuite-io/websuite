"""
Was eine KI ueber MCP mit den Skripten tun kann.

Skripte gehoeren dem Konto. Lesen (`scripts_list`, `scripts_get`, `scripts_progress`) sieht dieselben
Skripte wie `/api/db` - eigene und die einer Gruppe freigegebenen (`sharing.condition`); Schreiben geht
nur an eigene Skripte (`for_user(user)`). Lernstand und Versuche bleiben immer die eigenen.
`scripts_create` nimmt dasselbe Format wie der JSON-Import (Abschnitte mit
`key`, Zweige mit `from`/`to`/`label`), damit ein Modell aus einem Word-Text
direkt ein verzweigtes Skript bauen kann.
"""

from django.db.models import Count, Max

from core.backend.registry import McpTool, McpToolError

from .models import LearningProgress, Script, ScriptBranch, ScriptRun, ScriptSection
from core.backend.i18n import tr

# --- Hilfen ------------------------------------------------------------------


def own_script(user, script_id) -> Script:
    script = Script.objects.for_user(user).filter(pk=script_id).first() if script_id else None
    if script is None:
        raise McpToolError(tr("Kein Skript mit der id {script_id}. Erst scripts_list aufrufen.", script_id=repr(script_id)))
    return script


def visible_scripts(user):
    """Eigene und geteilte Skripte - dieselbe Freigabe wie in `/api/db`."""
    from core.backend.database.sharing import condition
    from core.backend.registry import TABLES

    return Script.objects.filter(condition(TABLES["scripts"], user))


def visible_script(user, script_id) -> Script:
    script = visible_scripts(user).filter(pk=script_id).first() if script_id else None
    if script is None:
        raise McpToolError(tr("Kein Skript mit der id {script_id}. Erst scripts_list aufrufen.", script_id=repr(script_id)))
    return script


def own_section(user, section_id) -> ScriptSection:
    section = ScriptSection.objects.for_user(user).filter(pk=section_id).first() if section_id else None
    if section is None:
        raise McpToolError(tr("Kein Abschnitt mit der id {section_id}.", section_id=repr(section_id)))
    return section


def section_out(section: ScriptSection) -> dict:
    return {
        "id": str(section.id),
        "order": section.section_order,
        "title": section.title,
        "goal": section.goal,
        "text": section.section_text,
        "links_to_script_id": str(section.links_to_script_id) if section.links_to_script_id else None,
        "outcome": section.outcome,
    }


def branch_out(branch: ScriptBranch) -> dict:
    return {
        "id": str(branch.id),
        "from_section_id": str(branch.from_section_id),
        "to_section_id": str(branch.to_section_id),
        "label": branch.label,
        "position": branch.position,
        "outcome": branch.outcome,
    }


def text(arguments: dict, name: str, limit: int, required=False) -> str:
    value = arguments.get(name)
    if value is None:
        if required:
            raise McpToolError(tr("{name} fehlt.", name=name))
        return ""
    if not isinstance(value, str):
        raise McpToolError(tr("{name} muss Text sein.", name=name))
    value = value.strip()
    if required and not value:
        raise McpToolError(tr("{name} darf nicht leer sein.", name=name))
    return value[:limit]


# --- Lesen -------------------------------------------------------------------


def scripts_list(user, arguments):
    scripts = (
        visible_scripts(user)
        .annotate(sections_count=Count("sections", distinct=True), branches_count=Count("branches", distinct=True))
        .order_by("title")
    )
    runs = dict(
        ScriptRun.objects.for_user(user).values("script_id").annotate(n=Count("id")).values_list("script_id", "n")
    )
    return {"scripts": [
        {
            "id": str(s.id), "title": s.title, "kind": s.kind, "version": s.current_version,
            "sections": s.sections_count, "branches": s.branches_count,
            "runs": runs.get(s.id, 0), "updated_at": s.updated_at.isoformat(),
        }
        for s in scripts
    ]}


def scripts_get(user, arguments):
    script = visible_script(user, arguments.get("script_id"))
    sections = list(script.sections.order_by("section_order"))
    root = script.root_section_id or (sections[0].id if sections else None)
    return {
        "id": str(script.id),
        "title": script.title,
        "description": script.description,
        "kind": script.kind,
        "version": script.current_version,
        "root_section_id": str(root) if root else None,
        "sections": [section_out(s) for s in sections],
        "branches": [branch_out(b) for b in script.branches.order_by("from_section_id", "position")],
    }


def scripts_progress(user, arguments):
    script = visible_script(user, arguments.get("script_id"))
    sections = list(script.sections.order_by("section_order"))
    progress = {
        p.section_id: p
        for p in LearningProgress.objects.for_user(user).filter(section__in=sections)
    }
    runs = ScriptRun.objects.for_user(user).filter(script=script)
    return {
        "script": script.title,
        "runs_total": runs.count(),
        "runs_by_channel": dict(runs.values_list("channel").annotate(n=Count("id")).values_list("channel", "n")),
        "sections": [
            {
                "title": s.title or f"Abschnitt {i + 1}",
                "typed_score": progress[s.id].reliability_score if s.id in progress else 0,
                "spoken_score": progress[s.id].speech_score if s.id in progress else 0,
                "due_at": progress[s.id].due_at.isoformat() if s.id in progress and progress[s.id].due_at else None,
            }
            for i, s in enumerate(sections)
        ],
        "score_scale": "0 bis 15",
    }


# --- Schreiben ---------------------------------------------------------------


def scripts_create(user, arguments):
    title = text(arguments, "title", 200, required=True)
    kind = arguments.get("kind") or Script.PHONE
    if kind not in dict(Script.KINDS):
        raise McpToolError(tr("kind muss eines von {value} sein.", value=list(dict(Script.KINDS))))
    raw_sections = arguments.get("sections")
    if not isinstance(raw_sections, list) or not raw_sections:
        raise McpToolError(tr("sections muss eine nicht leere Liste sein."))

    script = Script.objects.create(
        user=user, title=title, description=text(arguments, "description", 5000), kind=kind,
    )
    by_key = {}
    for index, entry in enumerate(raw_sections):
        if not isinstance(entry, dict):
            raise McpToolError(tr("sections[{index}] muss ein Objekt sein.", index=index))
        key = str(entry.get("key") or f"s{index + 1}")
        if key in by_key:
            raise McpToolError(tr("Der Schlüssel {key} kommt zweimal vor.", key=repr(key)))
        by_key[key] = ScriptSection.objects.create(
            user=user, script=script, section_order=index,
            title=text(entry, "title", 200), goal=text(entry, "goal", 300), section_text=text(entry, "text", 20000),
            outcome=text(entry, "outcome", 40),
        )

    positions: dict[str, int] = {}
    for index, entry in enumerate(arguments.get("branches") or []):
        if not isinstance(entry, dict):
            raise McpToolError(tr("branches[{index}] muss ein Objekt sein.", index=index))
        source, target = by_key.get(str(entry.get("from"))), by_key.get(str(entry.get("to")))
        if source is None or target is None:
            raise McpToolError(tr("branches[{index}]: from/to muss auf einen key aus sections zeigen.", index=index))
        position = positions.get(source.pk, 0)
        positions[source.pk] = position + 1
        ScriptBranch.objects.create(
            user=user, script=script, from_section=source, to_section=target,
            label=text(entry, "label", 200) or "weiter", position=position,
            outcome=text(entry, "outcome", 40),
        )

    first = next(iter(by_key.values()))
    script.root_section = first
    script.save(update_fields=["root_section"])
    return {"script_id": str(script.id), "sections": len(by_key), "branches": sum(positions.values()),
            "hint": "Im Baum-Editor einmal „Anordnen“ drücken, damit die Abschnitte sauber liegen."}


def scripts_update_section(user, arguments):
    section = own_section(user, arguments.get("section_id"))
    changed = []
    for field, column, limit in (
        ("title", "title", 200), ("goal", "goal", 300), ("text", "section_text", 20000), ("outcome", "outcome", 40),
    ):
        if field in arguments:
            setattr(section, column, text(arguments, field, limit))
            changed.append(column)
    if not changed:
        raise McpToolError(tr("Nichts zu ändern - title, goal, text oder outcome angeben."))
    section.save(update_fields=changed)
    return section_out(section)


def scripts_add_section(user, arguments):
    script = own_script(user, arguments.get("script_id"))
    order = (script.sections.aggregate(m=Max("section_order"))["m"] or 0) + 1
    section = ScriptSection.objects.create(
        user=user, script=script, section_order=order,
        title=text(arguments, "title", 200), goal=text(arguments, "goal", 300),
        section_text=text(arguments, "text", 20000), outcome=text(arguments, "outcome", 40),
    )
    return section_out(section)


def scripts_add_branch(user, arguments):
    source = own_section(user, arguments.get("from_section_id"))
    target = own_section(user, arguments.get("to_section_id"))
    if source.script_id != target.script_id:
        raise McpToolError(tr("Beide Abschnitte müssen zum selben Skript gehören."))
    if source.pk == target.pk:
        raise McpToolError(tr("Ein Abschnitt kann nicht auf sich selbst zeigen."))
    position = ScriptBranch.objects.filter(from_section=source).count()
    branch = ScriptBranch.objects.create(
        user=user, script_id=source.script_id, from_section=source, to_section=target,
        label=text(arguments, "label", 200) or "weiter", position=position,
        outcome=text(arguments, "outcome", 40),
    )
    return branch_out(branch)


def scripts_update_branch(user, arguments):
    branch = ScriptBranch.objects.for_user(user).filter(pk=arguments.get("branch_id")).first()
    if branch is None:
        raise McpToolError(tr("Unbekannter Zweig."))
    if arguments.get("delete") is True:
        branch.delete()
        return {"deleted": True}
    changed = []
    if "label" in arguments:
        branch.label = text(arguments, "label", 200, required=True)
        changed.append("label")
    if "outcome" in arguments:
        branch.outcome = text(arguments, "outcome", 40)
        changed.append("outcome")
    if not changed:
        raise McpToolError(tr("Nichts zu ändern - label oder outcome angeben."))
    branch.save(update_fields=changed)
    return branch_out(branch)


# --- Anmeldung ---------------------------------------------------------------

ID = {"type": "string", "description": "UUID"}

# Die Bedeutung fuer einen Anruf. Frei, aber der Editor bietet nur diese an -
# dieselben wie `OUTCOMES` in `frontend/lib/outcomes.ts`.
OUTCOME_KEYS = ["appointment", "callback", "interested", "not_interested", "wrong_contact", "won"]
OUTCOME = {
    "type": "string",
    "description": "Bedeutung beim Anruf, leer für keine. Üblich: " + ", ".join(OUTCOME_KEYS),
}

TOOLS = [
    McpTool(
        name="scripts_list", title="Skripte auflisten",
        description="Alle Skripte des Kontos mit Anzahl Abschnitte, Zweige und Durchgänge.",
        input_schema={"type": "object", "properties": {}}, handler=scripts_list,
    ),
    McpTool(
        name="scripts_get", title="Skript lesen",
        description="Ein Skript vollständig: Abschnitte (was der Verkäufer sagt) und Zweige "
                    "(Antworten des Kunden, von Abschnitt zu Abschnitt). '#…' im Text sind "
                    "Regieanweisungen, '{…}' Platzhalter.",
        input_schema={"type": "object", "properties": {"script_id": ID}, "required": ["script_id"]},
        handler=scripts_get,
    ),
    McpTool(
        name="scripts_progress", title="Übungsstand",
        description="Wie gut jeder Abschnitt sitzt (getippt/gesprochen, 0–15), was fällig ist, "
                    "wie oft das Skript durchgegangen wurde.",
        input_schema={"type": "object", "properties": {"script_id": ID}, "required": ["script_id"]},
        handler=scripts_progress,
    ),
    McpTool(
        name="scripts_create", title="Skript anlegen", writes=True,
        description="Ein neues Skript mit Abschnitten und Zweigen anlegen. Der erste Abschnitt ist "
                    "der Einstieg. Zweige verbinden Abschnitte über ihren key; label ist der Satz, "
                    "den der Kunde sagt (z. B. 'Ja, das stimmt schon.'), 'weiter' für Übergänge ohne "
                    "Antwort. Regieanweisungen mit '#', Platzhalter mit '{…}'.",
        input_schema={
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "description": {"type": "string"},
                "kind": {"type": "string", "enum": ["phone", "video"], "default": "phone"},
                "sections": {"type": "array", "items": {"type": "object", "properties": {
                    "key": {"type": "string", "description": "frei wählbar, nur für die Zweige"},
                    "title": {"type": "string"}, "goal": {"type": "string"}, "text": {"type": "string"},
                    "outcome": OUTCOME,
                }, "required": ["key", "text"]}},
                "branches": {"type": "array", "items": {"type": "object", "properties": {
                    "from": {"type": "string"}, "to": {"type": "string"}, "label": {"type": "string"},
                    "outcome": OUTCOME,
                }, "required": ["from", "to", "label"]}},
            },
            "required": ["title", "sections"],
        },
        handler=scripts_create,
    ),
    McpTool(
        name="scripts_update_section", title="Abschnitt ändern", writes=True,
        description="Titel, Ziel, Text oder Bedeutung beim Anruf eines Abschnitts ändern.",
        input_schema={"type": "object", "properties": {
            "section_id": ID, "title": {"type": "string"}, "goal": {"type": "string"}, "text": {"type": "string"},
            "outcome": OUTCOME,
        }, "required": ["section_id"]},
        handler=scripts_update_section,
    ),
    McpTool(
        name="scripts_add_section", title="Abschnitt hinzufügen", writes=True,
        description="Einen Abschnitt ans Ende eines Skripts anhängen. Verbinden mit scripts_add_branch.",
        input_schema={"type": "object", "properties": {
            "script_id": ID, "title": {"type": "string"}, "goal": {"type": "string"}, "text": {"type": "string"},
            "outcome": OUTCOME,
        }, "required": ["script_id", "text"]},
        handler=scripts_add_section,
    ),
    McpTool(
        name="scripts_add_branch", title="Antwort-Zweig hinzufügen", writes=True,
        description="Zwei Abschnitte mit einer Antwort des Kunden verbinden.",
        input_schema={"type": "object", "properties": {
            "from_section_id": ID, "to_section_id": ID, "label": {"type": "string"},
            "outcome": OUTCOME,
        }, "required": ["from_section_id", "to_section_id", "label"]},
        handler=scripts_add_branch,
    ),
    McpTool(
        name="scripts_update_branch", title="Antwort-Zweig ändern", writes=True,
        description="Die Antwort eines Zweigs umbenennen, ihre Bedeutung beim Anruf setzen "
                    "oder den Zweig mit delete=true entfernen.",
        input_schema={"type": "object", "properties": {
            "branch_id": ID, "label": {"type": "string"}, "outcome": OUTCOME, "delete": {"type": "boolean"},
        }, "required": ["branch_id"]},
        handler=scripts_update_branch,
    ),
]
