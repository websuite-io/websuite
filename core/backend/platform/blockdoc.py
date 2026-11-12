"""
Dokumente des Blockeditors am Server - pruefen, anheben, Text daraus (`docs/roadmap/v1-3-2/blockeditor.md`).

Ein Dokument ist JSON: `{"schemaVersion": 1, "content": [Block, …]}`, ein Block
`{"id", "type", "attrs"?, "text"?}`, sein Text eine Liste von Abschnitten
`{"text", "marks"?: ["bold"|"italic"|"code"|"link"], "href"?}`. Es kommt aus dem Browser, aus
Importen, ueber MCP oder eine Automation - darum prueft jeder Endpunkt, der eines speichert, mit
`validate`, nicht nur der Editor. Gespeichert wird, was `validate` zurueckgibt.

- **Grenzen** (`LIMITS`, im Frontend `core/frontend/editor/schema.ts`): Groesse, Zahl der Bloecke,
  Zeichen und Abschnitte je Block, Laenge von Kennung, Art, Link und Alt-Text.
- **Links** nach den Regeln von `safeHref` (`core/frontend/design/safeHref.ts`): `http(s)`, `mailto`,
  `tel` und Pfade der App - nie `javascript:`.
- **Unbekannte Bloecke** (Modul aus, Erweiterung aus) bleiben unveraendert; nur die Grenzen gelten.
- **Medien:** `media_ids` nennt jede Kennung. Das Modul prueft beim Speichern jede (gehoert sie zum
  Datensatz, darf der Schreibende sie lesen) - sonst haengte man eine fremde Datei in sein Dokument.
- **Fassung:** `upgrade` hebt alte Fassungen an. Eine neuere als `SCHEMA_VERSION` wird abgelehnt -
  dieser Server kennt sie nicht und wuerde beim Speichern verlieren, was er nicht versteht.

Fehler sind `DataRuleError` mit einem Satz ohne Inhalt des Dokuments.
"""

import json
import re
import uuid
from urllib.parse import urlsplit

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

SCHEMA_VERSION = 1

LIMITS = {
    "bytes": 512 * 1024,
    "blocks": 2000,
    "chars": 20_000,
    "spans": 500,
    "key": 64,
    "href": 2000,
    "alt": 500,
}

MARKS = ("bold", "italic", "code", "link")

_TYPE = re.compile(r"^[a-z][a-z0-9_-]*(\.[a-z][a-z0-9_-]*)?$")
_ID = re.compile(r"^[A-Za-z0-9_-]+$")
_SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*:", re.I)
_DOMAIN = re.compile(r"^[\w.-]+\.[a-z]{2,}(/|$|\?|#|:)", re.I)
_CONTROL = re.compile(r"[\\\x00-\x1f\x7f]")
_SCHEMES = {"http", "https", "mailto", "tel"}


def safe_href(value) -> str | None:
    """Wie `safeHref` im Browser: die Adresse, die in einen Link darf, oder `None`."""
    raw = value.strip() if isinstance(value, str) else ""
    if not raw or _CONTROL.search(raw) or " " in raw:
        return None
    if raw.startswith("/"):
        return raw if not raw.startswith("//") else None
    if not _SCHEME.match(raw):
        if not _DOMAIN.match(raw):
            return None
        raw = f"https://{raw}"
    try:
        parts = urlsplit(raw)
    except ValueError:
        return None
    if parts.scheme.lower() not in _SCHEMES:
        return None
    if parts.scheme.lower() in ("http", "https") and not parts.hostname:
        return None
    return raw


def _text_of(value, where: str) -> list[dict]:
    """Abschnitte pruefen und nur bekannte Schluessel behalten. Ein Text als Zeichenkette wird ein Abschnitt."""
    if value is None:
        return []
    if isinstance(value, str):
        value = [{"text": value}]
    if not isinstance(value, list):
        raise DataRuleError(tr("Der Text von Block {where} ist keine Liste von Abschnitten.", where=where))
    if len(value) > LIMITS["spans"]:
        raise DataRuleError(tr("Block {where} hat zu viele Abschnitte (höchstens {max}).", where=where, max=LIMITS["spans"]))
    spans, chars = [], 0
    for span in value:
        if not isinstance(span, dict) or not isinstance(span.get("text"), str):
            raise DataRuleError(tr("Ein Abschnitt in Block {where} hat keinen Text.", where=where))
        chars += len(span["text"])
        marks = span.get("marks") or []
        if not isinstance(marks, list) or any(mark not in MARKS for mark in marks):
            raise DataRuleError(tr("Block {where} hat eine unbekannte Auszeichnung.", where=where))
        clean = {"text": span["text"]}
        if marks:
            clean["marks"] = [mark for mark in MARKS if mark in marks]
        if "link" in marks:
            href = span.get("href")
            if not isinstance(href, str) or len(href) > LIMITS["href"] or not safe_href(href):
                raise DataRuleError(tr("Block {where} hat einen Link, der nicht erlaubt ist.", where=where))
            clean["href"] = safe_href(href)
        if span["text"]:
            spans.append(clean)
    if chars > LIMITS["chars"]:
        raise DataRuleError(tr("Block {where} ist zu lang (höchstens {max} Zeichen).", where=where, max=LIMITS["chars"]))
    return spans


