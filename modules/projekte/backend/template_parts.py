"""
Teile, die Erweiterungen an Meilensteine einer Vorlage haengen (Projekt 1.0, fuer `projekte.bausteine`).

Ein Meilenstein in `ProjectTemplate.items` darf `ext` tragen: `{"<schluessel>": <wert>}`. Was ein Wert
bedeutet, weiss nur die Erweiterung, die den Schluessel anmeldet (`register_template_part` in
`projekte/public`):

- `clean(wert) -> wert | None` prueft und kuerzt - auf jedem Weg, der `clean_items` nimmt (`/api/db`,
  MCP, Sicherung). Ein Schluessel, den niemand angemeldet hat, faellt weg. Geprueft wird auch, wenn die
  Erweiterung aus ist: ihre Daten bleiben („aus heisst aus“ betrifft, was geschieht, nicht die Daten).
- `apply(milestone, wert)` nach dem Anlegen eines Meilensteins aus der Vorlage - nur, solange sie an ist.
- `collect(milestone) -> wert | None` beim Speichern eines Projekts als Vorlage - ebenso.

Die Projekte kennen keine Erweiterung; sie bieten nur diesen Platz an.
"""

from core.backend.registry.state import is_enabled

#: Schluessel -> {"clean", "apply", "collect", "module"}.
_PARTS: dict = {}

#: Hoechstens so viele Zeichen je Teil (als JSON) - eine Vorlage ist kein Speicher fuer Beliebiges.
MAX_PART = 4000


def register_template_part(key: str, *, clean, apply=None, collect=None, module: str) -> None:
    if key != module and not key.startswith(f"{module}."):
        raise ValueError(f"Ein Teil von {module!r} heisst wie die Erweiterung, nicht {key!r}.")
    _PARTS[key] = {"clean": clean, "apply": apply, "collect": collect, "module": module}


def clean_ext(value) -> dict:
    """Nur angemeldete Teile, je von ihrer Erweiterung geprueft; leere fallen weg."""
    import json

    if not isinstance(value, dict):
        return {}
    out = {}
    for key, raw in value.items():
        part = _PARTS.get(str(key))
        if part is None:
            continue
        cleaned = part["clean"](raw)
        if cleaned in (None, "", [], {}):
            continue
        if len(json.dumps(cleaned, ensure_ascii=False)) > MAX_PART:
            continue
        out[str(key)] = cleaned
    return out


def apply_parts(milestone, ext: dict) -> None:
    for key, value in (ext or {}).items():
        part = _PARTS.get(key)
        if part is not None and part["apply"] is not None and is_enabled(part["module"]):
            part["apply"](milestone, value)


def collect_parts(milestone) -> dict:
    out = {}
    for key, part in _PARTS.items():
        if part["collect"] is not None and is_enabled(part["module"]):
            value = part["collect"](milestone)
            if value not in (None, "", [], {}):
                out[key] = value
    return clean_ext(out)
