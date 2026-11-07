"""
Die Fragen einer Bausteinart und die Antworten eines Bausteins - in fester Form, auf jedem Weg.

Eine Frage: `{"id", "label", "kind", "required", "choices", "help", "section"}`.

- `kind`: `text` (eine Zeile), `long` (langer Text), `choice` (eine aus `choices`), `link` (nur `http(s)`),
  `list` (mehrere Eintraege, etwa Personas), `file` (Dateien in `AssetFile`, die Antwort selbst bleibt leer).
- `section`: der Bereich (`clean_sections`), in dem die Frage steht - etwa „Zielgruppe“, „Positionierung“.

Ein Bereich: `{"id", "label", "help"}`. Eine Art mit Fragen hat mindestens einen; Fragen ohne passenden
Bereich kommen in den ersten. Aeltere Arten ohne Bereiche bekommen einen ohne Namen (`DEFAULT_SECTION`) -
beim Lesen (`with_sections`) wie beim Speichern, so gilt es fuer `/api/db`, MCP und Sicherung gleich.
Gespeichert werden die Fragen nach Bereichen geordnet: die Reihenfolge der Liste ist die auf der Seite.
- `id` bleibt, wenn sie passt (`[a-z0-9_-]`, hoechstens 40) und frei ist - so behalten Antworten ihre Frage,
  auch wenn sie umbenannt oder verschoben wird. Sonst wird eine vergeben.

Antworten: nur zu Fragen, die es gibt; Text gekuerzt, Auswahl nur aus der Liste, Links nur `http(s)`.
Was nicht passt, faellt weg - so bleibt ein Baustein speicherbar, wenn jemand die Art aendert.
"""

import re
import uuid
from urllib.parse import urlsplit

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

KINDS = ("text", "long", "choice", "link", "list", "file")
MAX_QUESTIONS = 50
MAX_SECTIONS = 20
#: Hoechstens so viele Eintraege hat eine Antwort der Art „Liste“.
MAX_ITEMS = 50
#: Der Bereich, in den Fragen aelterer Arten fallen - ohne Namen, die Oberflaeche zeigt „Fragen“.
DEFAULT_SECTION = "allgemein"
MAX_CHOICES = 30
MAX_DESCRIPTION = 20_000
LIMITS = {"text": 2000, "long": 20_000, "choice": 100, "link": 1000, "list": 2000}
_ID = re.compile(r"^[a-z0-9_-]{1,40}$")


def _text(value, limit: int) -> str:
    return str(value).strip()[:limit] if isinstance(value, (str, int, float)) else ""


def clean_questions(items) -> list[dict]:
    if items in (None, ""):
        return []
    if not isinstance(items, list):
        raise DataRuleError(tr("Die Fragen sind eine Liste."))
    if len(items) > MAX_QUESTIONS:
        raise DataRuleError(tr("Höchstens {count} Fragen je Bausteinart.", count=MAX_QUESTIONS))
    out, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            continue
        label = _text(item.get("label"), 200)
        if not label:
            continue
        kind = item.get("kind") if item.get("kind") in KINDS else "text"
        given = str(item.get("id") or "")
        qid = given if _ID.match(given) and given not in seen else uuid.uuid4().hex[:8]
        seen.add(qid)
        question = {"id": qid, "label": label, "kind": kind, "required": item.get("required") is True,
                    "help": _text(item.get("help"), 500), "section": str(item.get("section") or "")[:40]}
        if kind == "choice":
            choices = []
            for choice in item.get("choices") or []:
                text = _text(choice, 100)
                if text and text not in choices:
                    choices.append(text)
            if not choices:
                raise DataRuleError(tr("Die Frage „{label}“ braucht Antworten zur Auswahl.", label=label))
            question["choices"] = choices[:MAX_CHOICES]
        out.append(question)
    return out