def _media(value, where: str):
    if value in (None, ""):
        return None
    if not isinstance(value, str) or len(value) > LIMITS["key"] or not _ID.match(value):
        raise DataRuleError(tr("Block {where} verweist auf eine ungültige Datei.", where=where))
    return value


def _choice(value, allowed: tuple, where: str):
    if value is None:
        return allowed[0]
    if isinstance(value, bool) or value not in allowed:
        raise DataRuleError(tr("Block {where} hat eine ungültige Einstellung.", where=where))
    return value


def _plain(attrs, where):
    return {}


def _heading(attrs, where):
    return {"level": _choice(attrs.get("level", 2), (2, 1, 3), where)}


def _todo(attrs, where):
    return {"checked": bool(attrs.get("checked"))}


def _quote(attrs, where):
    return {"variant": _choice(attrs.get("variant"), ("quote", "info", "warning"), where)}


def _button(attrs, where):
    href = attrs.get("href")
    if href in (None, ""):
        return {"href": None}
    if not isinstance(href, str) or len(href) > LIMITS["href"] or not safe_href(href):
        raise DataRuleError(tr("Block {where} hat einen Link, der nicht erlaubt ist.", where=where))
    return {"href": safe_href(href)}


def _label(value, where: str) -> str:
    """Alt-Text eines Bilds, Name einer Datei: Text bis `LIMITS["alt"]` Zeichen."""
    value = value or ""
    if not isinstance(value, str) or len(value) > LIMITS["alt"]:
        raise DataRuleError(tr("Der Alt-Text von Block {where} ist zu lang (höchstens {max} Zeichen).", where=where, max=LIMITS["alt"]))
    return value


def _file(attrs, where):
    return {"media": _media(attrs.get("media"), where), "name": _label(attrs.get("name"), where)}


def _image(attrs, where):
    return {"media": _media(attrs.get("media"), where), "alt": _label(attrs.get("alt"), where)}


def _video(attrs, where):
    return {
        "media": _media(attrs.get("media"), where),
        "poster": _media(attrs.get("poster"), where),
        "captions": _media(attrs.get("captions"), where),
    }


#: Art -> (attrs pruefen, hat Text, Schluessel mit Medien).
CORE_BLOCKS = {
    "paragraph": (_plain, True, ()),
    "heading": (_heading, True, ()),
    "bullet": (_plain, True, ()),
    "numbered": (_plain, True, ()),
    "todo": (_todo, True, ()),
    "quote": (_quote, True, ()),
    "divider": (_plain, False, ()),
    "button": (_button, True, ()),
    "image": (_image, False, ("media",)),
    "file": (_file, False, ("media",)),
    "audio": (_file, False, ("media",)),
    "video": (_video, False, ("media", "poster", "captions")),
}


def _module_block(kind: str):
    """Der angemeldete Block eines eingeschalteten Moduls - oder `None` (dann ist er unbekannt)."""
    from core.backend.registry import BLOCKS
    from core.backend.registry.state import is_enabled

    block = BLOCKS.get(kind)
    return block if block and is_enabled(block.module) else None


def upgrade(doc) -> dict:
    """
    Ein Dokument in der aktuellen Fassung - aeltere werden angehoben, fehlende oder doppelte
    Kennungen neu vergeben. Prueft nicht; das tut `validate`.
    """
    if not isinstance(doc, dict) or not isinstance(doc.get("content"), list):
        raise DataRuleError(tr("Das Dokument hat keinen Inhalt."))
    version = doc.get("schemaVersion")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise DataRuleError(tr("Das Dokument nennt keine gültige Fassung."))
    if version > SCHEMA_VERSION:
        raise DataRuleError(tr("Das Dokument stammt aus einer neueren Fassung und lässt sich hier nicht speichern."))
    seen, content = set(), []
    for block in doc["content"]:
        if isinstance(block, dict):
            block_id = block.get("id")
            if not isinstance(block_id, str) or not block_id or block_id in seen:
                block = {**block, "id": str(uuid.uuid4())}
            seen.add(block["id"])
        content.append(block)
    return {"schemaVersion": SCHEMA_VERSION, "content": content}


def validate(doc) -> dict:
    """Das Dokument geprueft und bereinigt, zum Speichern - oder `DataRuleError`."""
    try:
        size = len(json.dumps(doc, ensure_ascii=False).encode())
    except (TypeError, ValueError):
        raise DataRuleError(tr("Das Dokument ist kein gültiges JSON.")) from None
    if size > LIMITS["bytes"]:
        raise DataRuleError(tr("Das Dokument ist zu groß (höchstens {max} KB).", max=LIMITS["bytes"] // 1024))
    doc = upgrade(doc)
    if len(doc["content"]) > LIMITS["blocks"]:
        raise DataRuleError(tr("Das Dokument hat zu viele Blöcke (höchstens {max}).", max=LIMITS["blocks"]))
    content = []
    for number, block in enumerate(doc["content"], start=1):
        where = str(number)
        if not isinstance(block, dict):
            raise DataRuleError(tr("Block {where} ist kein Objekt.", where=where))
        kind, block_id = block.get("type"), block["id"]
        if not isinstance(kind, str) or len(kind) > LIMITS["key"] or not _TYPE.match(kind):
            raise DataRuleError(tr("Block {where} hat keine gültige Art.", where=where))
        if len(block_id) > LIMITS["key"] or not _ID.match(block_id):
            raise DataRuleError(tr("Block {where} hat keine gültige Kennung.", where=where))
        attrs = block.get("attrs", {})
        if attrs is None:
            attrs = {}
        if not isinstance(attrs, dict):
            raise DataRuleError(tr("Block {where} hat ungültige Einstellungen.", where=where))
        if kind in CORE_BLOCKS:
            check, has_text, _ = CORE_BLOCKS[kind]
            attrs = check(attrs, where)
        elif module := _module_block(kind):
            check, has_text = (lambda a, _w, c=module.check: c(a)), module.text
            attrs = check(attrs, where)
            if not isinstance(attrs, dict):
                raise DataRuleError(tr("Block {where} hat ungültige Einstellungen.", where=where))
        else:
            # Unbekannt: so lassen, wie er ist - die Groesse ist oben schon begrenzt.
            content.append(block)
            continue
        clean = {"id": block_id, "type": kind}
        if attrs:
            clean["attrs"] = attrs
        if has_text:
            clean["text"] = _text_of(block.get("text"), where)
        content.append(clean)
    return {"schemaVersion": SCHEMA_VERSION, "content": content}


def _blocks(doc):
    content = doc.get("content") if isinstance(doc, dict) else None
    return [block for block in content or [] if isinstance(block, dict)]


def plain_text(doc) -> str:
    """Der Text eines (gespeicherten) Dokuments ohne Auszeichnung - fuer Volltext, KI und MCP. Ein Block je Zeile."""
    lines = []
    for block in _blocks(doc):
        text = block.get("text")
        if isinstance(text, str):
            lines.append(text)
        elif isinstance(text, list):
            lines.append("".join(span.get("text", "") for span in text if isinstance(span, dict) and isinstance(span.get("text"), str)))
        if block.get("type") == "image" and isinstance((block.get("attrs") or {}).get("alt"), str):
            lines.append(block["attrs"]["alt"])
    return "\n".join(line for line in lines if line)


def has_unknown_blocks(doc) -> bool:
    """Hat das Dokument einen Block, den der Server nicht kennt (Modul oder Erweiterung aus)? Dessen Medien kennt er nicht."""
    return any(block.get("type") not in CORE_BLOCKS and _module_block(block.get("type")) is None for block in _blocks(doc))


def media_ids(doc) -> set[str]:
    """Jede Kennung einer Datei im Dokument - das Modul prueft sie beim Speichern alle."""
    from core.backend.registry import BLOCKS

    found = set()
    for block in _blocks(doc):
        kind = block.get("type")
        keys = CORE_BLOCKS[kind][2] if kind in CORE_BLOCKS else BLOCKS[kind].media if kind in BLOCKS else ()
        attrs = block.get("attrs") or {}
        for key in keys:
            value = attrs.get(key) if isinstance(attrs, dict) else None
            if isinstance(value, str) and value:
                found.add(value)
    return found