def clean_sections(items) -> list[dict]:
    """Bereiche in fester Form - ohne doppelte Kennungen; Name und Hinweis gekuerzt."""
    if items in (None, ""):
        return []
    if not isinstance(items, list):
        raise DataRuleError(tr("Die Bereiche sind eine Liste."))
    if len(items) > MAX_SECTIONS:
        raise DataRuleError(tr("Höchstens {count} Bereiche je Bausteinart.", count=MAX_SECTIONS))
    out, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            continue
        given = str(item.get("id") or "")
        sid = given if _ID.match(given) and given not in seen else uuid.uuid4().hex[:8]
        seen.add(sid)
        out.append({"id": sid, "label": _text(item.get("label"), 120), "help": _text(item.get("help"), 500)})
    return out


def clean_type(question_items, section_items) -> tuple[list[dict], list[dict]]:
    """
    Fragen und Bereiche einer Art zusammen: jede Frage in einem Bereich, den es gibt (sonst im ersten),
    die Fragen nach Bereichen geordnet. Gibt es Fragen, aber keinen Bereich, entsteht `DEFAULT_SECTION`.
    """
    sections = clean_sections(section_items)
    question_list = clean_questions(question_items)
    if question_list and not sections:
        sections = [{"id": DEFAULT_SECTION, "label": "", "help": ""}]
    order = {s["id"]: n for n, s in enumerate(sections)}
    for question in question_list:
        if question["section"] not in order:
            question["section"] = sections[0]["id"]
    question_list.sort(key=lambda q: order[q["section"]])  # stabil: innerhalb eines Bereichs bleibt die Folge
    return question_list, sections


def with_sections(question_list, section_list) -> tuple[list[dict], list[dict]]:
    """Zum Lesen aelterer Zeilen (ohne Bereiche) - wie `clean_type`, ohne zu werfen."""
    try:
        return clean_type(question_list, section_list)
    except DataRuleError:
        return list(question_list or []), list(section_list or [])


def answer_text(value) -> str:
    """Eine Antwort als Text - eine Liste Zeile fuer Zeile (Suche, Vergleich)."""
    if isinstance(value, list):
        return "\n".join(str(v) for v in value)
    return str(value)


def answers_text(answers: dict) -> str:
    return "\n".join(answer_text(v) for v in (answers or {}).values())


def safe_link(value: str) -> str:
    """Nur `http(s)` mit Host - sonst leer."""
    text = value.strip()
    try:
        parts = urlsplit(text)
    except ValueError:
        return ""
    return text if parts.scheme in ("http", "https") and parts.netloc else ""


def clean_answers(question_list, answers) -> dict:
    if not isinstance(answers, dict):
        if answers in (None, ""):
            return {}
        raise DataRuleError(tr("Die Antworten sind Paare aus Frage und Antwort."))
    out = {}
    for question in question_list or []:
        kind = question["kind"]
        if kind == "file":
            continue
        value = answers.get(question["id"])
        if value in (None, "", []):
            continue
        if kind == "list":
            # Eine Liste; ein Text (eine Frage, die vorher „Text“ war, oder MCP) wird Zeile fuer Zeile eine.
            raw = value if isinstance(value, list) else str(value).split("\n") if isinstance(value, str) else []
            entries = [entry for entry in (_text(v, LIMITS["list"]) for v in raw) if entry][:MAX_ITEMS]
            if entries:
                out[question["id"]] = entries
            continue
        if isinstance(value, list):
            # War die Frage eine Liste, bleibt ihr Inhalt erhalten - Zeile fuer Zeile.
            value = "\n".join(v for v in (_text(x, LIMITS["list"]) for x in value) if v)
        text = _text(value, LIMITS[kind])
        if kind == "choice" and text not in question.get("choices", []):
            continue
        if kind == "link":
            text = safe_link(text)
            if not text:
                raise DataRuleError(tr("„{label}“ ist ein Link mit http:// oder https://.", label=question["label"]))
        if text:
            out[question["id"]] = text
    return out


def missing_required(question_list, answers: dict, files: set[str]) -> list[str]:
    """Die Pflichtfragen ohne Antwort - beim Fertigsetzen."""
    missing = []
    for question in question_list or []:
        if not question.get("required"):
            continue
        answered = question["id"] in files if question["kind"] == "file" else bool(answers.get(question["id"]))
        if not answered:
            missing.append(question["label"])
    return missing
